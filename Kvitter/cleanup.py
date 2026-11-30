"""Optional clean-up steps after Bird-MixIT, applied one after another.

The steps always run in this order, each on the result of the step before:

1. Full-band rebuild: use the separated track as a filter on the original
   recording, so the bird keeps its full bandwidth and natural sound.
2. High-pass filter: remove rumble below a cutoff that suits the bird.
3. Biodenoising: a neural denoiser trained on animal sounds (optional install).
4. Spectral gating: turn down steady hiss with noisereduce.
5. Blend: mix a little of the original back under the result.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import uniform_filter
from scipy.signal import butter, istft, resample_poly, sosfiltfilt, stft


DEFAULT_HIGH_PASS_HZ = 600.0
STEP_ORDER = ("full_band", "high_pass", "biodenoise", "gating", "blend")
SEPARATION_RATE = 22_050
_EPSILON = 1e-10

# Birds whose voice sits low get a much lower cutoff, so the filter only
# removes rumble below the song. Keys are genera (or "Genus species").
_LOW_CUTOFFS = {
    150.0: (
        "Botaurus", "Bubo", "Strix", "Tetrao", "Lyrurus", "Tetrastes", "Lagopus",
        "Columba", "Streptopelia", "Upupa", "Otis", "Grus", "Gavia", "Cygnus",
        "Ciconia", "Phasianus", "Perdix", "Coturnix", "Crex",
    ),
    250.0: (
        "Aegolius", "Asio", "Athene", "Glaucidium", "Otus", "Tyto", "Cuculus",
        "Anser", "Branta", "Ardea", "Corvus", "Coloeus", "Pica", "Garrulus",
        "Larus", "Haematopus", "Numenius", "Caprimulgus", "Podiceps", "Fulica",
        "Gallinula", "Anas", "Mergus", "Bucephala", "Somateria", "Aquila",
        "Haliaeetus", "Pandion", "Pernis",
    ),
    400.0: (
        "Buteo", "Accipiter", "Falco", "Milvus", "Circus", "Turdus", "Sturnus",
        "Dendrocopos", "Dryocopus", "Picus", "Oriolus", "Emberiza", "Loxia",
        "Pyrrhula",
    ),
}


@dataclass(frozen=True)
class ChainSettings:
    """Which steps are on and how strong they are. All steps start off."""

    full_band: bool = False
    high_pass: bool = False
    high_pass_hz: float = DEFAULT_HIGH_PASS_HZ
    biodenoise: bool = False
    biodenoise_strength: float = 0.8
    gating: bool = False
    gating_strength: float = 0.7
    gating_stationary: bool = True
    blend: bool = False
    blend_db: float = -18.0

    def enabled(self, step: str) -> bool:
        return bool(getattr(self, step))

    @property
    def any_enabled(self) -> bool:
        return any(self.enabled(step) for step in STEP_ORDER)


def suggested_high_pass(latin_name: str | None) -> float:
    """Suggested cutoff in Hz for a species, lower for low-voiced birds."""
    if not latin_name:
        return DEFAULT_HIGH_PASS_HZ
    words = latin_name.split()
    for cutoff, genera in sorted(_LOW_CUTOFFS.items()):
        if words and (words[0] in genera or " ".join(words[:2]) in genera):
            return cutoff
    return DEFAULT_HIGH_PASS_HZ


def as_2d(audio: np.ndarray) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float64)
    return samples[:, np.newaxis] if samples.ndim == 1 else samples


def resample(audio: np.ndarray, rate: int, new_rate: int) -> np.ndarray:
    """Resample along the time axis (frames first)."""
    if rate == new_rate:
        return np.asarray(audio, dtype=np.float64)
    divisor = int(np.gcd(int(rate), int(new_rate)))
    return resample_poly(audio, new_rate // divisor, rate // divisor, axis=0)


def match_format(
    audio: np.ndarray, rate: int, new_rate: int, channels: int, frames: int
) -> np.ndarray:
    """Resample, up/downmix and pad or trim audio to a given shape."""
    samples = as_2d(resample(as_2d(audio), rate, new_rate))
    if samples.shape[1] != channels:
        mono = samples.mean(axis=1, keepdims=True)
        samples = np.repeat(mono, channels, axis=1)
    if len(samples) < frames:
        samples = np.pad(samples, ((0, frames - len(samples)), (0, 0)))
    return samples[:frames]


def high_pass(audio: np.ndarray, sample_rate: int, cutoff_hz: float) -> np.ndarray:
    """Zero-phase 4th-order Butterworth high-pass (no smearing of attacks)."""
    samples = as_2d(audio)
    if cutoff_hz <= 0 or samples.shape[0] < 30:
        return samples.astype(np.float32)
    if cutoff_hz >= sample_rate / 2 * 0.9:
        raise ValueError("Filtrets gränsfrekvens är för hög för samplingsfrekvensen.")
    sos = butter(4, cutoff_hz, btype="highpass", fs=sample_rate, output="sos")
    return sosfiltfilt(sos, samples, axis=0).astype(np.float32)


def spectral_gate(
    audio: np.ndarray, sample_rate: int, strength: float, stationary: bool = True
) -> np.ndarray:
    """Turn down hiss with noisereduce; ``strength`` 0.7 removes about 70 %."""
    import noisereduce

    if not 0 <= strength <= 1:
        raise ValueError("Styrkan måste ligga mellan 0 och 1.")
    samples = as_2d(audio)
    if strength == 0 or samples.shape[0] < 4096:
        return samples.astype(np.float32)
    n_fft = 1024 if sample_rate <= 24_000 else 2048
    reduced = noisereduce.reduce_noise(
        y=samples.T,
        sr=sample_rate,
        stationary=stationary,
        prop_decrease=strength,
        n_fft=n_fft,
    )
    return np.asarray(reduced, dtype=np.float64).reshape(samples.T.shape).T.astype(np.float32)


def _stft_size(rate: int, seconds: float) -> int:
    """Power-of-two window close to ``seconds`` long."""
    return int(2 ** round(np.log2(max(64, seconds * rate))))


def _transfer_mask(
    mask: np.ndarray,
    mask_freqs: np.ndarray,
    mask_times: np.ndarray,
    freqs: np.ndarray,
    times: np.ndarray,
    high: np.ndarray,
) -> np.ndarray:
    """Move a time-frequency mask to another STFT grid.

    Frequencies above the mask's range get ``high`` (one value per mask frame),
    so a bird that dominates a moment keeps its high harmonics.
    """
    by_time = np.array([np.interp(times, mask_times, row) for row in mask])
    high = np.interp(times, mask_times, high)
    result = np.empty((len(freqs), len(times)))
    inside = freqs <= mask_freqs[-1]
    position = np.interp(freqs[inside], mask_freqs, np.arange(len(mask_freqs)))
    low = np.floor(position).astype(int)
    upper = np.minimum(low + 1, len(mask_freqs) - 1)
    weight = (position - low)[:, np.newaxis]
    result[inside] = by_time[low] * (1 - weight) + by_time[upper] * weight
    result[~inside] = high[np.newaxis, :]
    return np.clip(result, 0.0, 1.0)


def apply_mask(
    audio: np.ndarray,
    rate: int,
    mask: np.ndarray,
    mask_freqs: np.ndarray,
    mask_times: np.ndarray,
    high: np.ndarray,
    strength: float = 1.0,
) -> np.ndarray:
    """Filter every channel of ``audio`` with a mask from another STFT grid."""
    samples = as_2d(audio)
    size = _stft_size(rate, 0.046)
    hop = size // 4
    channels = []
    for channel in samples.T:
        freqs, times, spectrum = stft(channel, rate, nperseg=size, noverlap=size - hop)
        gain = _transfer_mask(mask, mask_freqs, mask_times, freqs, times, high)
        gain = 1.0 - strength * (1.0 - gain)
        _, restored = istft(spectrum * gain, rate, nperseg=size, noverlap=size - hop)
        restored = restored[: len(channel)]
        channels.append(np.pad(restored, (0, len(channel) - len(restored))))
    return np.column_stack(channels).astype(np.float32)


def full_band_rebuild(
    tracks: list[np.ndarray],
    index: int,
    original: np.ndarray,
    original_rate: int,
    track_rate: int = SEPARATION_RATE,
) -> np.ndarray:
    """Filter the original recording with the chosen separated track.

    A soft (Wiener) mask says, for each moment and pitch, how much of the
    sound belongs to the chosen track compared with all four tracks. The mask
    is applied to the original at its own sample rate and channels.
    """
    monos = [as_2d(track).mean(axis=1) for track in tracks]
    frames = min(len(track) for track in monos)
    size = _stft_size(track_rate, 0.046)
    hop = size // 4
    powers = []
    for track in monos:
        freqs, times, spectrum = stft(
            track[:frames], track_rate, nperseg=size, noverlap=size - hop
        )
        powers.append(np.abs(spectrum) ** 2)
    total = np.sum(powers, axis=0) + _EPSILON
    mask = uniform_filter(powers[index] / total, size=(3, 3), mode="nearest")
    # Above the model's range: the chosen track's share of the moment's energy.
    high = powers[index].sum(axis=0) / total.sum(axis=0)
    return apply_mask(original, original_rate, mask, freqs, times, high)


def denoiser_mask(
    before: np.ndarray, after: np.ndarray, rate: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Soft mask from a denoiser's input and output (mono, same rate), plus a
    per-moment value for frequencies above the model's range."""
    frames = min(len(before), len(after))
    size = _stft_size(rate, 0.032)
    hop = size // 4
    freqs, times, noisy = stft(before[:frames], rate, nperseg=size, noverlap=size - hop)
    _, _, clean = stft(after[:frames], rate, nperseg=size, noverlap=size - hop)
    mask = np.clip(np.abs(clean) / (np.abs(noisy) + _EPSILON), 0.0, 1.0)
    top = freqs >= freqs[-1] / 2
    high = np.clip(
        (np.abs(clean[top]) ** 2).sum(axis=0) / ((np.abs(noisy[top]) ** 2).sum(axis=0) + _EPSILON),
        0.0,
        1.0,
    )
    return uniform_filter(mask, size=(3, 3), mode="nearest"), freqs, times, high


