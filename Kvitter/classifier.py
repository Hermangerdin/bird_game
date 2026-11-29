"""Bird species scores per time window with Google's Perch v2 model (Apache-2.0).

Kvitter uses the Western Palearctic slice of Perch v2 converted to ONNX, which
keeps every European bird species and runs with ONNX Runtime on a normal CPU.
The model takes 5 seconds of 32 kHz mono audio and returns one logit per class;
confidence is a softmax over the model's classes.
"""

import hashlib
import math
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly


MODEL_BASE_URL = (
    "https://huggingface.co/tphakala/Perch-v2-Models/resolve/main/"
    "regional/western-palearctic/"
)
MODEL_FILENAME = "perch-v2-western-palearctic-no-dft-fp32-b2.onnx"
MODEL_SIZE = 89_544_070
MODEL_SHA256 = "300ce27c072e4dfc1ddb758578bf914e801032b0572df5bc85ccef09597a8150"
LABELS_FILENAME = "perch-v2-western-palearctic-labels-b2.txt"
MODEL_SAMPLE_RATE = 32_000
WINDOW_SECONDS = 5.0
DEFAULT_HOP_SECONDS = 1.0
OTHER_SPECIES_THRESHOLD = 0.2
_SPECIES_PATTERN = re.compile(r"^[A-Z][a-z]+ [a-z]+$")


def species_key(name: str) -> str:
    """Genus and species in lower case, without subspecies."""
    return " ".join(name.lower().split()[:2])


def is_species_label(label: str) -> bool:
    """True for 'Genus species' labels, false for sound events like 'Aircraft'."""
    return bool(_SPECIES_PATTERN.match(label.strip()))


def model_is_ready(model_dir: str | Path) -> bool:
    directory = Path(model_dir)
    model = directory / MODEL_FILENAME
    return (
        model.is_file()
        and model.stat().st_size == MODEL_SIZE
        and (directory / LABELS_FILENAME).is_file()
    )


