"""Separation, track ranking, clean-up, automatic clip and quality check."""

import os
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from audio_io import load_audio
from classifier import WINDOW_SECONDS, PerchClassifier, WindowScores
from cleanup import high_pass, reduce_noise
from clip_builder import Segment, choose_segments, join_segments, total_length


APP_DIR = Path(__file__).resolve().parent
SEPARATION_OUTPUT_DIR = APP_DIR / "output" / "bird_mixit"
SEPARATION_MODEL_DIR = APP_DIR / ".models" / "bird_mixit" / "output_sources4"
SEPARATION_PYTHON = APP_DIR / ".venv-separation" / "Scripts" / "python.exe"
CLASSIFIER_MODEL_DIR = APP_DIR / ".models" / "perch_v2"
SOURCE_COUNT = 4
QUALITY_DROP_LIMIT = 0.8
TOP_WINDOWS = 3


def separation_folder(source_name: str, source_id: str) -> Path:
    return SEPARATION_OUTPUT_DIR / f"{Path(source_name).stem}_{source_id[:10]}"


def existing_separation(source_name: str, source_id: str) -> list[Path]:
    """Tracks from an earlier separation of the same file, if all are there."""
    files = sorted(separation_folder(source_name, source_id).glob("source_*.wav"))
    return files if len(files) == SOURCE_COUNT else []


def run_separation(
    source_name: str,
    source_bytes: bytes,
    source_id: str,
    python: Path = SEPARATION_PYTHON,
) -> list[Path]:
    """Run Bird-MixIT in its own environment, or reuse an earlier result."""
    existing = existing_separation(source_name, source_id)
    if existing:
        return existing
    output_dir = separation_folder(source_name, source_id)
    with tempfile.TemporaryDirectory(prefix="kvitter-separation-") as temp_dir:
        input_path = Path(temp_dir) / f"input{Path(source_name).suffix.lower()}"
        input_path.write_bytes(source_bytes)
        environment = os.environ.copy()
        environment["TF_CPP_MIN_LOG_LEVEL"] = "2"
        result = subprocess.run(
            [
                str(python),
                str(APP_DIR / "separation_worker.py"),
                "--input",
                str(input_path),
                "--model-dir",
                str(SEPARATION_MODEL_DIR),
                "--output-dir",
                str(output_dir),
            ],
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
            env=environment,
        )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout)[-4000:])
    files = sorted(output_dir.glob("source_*.wav"))
    if len(files) != SOURCE_COUNT:
        raise RuntimeError(f"Modellen skapade {len(files)} spår i stället för {SOURCE_COUNT}.")
    return files


@dataclass
class TrackAnalysis:
    name: str
    audio: np.ndarray
    sample_rate: int
    scores: WindowScores
    target_score: float
    other_score: float
    other_species: list[tuple[str, float]] = field(default_factory=list)

    @property
    def rank_value(self) -> float:
        return self.target_score - 0.5 * self.other_score


def analyse_track(
    classifier: PerchClassifier,
    name: str,
    audio: np.ndarray,
    sample_rate: int,
    species: str,
    progress_callback: Callable[[int, int], None] | None = None,
) -> TrackAnalysis:
    scores = classifier.score(audio, sample_rate, progress_callback=progress_callback)
    target = scores.target(species)
    best = np.argsort(target)[::-1][:TOP_WINDOWS]
    return TrackAnalysis(
        name=name,
        audio=audio,
        sample_rate=sample_rate,
        scores=scores,
        target_score=float(target[best].mean()) if len(best) else 0.0,
        other_score=float(scores.other_birds(species)[best].mean()) if len(best) else 0.0,
        other_species=scores.other_species_found(species),
    )


def rank_tracks(analyses: list[TrackAnalysis]) -> list[TrackAnalysis]:
    """Best track first: strong target bird, little else at the same time."""
    return sorted(analyses, key=lambda analysis: analysis.rank_value, reverse=True)


def noise_mask(
    scores: WindowScores,
    species: str,
    sample_count: int,
    sample_rate: int,
) -> np.ndarray:
    """True for samples where no window detects the target or other birds."""
    target = scores.target(species)
    others = scores.other_birds(species)
    peak = float(target.max()) if len(target) else 0.0
    busy = np.zeros(sample_count, dtype=bool)
    for start, target_value, other_value in zip(scores.starts, target, others):
        if target_value >= 0.1 * peak or other_value >= 0.2:
            first = int(start * sample_rate)
            busy[first : first + int(WINDOW_SECONDS * sample_rate)] = True
    return ~busy


@dataclass(frozen=True)
class CleanupSettings:
    high_pass_hz: float = 0.0
    noise_strength: float = 0.0