def blend(
    audio: np.ndarray,
    rate: int,
    original: np.ndarray,
    original_rate: int,
    level_db: float,
) -> np.ndarray:
    """Mix the original under ``audio``, ``level_db`` below it in loudness."""
    samples = as_2d(audio)
    under = match_format(original, original_rate, rate, samples.shape[1], len(samples))
    level = np.sqrt(np.mean(samples**2))
    under_level = np.sqrt(np.mean(under**2))
    if level <= 0 or under_level <= 0:
        return samples.astype(np.float32)
    gain = level * 10 ** (level_db / 20) / under_level
    return (samples + gain * under).astype(np.float32)


@dataclass
class StepResult:
    step: str
    before: np.ndarray
    after: np.ndarray
    rate: int


def run_chain(
    settings: ChainSettings,
    track: np.ndarray,
    track_rate: int,
    original: np.ndarray,
    original_rate: int,
    tracks: list[np.ndarray] | None = None,
    track_index: int | None = None,
    biodenoiser: Callable[[np.ndarray], np.ndarray] | None = None,
    cache: Callable[[tuple, Callable[[], object]], object] | None = None,
) -> tuple[np.ndarray, int, list[StepResult]]:
    """Run the enabled steps in order and keep each step's before and after.

    ``track_index`` is None when the original recording itself is the track;
    then full-band rebuild and blend are skipped. ``biodenoiser`` maps 16 kHz
    mono audio to its denoised version. ``cache(key, compute)`` may reuse
    earlier results.
    """
    def cached(key: tuple, compute: Callable[[], object]):
        return cache(key, compute) if cache is not None else compute()

    audio = as_2d(track).astype(np.float32)
    rate = track_rate
    results: list[StepResult] = []
    key: tuple = ()
    for step in STEP_ORDER:
        if not settings.enabled(step):
            continue
        before = audio
        if step == "full_band":
            if track_index is None or not tracks:
                continue
            key = (*key, step)
            audio = cached(
                key,
                lambda: full_band_rebuild(tracks, track_index, original, original_rate, track_rate),
            )
            rate = original_rate
        elif step == "high_pass":
            key = (*key, step, settings.high_pass_hz)
            audio = cached(key, lambda: high_pass(before, rate, settings.high_pass_hz))
        elif step == "biodenoise":
            if biodenoiser is None:
                continue
            mono16 = resample(before.mean(axis=1), rate, 16_000).astype(np.float32)
            # The slow neural step is kept apart from the strength setting.
            mask, freqs, times, high = cached(
                (*key, "biodenoise_mask"),
                lambda: denoiser_mask(mono16, biodenoiser(mono16), 16_000),
            )
            key = (*key, step, settings.biodenoise_strength)
            audio = cached(
                key,
                lambda: apply_mask(
                    before, rate, mask, freqs, times, high, settings.biodenoise_strength
                ),
            )
        elif step == "gating":
            key = (*key, step, settings.gating_strength, settings.gating_stationary)
            audio = cached(
                key,
                lambda: spectral_gate(
                    before, rate, settings.gating_strength, settings.gating_stationary
                ),
            )
        elif step == "blend":
            if track_index is None:
                continue
            key = (*key, step, settings.blend_db)
            audio = cached(
                key, lambda: blend(before, rate, original, original_rate, settings.blend_db)
            )
        results.append(StepResult(step, before, audio, rate))
    return audio, rate, results
