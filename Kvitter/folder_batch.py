"""Folder input: read bird names from file names, level a folder, write reports."""

import csv
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

import soundfile as sf

from audio_io import SUPPORTED_AUDIO_EXTENSIONS, load_audio
from folder_status import output_folder_for
from loudness import (
    DEFAULT_CEILING_DBTP,
    DEFAULT_TARGET_LUFS,
    normalize_loudness,
)


TARGET_SECONDS = 10.0
LICENCES_FILENAME = "licences.csv"
CREDITS_FILENAME = "credits.csv"
REPORT_FILENAME = "loudness_report.csv"
CHANGES_TEXT = "Redigerad: ljudstyrka normaliserad"
_NAME_PATTERN = re.compile(
    r"^XC\s*(?P<xc>\d+)\s*-\s*(?P<name>.+?)\s*-\s*(?P<latin>.+?)"
    r"(?:\s*\(\d+\))?$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RecordingName:
    """Bird details read from a file name like 'XC705883 - knölsvan - Cygnus olor'."""

    xc_number: str | None
    name: str
    latin_name: str | None

    @property
    def species(self) -> str | None:
        """The binomial (genus and species) without any subspecies."""
        if not self.latin_name:
            return None
        return " ".join(self.latin_name.split()[:2])

    @property
    def xeno_canto_url(self) -> str | None:
        if not self.xc_number:
            return None
        return f"https://xeno-canto.org/{self.xc_number}"


def parse_recording_name(filename: str | Path) -> RecordingName:
    """Read XC number, Swedish name and Latin name from a file name."""
    stem = Path(filename).stem.strip()
    match = _NAME_PATTERN.match(stem)
    if match is None:
        return RecordingName(xc_number=None, name=stem, latin_name=None)
    return RecordingName(
        xc_number=match["xc"],
        name=match["name"].strip(),
        latin_name=match["latin"].strip(),
    )


def list_audio_files(folder: str | Path) -> list[Path]:
    """Return the audio files directly inside a folder, sorted by name."""
    directory = Path(folder)
    if not directory.is_dir():
        raise ValueError(f"Mappen finns inte: {directory}")
    extensions = {f".{extension}" for extension in SUPPORTED_AUDIO_EXTENSIONS}
    return sorted(
        (
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in extensions
        ),
        key=lambda path: path.name.lower(),
    )


def default_output_folder(folder: str | Path) -> Path:
    """Put results in the 'out' folder inside the chosen folder."""
    return output_folder_for(folder)


def read_licences(path: str | Path) -> dict[str, dict[str, str]]:
    """Read licences.csv (columns: xc, recordist, licence) keyed by XC number."""
    licences: dict[str, dict[str, str]] = {}
    file_path = Path(path)
    if not file_path.is_file():
        return licences
    with file_path.open(newline="", encoding="utf-8-sig") as handle:
        sample = handle.read(2048)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        for row in csv.DictReader(handle, dialect=dialect):
            cleaned = {
                (key or "").strip().lower(): (value or "").strip()
                for key, value in row.items()
            }
            number = re.sub(r"\D", "", cleaned.get("xc", ""))
            if number:
                licences[number] = cleaned
    return licences


@dataclass(frozen=True)
class FileResult:
    source: Path
    output: Path | None
    recording: RecordingName
    duration_seconds: float
    input_lufs: float | None = None
    input_true_peak_dbtp: float | None = None
    gain_db: float | None = None
    limited_db: float | None = None
    output_lufs: float | None = None
    output_true_peak_dbtp: float | None = None
    clipped_input: bool = False
    target_lufs: float = DEFAULT_TARGET_LUFS
    error: str | None = None

    @property
    def notes(self) -> list[str]:
        notes = []
        if self.error:
            notes.append(self.error)
        if self.clipped_input:
            notes.append("Originalet verkar klippt (överstyrt)")
        if self.limited_db is not None and self.limited_db > 3:
            notes.append(f"Kraftig begränsning ({self.limited_db:.1f} dB), lyssna igenom")
        if self.output_lufs is not None and self.output_lufs < self.target_lufs - 1:
            notes.append(
                f"Når inte målnivån ({self.output_lufs:.1f} LUFS) utan kraftig begränsning"
            )
        if self.duration_seconds < TARGET_SECONDS:
            notes.append(f"Kortare än {TARGET_SECONDS:.0f} s")
        return notes

    @property
    def status(self) -> str:
        if self.error:
            return "Fel"
        return "Kontrollera" if self.notes else "OK"


def _round(value: float | None) -> str:
    return "" if value is None else f"{value:.1f}"


def process_folder(
    folder: str | Path,
    output_folder: str | Path,
    target_lufs: float = DEFAULT_TARGET_LUFS,
    ceiling_dbtp: float = DEFAULT_CEILING_DBTP,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> list[FileResult]:
    """Normalise every audio file in a folder and write WAV files and reports."""
    sources = list_audio_files(folder)
    output_directory = Path(output_folder)
    if output_directory.resolve() == Path(folder).resolve():
        raise ValueError("Välj en annan mapp för resultatet än källmappen.")
    output_directory.mkdir(parents=True, exist_ok=True)

    results = []
    for index, source in enumerate(sources):
        if progress_callback is not None:
            progress_callback(index, len(sources), source.name)
        recording = parse_recording_name(source)
        try:
            audio, sample_rate = load_audio(source)
        except (RuntimeError, ValueError, OSError) as error:
            results.append(
                FileResult(source, None, recording, 0.0, error=f"Kunde inte läsas: {error}")
            )
            continue
        duration = len(audio) / sample_rate
        try:
            leveled = normalize_loudness(audio, sample_rate, target_lufs, ceiling_dbtp)
        except ValueError as error:
            results.append(FileResult(source, None, recording, duration, error=str(error)))
            continue
        destination = output_directory / f"{source.stem}.wav"
        sf.write(destination, leveled.audio, sample_rate, subtype="PCM_16")
        results.append(
            FileResult(
                source=source,
                output=destination,
                recording=recording,
                duration_seconds=duration,
                input_lufs=leveled.input_lufs,
                input_true_peak_dbtp=leveled.input_true_peak_dbtp,
                gain_db=leveled.gain_db,
                limited_db=leveled.limited_db,
                output_lufs=leveled.output_lufs,
                output_true_peak_dbtp=leveled.output_true_peak_dbtp,
                clipped_input=leveled.clipped_input,
                target_lufs=target_lufs,
            )
        )
    if progress_callback is not None:
        progress_callback(len(sources), len(sources), "")

    write_report(results, output_directory / REPORT_FILENAME)
    licences = read_licences(Path(folder) / LICENCES_FILENAME)
    write_credits(results, licences, output_directory / CREDITS_FILENAME)
    return results


def report_rows(results: Iterable[FileResult]) -> list[dict[str, str]]:
    return [
        {
            "fil": result.source.name,
            "fågel": result.recording.name,
            "xc": result.recording.xc_number or "",
            "längd_s": f"{result.duration_seconds:.1f}",
            "lufs_före": _round(result.input_lufs),
            "toppnivå_före_dbtp": _round(result.input_true_peak_dbtp),
            "förstärkning_db": _round(result.gain_db),
            "begränsning_db": _round(result.limited_db),
            "lufs_efter": _round(result.output_lufs),
            "toppnivå_efter_dbtp": _round(result.output_true_peak_dbtp),
            "status": result.status,
            "noteringar": "; ".join(result.notes),
        }
        for result in results
    ]


def write_report(results: Iterable[FileResult], path: Path) -> None:
    rows = report_rows(results)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        fieldnames = list(rows[0]) if rows else ["fil"]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_credits(
    results: Iterable[FileResult],
    licences: dict[str, dict[str, str]],
    path: Path,
    changes: str = CHANGES_TEXT,
) -> None:
    """Write one credit line per exported file; unknown licences are marked."""
    fieldnames = [
        "fil",
        "fågel",
        "latinskt_namn",
        "xc",
        "länk",
        "inspelare",
        "licens",
        "ändringar",
    ]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for result in results:
            if result.output is None:
                continue
            recording = result.recording
            licence = licences.get(recording.xc_number or "", {})
            writer.writerow(
                {
                    "fil": result.output.name,
                    "fågel": recording.name,
                    "latinskt_namn": recording.latin_name or "",
                    "xc": f"XC{recording.xc_number}" if recording.xc_number else "",
                    "länk": recording.xeno_canto_url or "",
                    "inspelare": licence.get("recordist", "") or "OKÄND, kontrollera",
                    "licens": licence.get("licence", "") or "OKÄND, kontrollera",
                    "ändringar": changes,
                }
            )
