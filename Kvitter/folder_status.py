"""Remember which recordings in a folder are done, in out/kvitter_status.json.

A recording counts as done only when the user marks it as done while saving.
Each entry stores the SHA-256 of the source file, so a recording whose file
has been replaced is shown as not done again, and the saved output file must
still exist in the out folder.
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path


OUTPUT_FOLDER_NAME = "out"
STATUS_FILENAME = "kvitter_status.json"
STATUS_VERSION = 1


def output_folder_for(folder: str | Path) -> Path:
    """Return the 'out' folder inside the chosen folder."""
    return Path(folder) / OUTPUT_FOLDER_NAME


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _status_path(folder: str | Path) -> Path:
    return output_folder_for(folder) / STATUS_FILENAME


def load_status(folder: str | Path) -> dict[str, dict]:
    """Return the saved entries keyed by source file name, or {} if none."""
    path = _status_path(folder)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    files = data.get("files") if isinstance(data, dict) else None
    return files if isinstance(files, dict) else {}


def _write_status(folder: str | Path, files: dict[str, dict]) -> None:
    path = _status_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(
        json.dumps(
            {"version": STATUS_VERSION, "files": files},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    os.replace(temporary, path)


def mark_done(
    folder: str | Path,
    source: str | Path,
    output: str | Path,
    details: dict | None = None,
) -> dict:
    """Record that a source recording is done, with the file it produced."""
    source_path = Path(source)
    output_path = Path(output)
    files = load_status(folder)
    entry = {
        "sha256": file_sha256(source_path),
        "output": output_path.name,
        "marked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **(details or {}),
    }
    files[source_path.name] = entry
    _write_status(folder, files)
    return entry


def unmark_done(folder: str | Path, source: str | Path) -> None:
    files = load_status(folder)
    if files.pop(Path(source).name, None) is not None:
        _write_status(folder, files)


def done_sources(
    folder: str | Path,
    sources: list[Path],
    hashes: dict[str, str] | None = None,
) -> set[str]:
    """Return names of sources that are marked done, unchanged and still saved.

    ``hashes`` can hold precomputed SHA-256 values keyed by file name.
    """
    files = load_status(folder)
    out = output_folder_for(folder)
    done = set()
    for source in sources:
        entry = files.get(source.name)
        if not isinstance(entry, dict):
            continue
        output_name = entry.get("output")
        if not output_name or not (out / output_name).is_file():
            continue
        current = (hashes or {}).get(source.name) or file_sha256(source)
        if entry.get("sha256") == current:
            done.add(source.name)
    return done


def is_inside(path: str | Path, folder: str | Path) -> bool:
    """True when path is the folder itself or anything below it."""
    resolved = Path(path).resolve()
    root = Path(folder).resolve()
    return resolved == root or root in resolved.parents


def write_allowed(target: str | Path, folder: str | Path) -> bool:
    """Only files inside the out folder may be written, so sources stay untouched."""
    return is_inside(Path(target).parent, output_folder_for(folder))
