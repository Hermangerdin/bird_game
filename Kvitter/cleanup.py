"""Gentle, species-aware clean-up: high-pass filter and spectral gating."""

import numpy as np
from scipy.ndimage import uniform_filter
from scipy.signal import butter, istft, sosfiltfilt, stft


DEFAULT_HIGH_PASS_HZ = 600.0
DEFAULT_NOISE_STRENGTH = 0.5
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


def suggested_high_pass(latin_name: str | None) -> float:
    """Suggested cutoff in Hz for a species, lower for low-voiced birds."""
    if not latin_name:
        return DEFAULT_HIGH_PASS_HZ
    words = latin_name.split()
    for cutoff, genera in sorted(_LOW_CUTOFFS.items()):
        if words and words[0] in genera:
            return cutoff
        if " ".join(words[:2]) in genera:
            return cutoff
    return DEFAULT_HIGH_PASS_HZ


def _as_2d(audio: np.ndarray) -> tuple[np.ndarray, bool]:
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim == 1:
        return samples[:, np.newaxis], True
    return samples, False


def high_pass(audio: np.ndarray, sample_rate: int, cutoff_hz: float) -> np.ndarray:
    """Zero-phase 4th-order Butterworth high-pass (no smearing of attacks)."""
    if cutoff_hz <= 0:
        return np.asarray(audio, dtype=np.float32)
    nyquist = sample_rate / 2
    if cutoff_hz >= nyquist * 0.9:
        raise ValueError("Filtrets gränsfrekvens är för hög för samplingsfrekvensen.")
    samples, was_mono = _as_2d(audio)
    if samples.shape[0] < 30:
        return np.asarray(audio, dtype=np.float32)
    sos = butter(4, cutoff_hz, btype="highpass", fs=sample_rate, output="sos")
    filtered = sosfiltfilt(sos, samples, axis=0)
    filtered = filtered[:, 0] if was_mono else filtered
    return np.asarray(filtered, dtype=np.float32)


def reduce_noise(
    audio: np.ndarray,
    sample_rate: int,
    strength: float = 0.7,
    noise_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Turn down steady background hiss with spectral gating.

    The noise profile per frequency comes from the frames in ``noise_mask``
    (a boolean per sample, True where only background is heard). Without a
    mask, the quietest 20 % of frames are used. ``strength`` is how much of
    the noise is removed: 0.7 removes about 70 %, which keeps the song natural.
    """
    if not 0 <= strength <= 1:
        raise ValueError("Styrkan måste ligga mellan 0 och 1.")
    samples, was_mono = _as_2d(audio)
    if strength == 0 or samples.shape[0] < 2048:
        return np.asarray(audio, dtype=np.float32)

    segment = 1024 if sample_rate <= 24_000 else 2048
    hop = segment // 4
    cleaned_channels = []
    for channel in samples.T:
        _, _, spectrum = stft(channel, sample_rate, nperseg=segment, noverlap=segment - hop)
        magnitude_db = 20 * np.log10(np.abs(spectrum) + 1e-10)
        frame_count = magnitude_db.shape[1]
        if noise_mask is not None and np.any(noise_mask):
            frame_centres = np.clip(
                (np.arange(frame_count) * hop), 0, len(noise_mask) - 1
            ).astype(int)
            noise_frames = np.asarray(noise_mask)[frame_centres]
            if noise_frames.sum() < 5:
                noise_frames = None
        else:
            noise_frames = None
        if noise_frames is None:
            frame_energy = magnitude_db.mean(axis=0)
            noise_frames = frame_energy <= np.quantile(frame_energy, 0.2)
        noise = magnitude_db[:, noise_frames]
        threshold = noise.mean(axis=1) + 1.5 * noise.std(axis=1)
        above = magnitude_db - threshold[:, np.newaxis]
        # Soft mask: 0 at the noise threshold, 1 from 6 dB above it.
        mask = np.clip(above / 6.0, 0.0, 1.0)
        mask = uniform_filter(mask, size=(3, 5), mode="nearest")
        gain = 1.0 - strength * (1.0 - mask)
        _, restored = istft(spectrum * gain, sample_rate, nperseg=segment, noverlap=segment - hop)
        restored = restored[: len(channel)]
        if len(restored) < len(channel):
            restored = np.pad(restored, (0, len(channel) - len(restored)))
        cleaned_channels.append(restored)
    cleaned = np.column_stack(cleaned_channels)
    cleaned = cleaned[:, 0] if was_mono else cleaned
    return np.asarray(cleaned, dtype=np.float32)
