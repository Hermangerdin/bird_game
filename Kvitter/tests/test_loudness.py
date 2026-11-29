import unittest

import numpy as np

from loudness import (
    MAX_LIMITING_DB,
    has_clipping,
    integrated_loudness,
    normalize_loudness,
    true_peak,
)


SAMPLE_RATE = 48_000


def tone(seconds: float, frequency: float, amplitude: float) -> np.ndarray:
    times = np.arange(int(seconds * SAMPLE_RATE)) / SAMPLE_RATE
    return (amplitude * np.sin(2 * np.pi * frequency * times))[:, np.newaxis]


def chirps(amplitude: float, quiet_amplitude: float = 0.0) -> np.ndarray:
    """Short loud bird-like chirps separated by quiet gaps."""
    audio = tone(6.0, 4_000, quiet_amplitude)
    chirp = tone(0.08, 4_000, amplitude)[:, 0] * np.hanning(int(0.08 * SAMPLE_RATE))
    for start in np.arange(0.5, 5.5, 0.5):
        index = int(start * SAMPLE_RATE)
        audio[index : index + len(chirp), 0] += chirp
    return audio


class LoudnessTests(unittest.TestCase):
    def test_quiet_and_loud_recordings_end_at_the_same_loudness(self):
        quiet = tone(3.0, 3_000, 0.01)
        loud = tone(3.0, 3_000, 0.5)

        quiet_result = normalize_loudness(quiet, SAMPLE_RATE, target_lufs=-20)
        loud_result = normalize_loudness(loud, SAMPLE_RATE, target_lufs=-20)

        self.assertAlmostEqual(quiet_result.output_lufs, -20, delta=0.3)
        self.assertAlmostEqual(loud_result.output_lufs, -20, delta=0.3)
        self.assertLess(quiet_result.input_lufs, loud_result.input_lufs - 30)

    def test_true_peak_never_exceeds_the_ceiling(self):
        audio = chirps(amplitude=0.9, quiet_amplitude=0.02)

        result = normalize_loudness(audio, SAMPLE_RATE, target_lufs=-11.5)

        self.assertLessEqual(result.output_true_peak_dbtp, -1.0 + 0.05)
        self.assertLessEqual(true_peak(result.audio), -1.0 + 0.05)
        self.assertGreater(result.limited_db, 0)
        self.assertAlmostEqual(result.output_lufs, -11.5, delta=0.5)

    def test_limiting_is_capped_and_reported_instead_of_squashing(self):
        audio = chirps(amplitude=0.9, quiet_amplitude=0.0005)

        result = normalize_loudness(audio, SAMPLE_RATE, target_lufs=-10)

        self.assertLessEqual(result.limited_db, MAX_LIMITING_DB + 0.01)
        self.assertLess(result.output_lufs, -11)
        self.assertTrue(result.heavily_limited)

    def test_stereo_balance_and_length_are_kept(self):
        left = tone(2.0, 2_000, 0.2)[:, 0]
        audio = np.column_stack([left, left * 0.5])

        result = normalize_loudness(audio, SAMPLE_RATE)

        self.assertEqual(result.audio.shape, audio.shape)
        ratio = np.max(np.abs(result.audio[:, 1])) / np.max(np.abs(result.audio[:, 0]))
        self.assertAlmostEqual(float(ratio), 0.5, places=3)

    def test_clipping_is_detected(self):
        clean = tone(1.0, 1_000, 0.5)
        clipped = np.clip(tone(1.0, 1_000, 2.0), -1.0, 1.0)

        self.assertFalse(has_clipping(clean))
        self.assertTrue(has_clipping(clipped))
        self.assertTrue(has_clipping(clean * 3))

    def test_silence_and_too_short_audio_are_rejected(self):
        with self.assertRaises(ValueError):
            normalize_loudness(np.zeros((SAMPLE_RATE, 1)), SAMPLE_RATE)
        with self.assertRaises(ValueError):
            integrated_loudness(tone(0.1, 1_000, 0.5), SAMPLE_RATE)
        with self.assertRaises(ValueError):
            normalize_loudness(tone(1.0, 1_000, 0.5), SAMPLE_RATE, target_lufs=3)


if __name__ == "__main__":
    unittest.main()
