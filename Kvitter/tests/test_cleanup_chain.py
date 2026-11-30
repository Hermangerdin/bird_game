import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from streamlit.testing.v1 import AppTest

from cleanup import (
    STEP_ORDER,
    ChainSettings,
    blend,
    full_band_rebuild,
    high_pass,
    run_chain,
    spectral_gate,
    suggested_high_pass,
)

TRACK_RATE = 22_050
ORIGINAL_RATE = 44_100


def tone(frequency: float, seconds: float, rate: int, amplitude: float = 0.2) -> np.ndarray:
    times = np.arange(int(seconds * rate)) / rate
    return amplitude * np.sin(2 * np.pi * frequency * times)


def level(audio: np.ndarray, rate: int, low: float, high: float) -> float:
    samples = np.asarray(audio, dtype=np.float64)
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    power = np.abs(np.fft.rfft(samples)) ** 2
    freqs = np.fft.rfftfreq(len(samples), 1 / rate)
    return float(power[(freqs > low) & (freqs < high)].sum())


class StepTests(unittest.TestCase):
    def test_suggested_cutoffs_follow_the_bird(self):
        self.assertEqual(suggested_high_pass("Bubo bubo"), 150.0)
        self.assertEqual(suggested_high_pass("Corvus corax"), 250.0)
        self.assertEqual(suggested_high_pass("Turdus merula"), 400.0)
        self.assertEqual(suggested_high_pass("Erithacus rubecula"), 600.0)
        self.assertEqual(suggested_high_pass(None), 600.0)

    def test_full_band_rebuild_keeps_the_chosen_bird_in_full_quality(self):
        seconds = 3.0
        # The target bird has a harmonic at 13 kHz, above what Bird-MixIT outputs.
        bird = tone(3_000, seconds, ORIGINAL_RATE) + tone(13_000, seconds, ORIGINAL_RATE, 0.05)
        # A quieter second bird: above 11 kHz the chosen bird's share of the
        # moment's energy decides how much passes.
        other = tone(1_500, seconds, ORIGINAL_RATE, 0.07)
        original = np.column_stack([bird + other, bird + other])
        tracks = [tone(3_000, seconds, TRACK_RATE), tone(1_500, seconds, TRACK_RATE, 0.07)]

        rebuilt = full_band_rebuild(tracks, 0, original, ORIGINAL_RATE, TRACK_RATE)

        self.assertEqual(rebuilt.shape, original.shape)
        self.assertGreater(level(rebuilt, ORIGINAL_RATE, 2_900, 3_100), 0.8 * level(original, ORIGINAL_RATE, 2_900, 3_100))
        self.assertGreater(level(rebuilt, ORIGINAL_RATE, 12_900, 13_100), 0.5 * level(original, ORIGINAL_RATE, 12_900, 13_100))
        self.assertLess(level(rebuilt, ORIGINAL_RATE, 1_400, 1_600), 0.01 * level(original, ORIGINAL_RATE, 1_400, 1_600))

    def test_high_pass_removes_rumble_and_keeps_song(self):
        song = tone(3_000, 2.0, TRACK_RATE)
        rumble = tone(60, 2.0, TRACK_RATE)
        filtered = high_pass(song + rumble, TRACK_RATE, 600)
        self.assertLess(level(filtered, TRACK_RATE, 40, 80), 0.001 * level(rumble, TRACK_RATE, 40, 80))
        self.assertGreater(level(filtered, TRACK_RATE, 2_900, 3_100), 0.95 * level(song, TRACK_RATE, 2_900, 3_100))

    def test_spectral_gating_turns_down_hiss_between_phrases(self):
        rng = np.random.default_rng(1)
        hiss = 0.02 * rng.standard_normal(TRACK_RATE * 6)
        song = tone(3_000, 6.0, TRACK_RATE) * (np.arange(TRACK_RATE * 6) // TRACK_RATE % 2 == 0)
        cleaned = spectral_gate(song + hiss, TRACK_RATE, 0.8)
        gap = slice(TRACK_RATE, 2 * TRACK_RATE)
        self.assertLess(np.sqrt(np.mean(cleaned[gap] ** 2)), 0.5 * np.sqrt(np.mean(hiss[gap] ** 2)))
        self.assertEqual(len(cleaned), len(song))
        with self.assertRaises(ValueError):
            spectral_gate(song, TRACK_RATE, 1.5)

    def test_blend_puts_the_original_the_chosen_level_under(self):
        track = tone(3_000, 2.0, TRACK_RATE)
        original = tone(500, 2.0, ORIGINAL_RATE)
        mixed = blend(track, TRACK_RATE, original, ORIGINAL_RATE, -20.0)
        ratio = level(mixed, TRACK_RATE, 450, 550) / level(mixed, TRACK_RATE, 2_900, 3_100)
        self.assertAlmostEqual(10 * np.log10(ratio), -20.0, delta=0.5)


class ChainTests(unittest.TestCase):
    def setUp(self):
        seconds = 3.0
        self.original = np.column_stack(
            [tone(3_000, seconds, ORIGINAL_RATE) + tone(1_500, seconds, ORIGINAL_RATE)] * 2
        )
        self.tracks = [tone(3_000, seconds, TRACK_RATE), tone(1_500, seconds, TRACK_RATE)]

    def test_nothing_is_changed_until_a_step_is_turned_on(self):
        audio, rate, steps = run_chain(
            ChainSettings(), self.tracks[0], TRACK_RATE, self.original, ORIGINAL_RATE,
            self.tracks, 0,
        )
        self.assertEqual(steps, [])
        self.assertEqual(rate, TRACK_RATE)
        np.testing.assert_allclose(audio[:, 0], self.tracks[0], atol=1e-6)

    def test_steps_run_in_order_each_on_the_previous_result(self):
        calls = []

        def fake_denoiser(audio):
            calls.append(len(audio))
            return audio * 0.5

        settings = ChainSettings(
            full_band=True, high_pass=True, biodenoise=True, gating=True, blend=True,
            biodenoise_strength=1.0,
        )
        audio, rate, steps = run_chain(
            settings, self.tracks[0], TRACK_RATE, self.original, ORIGINAL_RATE,
            self.tracks, 0, biodenoiser=fake_denoiser,
        )
        self.assertEqual([step.step for step in steps], list(STEP_ORDER))
        self.assertEqual(rate, ORIGINAL_RATE)
        self.assertEqual(audio.shape, self.original.shape)
        for previous, current in zip(steps, steps[1:]):
            self.assertIs(current.before, previous.after)
        self.assertEqual(calls, [16_000 * 3])
        # The fake denoiser halves everything, so the mask is about 0.5.
        denoised = steps[2]
        self.assertAlmostEqual(
            np.sqrt(np.mean(denoised.after**2)) / np.sqrt(np.mean(denoised.before**2)),
            0.5,
            delta=0.05,
        )

    def test_original_as_track_skips_rebuild_and_blend(self):
        settings = ChainSettings(full_band=True, high_pass=True, blend=True)
        _, rate, steps = run_chain(
            settings, self.original, ORIGINAL_RATE, self.original, ORIGINAL_RATE, None, None
        )
        self.assertEqual([step.step for step in steps], ["high_pass"])
        self.assertEqual(rate, ORIGINAL_RATE)

    def test_cache_reuses_the_slow_neural_step_when_only_strength_changes(self):
        store = {}
        calls = []

        def cache(key, compute):
            if key not in store:
                store[key] = compute()
            return store[key]

        def fake_denoiser(audio):
            calls.append(1)
            return audio * 0.5

        for strength in (1.0, 0.5, 1.0):
            run_chain(
                ChainSettings(biodenoise=True, biodenoise_strength=strength),
                self.tracks[0], TRACK_RATE, self.original, ORIGINAL_RATE, self.tracks, 0,
                biodenoiser=fake_denoiser, cache=cache,
            )
        self.assertEqual(len(calls), 1)


class ChainAppTests(unittest.TestCase):
    def test_turning_on_a_step_shows_before_and_after_and_applies_to_all_tracks(self):
        project_dir = Path(__file__).resolve().parents[1]
        source = next(project_dir.glob("XC1047941*.wav"))
        source_id = hashlib.sha256(source.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as temp_dir:
            tracks = []
            for index in range(2):
                path = Path(temp_dir) / f"source_{index}.wav"
                sf.write(path, tone(3_000 + 500 * index, 3.0, TRACK_RATE), TRACK_RATE)
                tracks.append(str(path))
            export_dir = Path(temp_dir) / "exports"
            export_dir.mkdir()

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=60)
            app.session_state["separated_source_id"] = source_id
            app.session_state["separated_files"] = tracks
            app.run()
            audio_before = len(app.get("audio"))
            headings = "".join(element.value for element in app.markdown)
            self.assertIn("Före separering (original)", headings)
            self.assertIn("Efter separering (source 0)", headings)
            # Loudness is only set once, when the cut is saved.
            self.assertNotIn("Normalisera", [button.label for button in app.button])

            step_box = next(box for box in app.checkbox if box.label == "2. Högpassfilter")
            self.assertFalse(step_box.value)
            step_box.check().run()
            self.assertEqual(len(app.get("audio")), audio_before + 2)
            self.assertTrue(any(caption.value == "Efter" for caption in app.caption))

            next(box for box in app.checkbox if box.label == "1. Fullbandsåteruppbyggnad").check().run()
            self.assertFalse(app.exception)
            # The bundled recording is 48 kHz stereo; the rebuild keeps that.
            self.assertIn("48 000 Hz, 2 kanal(er)", "".join(caption.value for caption in app.caption))

            app.selectbox[0].select("source 1").run()
            self.assertTrue(next(box for box in app.checkbox if box.label == "2. Högpassfilter").value)

            app.selectbox[0].select("Originalinspelning (före separering)").run()
            rebuild = next(box for box in app.checkbox if box.label == "1. Fullbandsåteruppbyggnad")
            self.assertTrue(rebuild.disabled)

            app.text_input[0].set_value(str(export_dir))
            app.text_input[1].set_value("rensad")
            next(b for b in app.button if b.label == "Spara markerat ljud").click().run()
            self.assertTrue((export_dir / "rensad.wav").is_file())
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
