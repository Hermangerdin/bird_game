"""A tiny stand-in for Perch: 'hears' the target bird as a 3 kHz tone and
another bird as a 1.5 kHz tone, so tests run without the real model."""

from pathlib import Path

import numpy as np
import soundfile as sf

from classifier import (
    MODEL_SAMPLE_RATE,
    WINDOW_SECONDS,
    WindowScores,
    to_model_input,
    window_starts,
)

TARGET = "Garrulus glandarius"
OTHER = "Turdus merula"
LABELS = (TARGET, OTHER, "Aircraft")


class FakeClassifier:
    labels = LABELS

    def __init__(self, *args, **kwargs):
        self.calls = 0

    def score(self, audio, sample_rate, hop=1.0, progress_callback=None):
        samples = to_model_input(audio, sample_rate)
        duration = len(samples) / MODEL_SAMPLE_RATE
        starts = window_starts(duration, hop)
        length = int(WINDOW_SECONDS * MODEL_SAMPLE_RATE)
        rows = []
        for position, start in enumerate(starts):
            first = int(round(start * MODEL_SAMPLE_RATE))
            window = samples[first : first + length]
            window = np.pad(window, (0, length - len(window)))
            power = np.abs(np.fft.rfft(window)) ** 2
            freqs = np.fft.rfftfreq(length, 1 / MODEL_SAMPLE_RATE)
            target = power[(freqs > 2_800) & (freqs < 3_200)].sum()
            other = power[(freqs > 1_300) & (freqs < 1_700)].sum()
            rest = power.sum() - target - other + 1e-9
            total = target + other + rest
            rows.append([target / total, other / total, rest / total])
            self.calls += 1
            if progress_callback is not None:
                progress_callback(position + 1, len(starts))
        return WindowScores(
            starts=starts,
            probabilities=np.array(rows),
            labels=self.labels,
            duration=duration,
        )


def song_recording(
    seconds: float = 30.0,
    rate: int = 22_050,
    song: tuple[tuple[float, float], ...] = ((2.0, 14.0), (20.0, 26.0)),
    other: tuple[tuple[float, float], ...] = ((15.0, 19.0),),
    noise: float = 0.01,
    seed: int = 1,
) -> np.ndarray:
    """Mono test recording: target 'song', another 'bird' and some hiss."""
    times = np.arange(int(seconds * rate)) / rate
    audio = noise * np.random.default_rng(seed).standard_normal(len(times))
    for start, end in song:
        inside = (times >= start) & (times < end)
        # Phrases of 0.4 s with 0.2 s pauses, like a real song.
        phrase = ((times - start) % 0.6) < 0.4
        audio += 0.2 * np.sin(2 * np.pi * 3_000 * times) * (inside & phrase)
    for start, end in other:
        inside = (times >= start) & (times < end)
        audio += 0.2 * np.sin(2 * np.pi * 1_500 * times) * inside
    return audio.astype(np.float32)


def write_tracks(folder: Path, rate: int = 22_050) -> list[Path]:
    """Four 'separated' tracks: one good, one mixed, one with the other bird, one hiss."""
    folder.mkdir(parents=True, exist_ok=True)
    tracks = [
        song_recording(other=(), seed=2),
        song_recording(seed=3, noise=0.05),
        song_recording(song=(), other=((5.0, 25.0),), seed=4),
        song_recording(song=(), other=(), seed=5),
    ]
    paths = []
    for index, audio in enumerate(tracks):
        path = folder / f"source_{index}.wav"
        sf.write(path, audio, rate)
        paths.append(path)
    return paths
