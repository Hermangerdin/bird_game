"""Biodenoising inference in its own PyTorch environment (.venv-denoise).

Reads 16 kHz mono audio, writes the denoised 16 kHz mono audio. The model
weights (about 72 MB) are downloaded by PyTorch the first time and cached.
"""

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf


MODEL_RATE = 16_000
CHUNK_SECONDS = 60
OVERLAP_SECONDS = 1


def denoise(samples: np.ndarray) -> np.ndarray:
    import torch
    from biodenoising.denoiser import pretrained

    torch.set_num_threads(max(1, (torch.get_num_threads() or 2)))
    model = pretrained.biodenoising16k_dns48().eval()
    chunk = CHUNK_SECONDS * MODEL_RATE
    overlap = OVERLAP_SECONDS * MODEL_RATE
    output = np.zeros_like(samples)
    weight = np.zeros_like(samples)
    start = 0
    with torch.no_grad():
        while start < len(samples):
            end = min(len(samples), start + chunk)
            piece = torch.from_numpy(samples[start:end].copy())[None, None]
            cleaned = model(piece)[0, 0].numpy()[: end - start]
            # Fade chunk edges so overlapping chunks join without clicks.
            fade = np.ones(end - start, dtype=np.float32)
            edge = min(overlap, (end - start) // 2)
            if edge > 0:
                ramp = np.linspace(0.0, 1.0, edge, dtype=np.float32)
                if start > 0:
                    fade[:edge] = ramp
                if end < len(samples):
                    fade[-edge:] = ramp[::-1]
            output[start:end] += cleaned * fade
            weight[start:end] += fade
            if end == len(samples):
                break
            start = end - overlap
    return output / np.maximum(weight, 1e-6)


def main() -> None:
    parser = argparse.ArgumentParser(description="Dämpa brus med Biodenoising.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    samples, rate = sf.read(arguments.input, dtype="float32", always_2d=True)
    if rate != MODEL_RATE:
        raise SystemExit(f"Indata måste vara {MODEL_RATE} Hz, inte {rate} Hz.")
    cleaned = denoise(samples.mean(axis=1).astype(np.float32))
    sf.write(arguments.output, cleaned, MODEL_RATE, subtype="FLOAT")


if __name__ == "__main__":
    main()