def clean_audio(
    audio: np.ndarray,
    sample_rate: int,
    settings: CleanupSettings,
    scores: WindowScores | None = None,
    species: str | None = None,
) -> np.ndarray:
    """High-pass and noise reduction. With scores, the noise profile comes
    from the parts where no bird is heard; otherwise from the quietest parts."""
    if settings.high_pass_hz > 0:
        audio = high_pass(audio, sample_rate, settings.high_pass_hz)
    if settings.noise_strength > 0:
        mask = None
        if scores is not None and species:
            mask = noise_mask(scores, species, len(audio), sample_rate)
        audio = reduce_noise(audio, sample_rate, settings.noise_strength, mask)
    return np.asarray(audio, dtype=np.float32)


def clean_track(
    analysis: TrackAnalysis,
    species: str,
    settings: CleanupSettings,
) -> np.ndarray:
    return clean_audio(
        analysis.audio, analysis.sample_rate, settings, analysis.scores, species
    )


@dataclass(frozen=True)
class QualityCheck:
    before: float
    after: float

    @property
    def damaged(self) -> bool:
        return self.before > 0 and self.after < QUALITY_DROP_LIMIT * self.before


def target_strength(
    classifier: PerchClassifier,
    audio: np.ndarray,
    sample_rate: int,
    species: str,
) -> float:
    scores = classifier.score(audio, sample_rate, hop=WINDOW_SECONDS / 2)
    target = scores.target(species)
    return float(np.sort(target)[::-1][:TOP_WINDOWS].mean()) if len(target) else 0.0


def check_quality(
    classifier: PerchClassifier,
    raw_clip: np.ndarray,
    cleaned_clip: np.ndarray,
    sample_rate: int,
    species: str,
) -> QualityCheck:
    """Compare how clearly the model hears the bird before and after clean-up."""
    return QualityCheck(
        before=target_strength(classifier, raw_clip, sample_rate, species),
        after=target_strength(classifier, cleaned_clip, sample_rate, species),
    )


@dataclass
class AutomaticClip:
    track: TrackAnalysis
    ranking: list[TrackAnalysis]
    segments: list[Segment]
    audio: np.ndarray
    sample_rate: int
    quality: QualityCheck | None
    used_cleanup: bool

    @property
    def length(self) -> float:
        return total_length(self.segments)


def clip_from_segments(
    classifier: PerchClassifier | None,
    raw_audio: np.ndarray,
    cleaned: np.ndarray,
    sample_rate: int,
    segments: list[Segment],
    species: str | None,
    settings: CleanupSettings,
) -> tuple[np.ndarray, QualityCheck | None, bool]:
    """Join segments of a cleaned track, falling back to the raw audio if the
    clean-up makes the bird clearly harder to hear.

    Returns the clip, the quality check (None without a classifier, a species
    or clean-up) and whether the clean-up was kept.
    """
    clip = join_segments(cleaned, sample_rate, segments)
    used_cleanup = settings.high_pass_hz > 0 or settings.noise_strength > 0
    if not used_cleanup or classifier is None or not species:
        return clip, None, used_cleanup
    raw_clip = join_segments(raw_audio, sample_rate, segments)
    quality = check_quality(classifier, raw_clip, clip, sample_rate, species)
    if quality.damaged:
        return raw_clip, quality, False
    return clip, quality, True


def build_automatic_clip(
    classifier: PerchClassifier,
    analyses: list[TrackAnalysis],
    species: str,
    settings: CleanupSettings,
    track_name: str | None = None,
    cleaned: np.ndarray | None = None,
) -> AutomaticClip:
    """Clean a track (the best one unless ``track_name`` is given) and join its
    best parts into one clip."""
    ranking = rank_tracks(analyses)
    track = next((item for item in ranking if item.name == track_name), ranking[0])
    segments = choose_segments(track.scores, species, track.audio, track.sample_rate)
    if not segments:
        raise ValueError("Fågeln hittades inte i spåret.")
    if cleaned is None:
        cleaned = clean_track(track, species, settings)
    clip, quality, used_cleanup = clip_from_segments(
        classifier, track.audio, cleaned, track.sample_rate, segments, species, settings
    )
    return AutomaticClip(
        track=track,
        ranking=ranking,
        segments=segments,
        audio=clip,
        sample_rate=track.sample_rate,
        quality=quality,
        used_cleanup=used_cleanup,
    )


def load_tracks(paths: list[Path]) -> list[tuple[str, np.ndarray, int]]:
    tracks = []
    for path in paths:
        audio, sample_rate = load_audio(path)
        tracks.append((path.stem, audio, sample_rate))
    return tracks
