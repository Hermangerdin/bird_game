"""Run Earth Species Project's Biodenoising model in its own environment.

The model (MIT licence) is a neural denoiser trained on animal sounds. It
needs PyTorch, so it lives in ``.venv-denoise`` (made by setup_denoise.bat)
and runs as a separate process, like Bird-MixIT.
"""

import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf


APP_DIR = Path(__file__).resolve().parent
DENOISE_PYTHON = APP_DIR / ".venv-denoise" / "Scripts" / "python.exe"
MODEL_RATE = 16_000


def is_installed(python: Path = DENOISE_PYTHON) -> bool:
    return python.is_file()


def denoise(audio_16k: np.ndarray, python: Path = DENOISE_PYTHON) -> np.ndarray:
    """Denoise 16 kHz mono audio and return 16 kHz mono audio of the same length."""
    samples = np.asarray(audio_16k, dtype=np.float32).reshape(-1)
    with tempfile.TemporaryDirectory(prefix="kvitter-denoise-") as temp_dir:
        input_path = Path(temp_dir) / "input.wav"
        output_path = Path(temp_dir) / "output.wav"
        sf.write(input_path, samples, MODEL_RATE, subtype="FLOAT")
        environment = os.environ.copy()
        environment["PYTHONWARNINGS"] = "ignore"
        result = subprocess.run(
            [
                str(python),
                str(APP_DIR / "denoise_worker.py"),
                "--input",
                str(input_path),
                "--output",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
            env=environment,
        )
        if result.returncode != 0 or not output_path.is_file():
            raise RuntimeError((result.stderr or result.stdout)[-4000:])
        cleaned, rate = sf.read(output_path, dtype="float32")
    if rate != MODEL_RATE:
        raise RuntimeError(f"Brusmodellen gav {rate} Hz i stället för {MODEL_RATE} Hz.")
    cleaned = np.asarray(cleaned, dtype=np.float32).reshape(-1)[: len(samples)]
    return np.pad(cleaned, (0, len(samples) - len(cleaned)))
