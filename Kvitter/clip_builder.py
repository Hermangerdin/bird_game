"""Build a clip of at least 10 seconds from the best parts of a recording."""

from dataclasses import dataclass

import numpy as np

from classifier import WINDOW_SECONDS, WindowScores


TARGET_SECONDS = 10.0
MAX_SECONDS = 20.0
CROSSFADE_SECONDS = 0.05
SNAP_SECONDS = 0.5
MIN_RELATIVE_SCORE = 0.35
OTHER_BIRD_LIMIT = 0.3


@dataclass(frozen=True)
class Segment:
    start: float
    end: float

    @property
    def length(self) -> float:
        return self.end - self.start


def total_length(segments: list[Segment], crossfade: float = CROSSFADE_SECONDS) -> float:
    """Length of the joined clip, counting the overlap of each crossfade."""
    if not segments:
        return 0.0
    return sum(segment.length for segment in segments) - crossfade * (len(segments) - 1)


def merge_segments(segments: list[Segment]) -> list[Segment]:
    """Merge overlapping or touching segments, sorted by time."""
    merged: list[Segment] = []
    for segment in sorted(segments, key=lambda item: item.start):
        if merged and segment.start <= merged[-1].end + 1e-6:
            merged[-1] = Segment(merged[-1].start, max(merged[-1].end, segment.end))
        else:
            merged.append(segment)
    return merged


def _envelope(audio: np.ndarray, sample_rate: int, frame_seconds: float = 0.01) -> np.ndarray:
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    frame = max(1, int(frame_seconds * sample_rate))
    usable = len(samples) // frame * frame
    if usable == 0:
        return np.sqrt(np.mean(samples**2, keepdims=True))
    frames = samples[:usable].reshape(-1, frame)
    return np.sqrt(np.mean(frames**2, axis=1))


def snap_to_quiet(
    time: float,
    audio: np.ndarray,
    sample_rate: int,
    reach: float = SNAP_SECONDS,
) -> float:
    """Move a cut point to the quietest moment within ``reach`` seconds."""
    envelope = _envelope(audio, sample_rate)
    frame_seconds = 0.01
    duration = len(audio) / sample_rate
    first = max(0, int((time - reach) / frame_seconds))
    last = min(len(envelope), int((time + reach) / frame_seconds) + 1)
    if last <= first:
        return float(np.clip(time, 0.0, duration))
    quietest = first + int(np.argmin(envelope[first:last]))
    return float(np.clip((quietest + 0.5) * frame_seconds, 0.0, duration))


def choose_segments(
    scores: WindowScores,
    species: str,
    audio: np.ndarray,
    sample_rate: int,
    target_seconds: float = TARGET_SECONDS,
) -> list[Segment]:
    """Pick the strongest windows for the target bird until there is enough.

    Windows where another bird is detected are used only when there are not
    enough clean ones. Cut points are moved to quiet moments between phrases.
    """
    target = scores.target(species)
    others = scores.other_birds(species)
    if len(target) == 0 or float(target.max()) <= 0:
        return []
    usable = target >= MIN_RELATIVE_SCORE * float(target.max())
    clean = usable & (others < OTHER_BIRD_LIMIT)
    order = sorted(
        np.flatnonzero(usable),
        key=lambda index: (not clean[index], -target[index]),
    )

    chosen: list[Segment] = []
    for index in order:
        start = float(scores.starts[index])
        end = min(start + WINDOW_SECONDS, scores.duration)
        candidate = merge_segments([*chosen, Segment(start, end)])
        if total_length(candidate) > MAX_SECONDS and total_length(chosen) >= target_seconds:
            break
        chosen = candidate
        if total_length(chosen) >= target_seconds:
            break

    duration = len(audio) / sample_rate
    snapped = []
    for segment in chosen:
        start = 0.0 if segment.start <= 0 else snap_to_quiet(segment.start, audio, sample_rate)
        end = duration if segment.end >= duration - 1e-6 else snap_to_quiet(segment.end, audio, sample_rate)
        if end - start > CROSSFADE_SECONDS * 2:
            snapped.append(Segment(start, end))
    return merge_segments(snapped)


def join_segments(
    audio: np.ndarray,
    sample_rate: int,
    segments: list[Segment],
    crossfade: float = CROSSFADE_SECONDS,
) -> np.ndarray:
    """Join segments in the given order with short equal-power crossfades."""
    samples = np.asarray(audio, dtype=np.float32)
    if samples.ndim == 1:
        samples = samples[:, np.newaxis]
    pieces = []
    for segment in segments:
        first = max(0, int(round(segment.start * sample_rate)))
        last = min(len(samples), int(round(segment.end * sample_rate)))
        if last > first:
            pieces.append(samples[first:last].astype(np.float64))
    if not pieces:
        raise ValueError("Det finns inga delar att foga ihop.")

    fade = int(round(crossfade * sample_rate))
    result = pieces[0]
    for piece in pieces[1:]:
        overlap = min(fade, len(result) // 2, len(piece) // 2)
        if overlap < 2:
            result = np.concatenate([result, piece])
            continue
        ramp = np.linspace(0.0, np.pi / 2, overlap)[:, np.newaxis]
        mixed = result[-overlap:] * np.cos(ramp) + piece[:overlap] * np.sin(ramp)
        result = np.concatenate([result[:-overlap], mixed, piece[overlap:]])
    return np.asarray(result, dtype=np.float32)
