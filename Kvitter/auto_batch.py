"""Automatic run over a whole folder: separate, rank, clean, clip, level, report.

Nothing here marks a sound as done; that only happens when the user saves a
sound in the app and ticks the box.
"""

import csv
import hashlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from audio_io import audio_to_wav_bytes
from classifier import PerchClassifier
from cleanup import DEFAULT_NOISE_STRENGTH, suggested_high_pass
from clip_builder import TARGET_SECONDS
from folder_batch import (
    LICENCES_FILENAME,
    RecordingName,
    list_audio_files,
    parse_recording_name,
    read_licences,
    write_credits,
)
from folder_status import output_folder_for, write_allowed
from loudness import DEFAULT_TARGET_LUFS, normalize_loudness
from pipeline import (
    CleanupSettings,
    analyse_track,
    build_automatic_clip,
    load_tracks,
    run_separation,
)


REVIEW_FILENAME = "auto_review.csv"
CREDITS_FILENAME = "auto_credits.csv"
CHANGES_TEXT = (
    "Redigerad: fågeln separerad (Bird-MixIT), brus dämpat, delar klippta "
    "och ihopfogade, ljudstyrka normaliserad"
)
OUTPUT_SUFFIX = "_auto"


def default_settings(latin_name: str | None) -> CleanupSettings:
    return CleanupSettings(
        high_pass_hz=suggested_high_pass(latin_name),
        noise_strength=DEFAULT_NOISE_STRENGTH,
    )


def auto_output_name(source: Path) -> str:
    return f"{source.stem}{OUTPUT_SUFFIX}.wav"


@dataclass
class AutoResult:
    source: Path
    recording: RecordingName
    output: Path | None = None
    track: str = ""
    target_score: float | None = None
    clip_seconds: float = 0.0
    other_species: list[str] = field(default_factory=list)
    cleanup_removed: bool = False
    output_lufs: float | None = None
    limited_db: float | None = None
    error: str | None = None

    @property
    def notes(self) -> list[str]:
        notes = []
        if self.error:
            notes.append(self.error)
            return notes
        if self.clip_seconds < TARGET_SECONDS:
            notes.append(f"Kortare än {TARGET_SECONDS:.0f} s ({self.clip_seconds:.1f} s)")
        if self.target_score is not None and self.target_score < 0.5:
            notes.append("Modellen är osäker på fågeln")
        if self.other_species:
            notes.append("Andra fåglar i spåret: " + ", ".join(self.other_species))
        if self.cleanup_removed:
            notes.append("Rensningen försämrade sången och användes inte")
        if self.limited_db is not None and self.limited_db > 3:
            notes.append(f"Kraftig begränsning ({self.limited_db:.1f} dB)")
        return notes

    @property
    def status(self) -> str:
        if self.error:
            return "Fel"
        return "Kontrollera" if self.notes else "OK"


def process_one(
    source: Path,
    classifier: PerchClassifier,
    output_directory: Path,
    folder: Path,
    target_lufs: float,
    separate: Callable[[str, bytes, str], list[Path]],
) -> AutoResult:
    recording = parse_recording_name(source)
    result = AutoResult(source=source, recording=recording)
    species = recording.species
    if not species:
        result.error = "Latinskt namn saknas i filnamnet"
        return result
    source_bytes = source.read_bytes()
    source_id = hashlib.sha256(source_bytes).hexdigest()
    try:
        track_paths = separate(source.name, source_bytes, source_id)
        tracks = load_tracks(track_paths)
    except Exception as error:  # noqa: BLE001 - shown in the review list
        result.error = f"Separeringen misslyckades: {str(error)[-300:]}"
        return result

    analyses = [
        analyse_track(classifier, name, audio, rate, species)
        for name, audio, rate in tracks
    ]
    if analyses and analyses[0].scores.index_of(species) is None:
        result.error = f"{species} finns inte i artmodellen"
        return result
    try:
        clip = build_automatic_clip(
            classifier, analyses, species, default_settings(recording.latin_name)
        )
        leveled = normalize_loudness(clip.audio, clip.sample_rate, target_lufs)
    except ValueError as error:
        result.error = str(error)
        return result

    destination = output_directory / auto_output_name(source)
    if not write_allowed(destination, folder):
        result.error = "Får bara spara i out-mappen"
        return result
    destination.write_bytes(audio_to_wav_bytes(leveled.audio, clip.sample_rate))

    result.output = destination
    result.track = clip.track.name
    result.target_score = clip.track.target_score
    result.clip_seconds = clip.length
    result.other_species = [name for name, _ in clip.track.other_species[:3]]
    result.cleanup_removed = clip.quality is not None and clip.quality.damaged
    result.output_lufs = leveled.output_lufs
    result.limited_db = leveled.limited_db
    return result


def run_folder_automatically(
    folder: str | Path,
    classifier: PerchClassifier,
    target_lufs: float = DEFAULT_TARGET_LUFS,
    skip: Iterable[str] = (),
    separate: Callable[[str, bytes, str], list[Path]] = run_separation,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> list[AutoResult]:
    """Make an automatic clip for every file not in ``skip`` and write reports."""
    folder = Path(folder)
    skipped = set(skip)
    sources = [path for path in list_audio_files(folder) if path.name not in skipped]
    output_directory = output_folder_for(folder)
    output_directory.mkdir(parents=True, exist_ok=True)

    results = []
    for index, source in enumerate(sources):
        if progress_callback is not None:
            progress_callback(index, len(sources), source.name)
        try:
            results.append(
                process_one(
                    source, classifier, output_directory, folder, target_lufs, separate
                )
            )
        except (OSError, RuntimeError) as error:
            results.append(
                AutoResult(source, parse_recording_name(source), error=str(error))
            )
    if progress_callback is not None:
        progress_callback(len(sources), len(sources), "")

    write_review(results, output_directory / REVIEW_FILENAME)
    write_credits(
        results,
        read_licences(folder / LICENCES_FILENAME),
        output_directory / CREDITS_FILENAME,
        changes=CHANGES_TEXT,
    )
    return results


def review_rows(results: Iterable[AutoResult]) -> list[dict[str, str]]:
    return [
        {
            "fil": result.source.name,
            "fågel": result.recording.name,
            "sparad_som": result.output.name if result.output else "",
            "spår": result.track,
            "säkerhet": "" if result.target_score is None else f"{result.target_score:.2f}",
            "längd_s": f"{result.clip_seconds:.1f}",
            "lufs": "" if result.output_lufs is None else f"{result.output_lufs:.1f}",
            "status": result.status,
            "noteringar": "; ".join(result.notes),
        }
        for result in results
    ]


def write_review(results: Iterable[AutoResult], path: Path) -> None:
    rows = review_rows(results)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]) if rows else ["fil"])
        writer.writeheader()
        writer.writerows(rows)
