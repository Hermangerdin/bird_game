"""Loudness normalisation (ITU-R BS.1770 LUFS) with a true-peak limiter."""

from dataclasses import dataclass

import numpy as np
import pyloudnorm
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import resample_poly


DEFAULT_TARGET_LUFS = -20.0
DEFAULT_CEILING_DBTP = -1.0
OVERSAMPLING = 4
LIMITER_WINDOW_SECONDS = 0.03
HEAVY_LIMITING_DB = 3.0
CLIP_LEVEL = 0.999
CLIP_RUN_SAMPLES = 3
MINIMUM_SECONDS = 0.4
LOUDNESS_PASSES = 4
LOUDNESS_TOLERANCE_LU = 0.3
MAX_LIMITING_DB = 6.0


@dataclass(frozen=True)
class LoudnessResult:
    """Normalised audio plus the measurements behind it."""

    audio: np.ndarray
    input_lufs: float
    input_true_peak_dbtp: float
    gain_db: float
    limited_db: float
    output_lufs: float
    output_true_peak_dbtp: float
    clipped_input: bool

    @property
    def heavily_limited(self) -> bool:
        return self.limited_db > HEAVY_LIMITING_DB


def _as_2d(audio: np.ndarray) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim == 1:
        samples = samples[:, np.newaxis]
    if samples.ndim != 2 or samples.shape[0] == 0:
        raise ValueError("Ljudet måste innehålla sampel i en eller två dimensioner.")
    if not np.all(np.isfinite(samples)):
        raise ValueError("Ljudet innehåller ogiltiga värden.")
    return samples


def _to_db(value: float) -> float:
    return float(20 * np.log10(value)) if value > 0 else float("-inf")


def integrated_loudness(audio: np.ndarray, sample_rate: int) -> float:
    """Return integrated loudness in LUFS, or -inf for silent audio."""
    samples = _as_2d(audio)
    if samples.shape[0] < MINIMUM_SECONDS * sample_rate:
        raise ValueError(
            f"Ljudet måste vara minst {MINIMUM_SECONDS} sekunder för att mätas."
        )
    meter = pyloudnorm.Meter(sample_rate)
    return float(meter.integrated_loudness(samples))


def _oversampled_peaks(audio: np.ndarray) -> np.ndarray:
    """Return the per-sample peak magnitude of a 4x oversampled signal."""
    samples = _as_2d(audio)
    upsampled = resample_poly(samples, OVERSAMPLING, 1, axis=0)
    upsampled = upsampled[: samples.shape[0] * OVERSAMPLING]
    peaks = np.max(np.abs(upsampled), axis=1)
    return peaks.reshape(samples.shape[0], OVERSAMPLING).max(axis=1)


def true_peak(audio: np.ndarray) -> float:
    """Return the true peak in dBTP, estimated with 4x oversampling."""
    return _to_db(float(np.max(_oversampled_peaks(audio))))


def has_clipping(audio: np.ndarray) -> bool:
    """Detect samples above full scale or runs of samples stuck at full scale."""
    samples = _as_2d(audio)
    magnitude = np.abs(samples)
    if np.any(magnitude > 1.0):
        return True
    stuck = magnitude >= CLIP_LEVEL
    run = stuck[: stuck.shape[0] - CLIP_RUN_SAMPLES + 1]
    for offset in range(1, CLIP_RUN_SAMPLES):
        run = run & stuck[offset : stuck.shape[0] - CLIP_RUN_SAMPLES + 1 + offset]
    return bool(np.any(run))


def limit_true_peak(
    audio: np.ndarray,
    sample_rate: int,
    ceiling_dbtp: float = DEFAULT_CEILING_DBTP,
) -> np.ndarray:
    """Reduce gain smoothly around peaks so the true peak stays below the ceiling."""
    samples = _as_2d(audio)
    ceiling = 10 ** (ceiling_dbtp / 20)
    peaks = _oversampled_peaks(samples)
    if float(np.max(peaks)) <= ceiling:
        return samples

    required = np.minimum(1.0, ceiling / np.maximum(peaks, 1e-12))
    window = max(1, int(round(LIMITER_WINDOW_SECONDS * sample_rate)))
    held = minimum_filter1d(required, size=2 * window + 1, mode="nearest")
    gain = uniform_filter1d(held, size=window, mode="nearest")
    limited = samples * gain[:, np.newaxis]

    remaining = _oversampled_peaks(limited).max()
    if remaining > ceiling:
        limited *= ceiling / remaining
    return limited


def normalize_loudness(
    audio: np.ndarray,
    sample_rate: int,
    target_lufs: float = DEFAULT_TARGET_LUFS,
    ceiling_dbtp: float = DEFAULT_CEILING_DBTP,
) -> LoudnessResult:
    """Gain audio to the target loudness, then limit true peaks to the ceiling."""
    if not np.isfinite(target_lufs) or not -40 <= target_lufs <= -5:
        raise ValueError("Målnivån måste ligga mellan -40 och -5 LUFS.")
    if not np.isfinite(ceiling_dbtp) or ceiling_dbtp > 0:
        raise ValueError("Toppnivån måste vara högst 0 dBTP.")

    samples = _as_2d(audio)
    samples = samples - np.mean(samples, axis=0)
    clipped = has_clipping(audio)
    input_lufs = integrated_loudness(samples, sample_rate)
    input_peak = true_peak(samples)
    if not np.isfinite(input_lufs):
        raise ValueError("Ljudet är för tyst för att mätas.")

    gain_db = target_lufs - input_lufs
    # Limiting lowers loudness a little, so raise the gain and limit again
    # until the result lands near the target. Never limit more than
    # MAX_LIMITING_DB: peaky recordings then end up a bit quieter instead of
    # being squashed.
    max_gain_db = ceiling_dbtp + MAX_LIMITING_DB - input_peak
    gain_db = min(gain_db, max_gain_db)
    for _ in range(LOUDNESS_PASSES):
        gained = samples * 10 ** (gain_db / 20)
        limited = limit_true_peak(gained, sample_rate, ceiling_dbtp)
        output_lufs = integrated_loudness(limited, sample_rate)
        shortfall = target_lufs - output_lufs
        if abs(shortfall) <= LOUDNESS_TOLERANCE_LU or gain_db >= max_gain_db:
            break
        gain_db = min(gain_db + shortfall, max_gain_db)
    gained_peak = input_peak + gain_db
    output_peak = true_peak(limited)
    return LoudnessResult(
        audio=np.asarray(limited, dtype=np.float32),
        input_lufs=input_lufs,
        input_true_peak_dbtp=input_peak,
        gain_db=gain_db,
        limited_db=max(0.0, gained_peak - ceiling_dbtp),
        output_lufs=output_lufs,
        output_true_peak_dbtp=output_peak,
        clipped_input=clipped,
    )