def download_model(
    model_dir: str | Path,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> Path:
    """Download the model and labels once and check the model's SHA-256."""
    directory = Path(model_dir)
    directory.mkdir(parents=True, exist_ok=True)
    for filename, expected_size, expected_sha in (
        (LABELS_FILENAME, None, None),
        (MODEL_FILENAME, MODEL_SIZE, MODEL_SHA256),
    ):
        destination = directory / filename
        if destination.is_file() and (
            expected_size is None or destination.stat().st_size == expected_size
        ):
            continue
        partial = destination.with_suffix(destination.suffix + ".part")
        request = urllib.request.Request(
            MODEL_BASE_URL + filename,
            headers={"User-Agent": "Kvitter/1.0"},
        )
        digest = hashlib.sha256()
        downloaded = 0
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                total = expected_size or int(response.headers.get("Content-Length", 0))
                with partial.open("wb") as handle:
                    while chunk := response.read(1024 * 1024):
                        handle.write(chunk)
                        digest.update(chunk)
                        downloaded += len(chunk)
                        if progress_callback is not None and total:
                            progress_callback(downloaded, total, filename)
            if expected_sha is not None and digest.hexdigest() != expected_sha:
                raise ValueError(f"Kontrollsumman stämmer inte för {filename}.")
            partial.replace(destination)
        except Exception:
            partial.unlink(missing_ok=True)
            raise
    return directory


def to_model_input(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    """Downmix to mono and resample to 32 kHz."""
    samples = np.asarray(audio, dtype=np.float32)
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    if sample_rate != MODEL_SAMPLE_RATE:
        divisor = math.gcd(int(sample_rate), MODEL_SAMPLE_RATE)
        samples = resample_poly(
            samples, MODEL_SAMPLE_RATE // divisor, int(sample_rate) // divisor
        )
    return np.asarray(samples, dtype=np.float32)


def window_starts(duration: float, hop: float = DEFAULT_HOP_SECONDS) -> np.ndarray:
    """Start times of 5-second windows covering the whole recording."""
    if duration <= WINDOW_SECONDS:
        return np.array([0.0])
    starts = np.arange(0.0, duration - WINDOW_SECONDS + 1e-9, hop)
    if starts[-1] < duration - WINDOW_SECONDS - 1e-6:
        starts = np.append(starts, duration - WINDOW_SECONDS)
    return starts


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - logits.max(axis=-1, keepdims=True)
    exponent = np.exp(shifted)
    return exponent / exponent.sum(axis=-1, keepdims=True)


@dataclass(frozen=True)
class WindowScores:
    """Class probabilities for 5-second windows starting at ``starts``."""

    starts: np.ndarray
    probabilities: np.ndarray
    labels: tuple[str, ...]
    duration: float

    def index_of(self, species: str) -> int | None:
        key = species_key(species)
        for index, label in enumerate(self.labels):
            if species_key(label) == key:
                return index
        return None

    def target(self, species: str) -> np.ndarray:
        """Per-window probability of the target species (zeros if unknown)."""
        index = self.index_of(species)
        if index is None:
            return np.zeros(len(self.starts))
        return self.probabilities[:, index]

    def other_birds(self, species: str | None) -> np.ndarray:
        """Per-window highest probability of any other species."""
        mask = np.array([is_species_label(label) for label in self.labels])
        index = self.index_of(species) if species else None
        if index is not None:
            mask[index] = False
        if not mask.any():
            return np.zeros(len(self.starts))
        return self.probabilities[:, mask].max(axis=1)

    def other_species_found(
        self,
        species: str | None,
        threshold: float = OTHER_SPECIES_THRESHOLD,
    ) -> list[tuple[str, float]]:
        """Other species above the threshold in any window, strongest first."""
        index = self.index_of(species) if species else None
        peaks = self.probabilities.max(axis=0)
        found = [
            (label, float(peaks[position]))
            for position, label in enumerate(self.labels)
            if position != index and is_species_label(label) and peaks[position] >= threshold
        ]
        return sorted(found, key=lambda item: item[1], reverse=True)

    def top_species(self, count: int = 3) -> list[tuple[str, float]]:
        peaks = self.probabilities.max(axis=0)
        order = np.argsort(peaks)[::-1]
        return [
            (self.labels[index], float(peaks[index]))
            for index in order
            if is_species_label(self.labels[index])
        ][:count]


class PerchClassifier:
    """Lazy ONNX Runtime session around the Perch v2 regional model."""

    def __init__(self, model_dir: str | Path):
        directory = Path(model_dir)
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        self.session = onnxruntime.InferenceSession(
            str(directory / MODEL_FILENAME),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        self.labels = tuple(
            line.strip()
            for line in (directory / LABELS_FILENAME).read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        self.input_name = self.session.get_inputs()[0].name
        outputs = [output.name for output in self.session.get_outputs()]
        self.output_name = "label" if "label" in outputs else outputs[0]

    def logits(self, window: np.ndarray) -> np.ndarray:
        batch = np.asarray(window, dtype=np.float32)[np.newaxis, :]
        result = self.session.run([self.output_name], {self.input_name: batch})[0]
        return np.asarray(result, dtype=np.float64).reshape(-1)

    def score(
        self,
        audio: np.ndarray,
        sample_rate: int,
        hop: float = DEFAULT_HOP_SECONDS,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> WindowScores:
        samples = to_model_input(audio, sample_rate)
        duration = len(samples) / MODEL_SAMPLE_RATE
        window_length = int(WINDOW_SECONDS * MODEL_SAMPLE_RATE)
        starts = window_starts(duration, hop)
        rows = []
        for position, start in enumerate(starts):
            first = int(round(start * MODEL_SAMPLE_RATE))
            window = samples[first : first + window_length]
            if len(window) < window_length:
                window = np.pad(window, (0, window_length - len(window)))
            logits = self.logits(window)
            if len(logits) != len(self.labels):
                raise ValueError("Modellens etiketter matchar inte dess utdata.")
            rows.append(_softmax(logits))
            if progress_callback is not None:
                progress_callback(position + 1, len(starts))
        return WindowScores(
            starts=starts,
            probabilities=np.vstack(rows),
            labels=self.labels,
            duration=duration,
        )
