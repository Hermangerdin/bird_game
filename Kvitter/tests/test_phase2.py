import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import soundfile as sf
from streamlit.testing.v1 import AppTest

import classifier as perch
from auto_batch import REVIEW_FILENAME, run_folder_automatically
from classifier import WindowScores, is_species_label, species_key, window_starts
from cleanup import high_pass, reduce_noise, suggested_high_pass
from clip_builder import (
    MAX_SECONDS,
    TARGET_SECONDS,
    Segment,
    choose_segments,
    join_segments,
    merge_segments,
    snap_to_quiet,
    total_length,
)
from fake_classifier import OTHER, TARGET, FakeClassifier, song_recording, write_tracks
from folder_status import done_sources, load_status
from pipeline import (
    CleanupSettings,
    analyse_track,
    build_automatic_clip,
    clean_audio,
    clip_from_segments,
    load_tracks,
    rank_tracks,
)

RATE = 22_050


def band_level(audio: np.ndarray, rate: int, low: float, high: float) -> float:
    power = np.abs(np.fft.rfft(audio)) ** 2
    freqs = np.fft.rfftfreq(len(audio), 1 / rate)
    return float(power[(freqs > low) & (freqs < high)].sum())


class ClassifierHelperTests(unittest.TestCase):
    def test_species_labels_and_keys(self):
        self.assertTrue(is_species_label("Garrulus glandarius"))
        self.assertFalse(is_species_label("Aircraft"))
        # Perch writes sound events with underscores.
        self.assertFalse(is_species_label("Car_passing_by"))
        self.assertEqual(species_key("Motacilla alba yarrellii"), "motacilla alba")

    def test_windows_cover_the_whole_recording(self):
        self.assertEqual(list(window_starts(3.0)), [0.0])
        starts = window_starts(12.5)
        self.assertEqual(starts[0], 0.0)
        self.assertAlmostEqual(starts[-1], 7.5)

    def test_window_scores_separate_target_from_other_birds(self):
        scores = WindowScores(
            starts=np.array([0.0, 1.0]),
            probabilities=np.array([[0.7, 0.1, 0.2], [0.1, 0.6, 0.3]]),
            labels=("Garrulus glandarius", "Turdus merula", "Aircraft"),
            duration=6.0,
        )
        np.testing.assert_allclose(scores.target("Garrulus glandarius ssp"), [0.7, 0.1])
        np.testing.assert_allclose(scores.other_birds("Garrulus glandarius"), [0.1, 0.6])
        self.assertEqual(
            scores.other_species_found("Garrulus glandarius"), [("Turdus merula", 0.6)]
        )
        np.testing.assert_allclose(scores.target("Pica pica"), [0.0, 0.0])

    def test_onnx_session_is_wired_to_labels_and_softmax(self):
        try:
            import onnx
            from onnx import TensorProto, helper
        except ImportError:
            self.skipTest("onnx is not installed")
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            # A model that returns [mean, max, 0] of the input as logits.
            graph = helper.make_graph(
                [
                    helper.make_node("ReduceMean", ["inputs"], ["mean"], keepdims=1),
                    helper.make_node("ReduceMax", ["inputs"], ["max"], keepdims=1),
                    helper.make_node("Mul", ["mean", "zero"], ["nothing"]),
                    helper.make_node("Concat", ["mean", "max", "nothing"], ["label"], axis=1),
                ],
                "fake",
                [helper.make_tensor_value_info("inputs", TensorProto.FLOAT, [1, 160000])],
                [helper.make_tensor_value_info("label", TensorProto.FLOAT, [1, 3])],
                [helper.make_tensor("zero", TensorProto.FLOAT, [], [0.0])],
            )
            model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
            model.ir_version = 8
            onnx.save(model, directory / perch.MODEL_FILENAME)
            (directory / perch.LABELS_FILENAME).write_text(
                "Garrulus glandarius\nTurdus merula\nAircraft\n", encoding="utf-8"
            )
            model = perch.PerchClassifier(directory)
            audio = np.full(RATE * 7, 2.0, dtype=np.float32)
            scores = model.score(audio, RATE)
            self.assertEqual(len(scores.starts), 3)
            np.testing.assert_allclose(scores.probabilities.sum(axis=1), 1.0, rtol=1e-6)
            self.assertGreater(scores.target(TARGET)[0], scores.probabilities[0, 2])


class CleanupTests(unittest.TestCase):
    def test_suggested_cutoffs_follow_the_bird(self):
        self.assertEqual(suggested_high_pass("Bubo bubo"), 150.0)
        self.assertEqual(suggested_high_pass("Corvus corax"), 250.0)
        self.assertEqual(suggested_high_pass("Turdus merula"), 400.0)
        self.assertEqual(suggested_high_pass("Erithacus rubecula"), 600.0)
        self.assertEqual(suggested_high_pass(None), 600.0)

    def test_high_pass_removes_rumble_and_keeps_song(self):
        times = np.arange(RATE * 2) / RATE
        song = 0.2 * np.sin(2 * np.pi * 3_000 * times)
        rumble = 0.2 * np.sin(2 * np.pi * 60 * times)
        filtered = high_pass(song + rumble, RATE, 600)
        self.assertLess(band_level(filtered, RATE, 40, 80), 0.001 * band_level(rumble, RATE, 40, 80))
        self.assertGreater(band_level(filtered, RATE, 2_900, 3_100), 0.95 * band_level(song, RATE, 2_900, 3_100))
        self.assertEqual(filtered.shape, song.shape)

    def test_noise_reduction_lowers_hiss_but_keeps_song(self):
        audio = song_recording(other=(), noise=0.02)
        cleaned = reduce_noise(audio, RATE, 0.8)
        gap = slice(int(15 * RATE), int(19 * RATE))
        song = slice(int(2 * RATE), int(14 * RATE))
        self.assertLess(np.sqrt(np.mean(cleaned[gap] ** 2)), 0.5 * np.sqrt(np.mean(audio[gap] ** 2)))
        self.assertGreater(
            band_level(cleaned[song], RATE, 2_900, 3_100),
            0.8 * band_level(audio[song], RATE, 2_900, 3_100),
        )
        self.assertEqual(len(cleaned), len(audio))
        np.testing.assert_array_equal(reduce_noise(audio, RATE, 0.0), audio)
        with self.assertRaises(ValueError):
            reduce_noise(audio, RATE, 1.5)


class ClipBuilderTests(unittest.TestCase):
    def test_segments_merge_and_lengths_count_crossfades(self):
        merged = merge_segments([Segment(5, 8), Segment(0, 5), Segment(10, 12)])
        self.assertEqual(merged, [Segment(0, 8), Segment(10, 12)])
        self.assertAlmostEqual(total_length(merged), 10 - 0.05)

    def test_cut_points_move_to_a_pause(self):
        audio = np.ones(RATE * 2, dtype=np.float32)
        audio[int(1.2 * RATE) : int(1.3 * RATE)] = 0
        self.assertTrue(1.2 <= snap_to_quiet(1.0, audio, RATE) <= 1.3)

    def test_join_keeps_order_and_crossfades_smoothly(self):
        audio = np.concatenate([np.full(RATE, 0.5), np.full(RATE, -0.5)]).astype(np.float32)
        joined = join_segments(audio, RATE, [Segment(1, 2), Segment(0, 1)])
        self.assertAlmostEqual(len(joined) / RATE, 2 - 0.05, places=2)
        self.assertLess(joined[0, 0], 0)
        self.assertGreater(joined[-1, 0], 0)
        self.assertLess(np.max(np.abs(np.diff(joined[:, 0]))), 0.01)

    def test_automatic_choice_reaches_ten_seconds_of_the_bird(self):
        audio = song_recording()
        scores = FakeClassifier().score(audio, RATE)
        segments = choose_segments(scores, TARGET, audio, RATE)
        length = total_length(segments)
        self.assertGreaterEqual(length, TARGET_SECONDS - 1.0)
        self.assertLessEqual(length, MAX_SECONDS)
        # The other bird sings 15-19 s; there are enough clean windows to avoid it.
        for segment in segments:
            self.assertFalse(segment.start < 17.5 < segment.end)

    def test_no_bird_gives_no_segments(self):
        audio = song_recording(song=(), other=())
        scores = FakeClassifier().score(audio, RATE)
        scores = WindowScores(scores.starts, np.zeros_like(scores.probabilities), scores.labels, scores.duration)
        self.assertEqual(choose_segments(scores, TARGET, audio, RATE), [])


class PipelineTests(unittest.TestCase):
    def analyses(self, folder: Path):
        classifier = FakeClassifier()
        tracks = load_tracks(write_tracks(folder))
        return classifier, [
            analyse_track(classifier, name, audio, rate, TARGET) for name, audio, rate in tracks
        ]

    def test_best_track_has_the_bird_and_the_least_else(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _, analyses = self.analyses(Path(temp_dir))
            ranking = rank_tracks(analyses)
            self.assertEqual(ranking[0].name, "source_0")
            self.assertEqual({ranking[-1].name, ranking[-2].name}, {"source_2", "source_3"})
            mixed = next(item for item in analyses if item.name == "source_1")
            self.assertIn(OTHER, [name for name, _ in mixed.other_species])

    def test_automatic_clip_is_cleaned_and_checked(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            classifier, analyses = self.analyses(Path(temp_dir))
            settings = CleanupSettings(high_pass_hz=600, noise_strength=0.5)
            clip = build_automatic_clip(classifier, analyses, TARGET, settings)
            self.assertEqual(clip.track.name, "source_0")
            self.assertGreaterEqual(clip.length, TARGET_SECONDS - 1.0)
            self.assertAlmostEqual(len(clip.audio) / clip.sample_rate, clip.length, places=2)
            self.assertIsNotNone(clip.quality)
            self.assertFalse(clip.quality.damaged)
            self.assertTrue(clip.used_cleanup)

            chosen = build_automatic_clip(classifier, analyses, TARGET, settings, "source_1")
            self.assertEqual(chosen.track.name, "source_1")

    def test_clean_up_that_hurts_the_song_is_dropped(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            classifier, analyses = self.analyses(Path(temp_dir))
            harsh = CleanupSettings(high_pass_hz=8_000, noise_strength=0.0)
            clip = build_automatic_clip(classifier, analyses, TARGET, harsh)
            self.assertTrue(clip.quality.damaged)
            self.assertFalse(clip.used_cleanup)
            raw = join_segments(clip.track.audio, clip.sample_rate, clip.segments)
            np.testing.assert_array_equal(clip.audio, raw)

    def test_own_clip_without_a_model_is_just_cleaned(self):
        audio = song_recording()[:, np.newaxis]
        settings = CleanupSettings(high_pass_hz=600, noise_strength=0.5)
        cleaned = clean_audio(audio, RATE, settings)
        clip, quality, used = clip_from_segments(
            None, audio, cleaned, RATE, [Segment(2, 6), Segment(20, 24)], None, settings
        )
        self.assertIsNone(quality)
        self.assertTrue(used)
        self.assertAlmostEqual(len(clip) / RATE, 8 - 0.05, places=2)


class AutomaticFolderTests(unittest.TestCase):
    def test_folder_run_writes_clips_and_review_but_marks_nothing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir) / "src"
            folder.mkdir()
            good = folder / f"XC1 - nötskrika - {TARGET}.wav"
            unknown = folder / "inspelning utan namn.wav"
            done = folder / f"XC2 - nötskrika - {TARGET}.wav"
            for path in (good, unknown, done):
                sf.write(path, song_recording(), RATE)
            originals = {path.name: path.read_bytes() for path in folder.iterdir()}
            separated = Path(temp_dir) / "separated"
            calls = []

            def fake_separation(name, data, source_id):
                calls.append(name)
                self.assertEqual(source_id, hashlib.sha256(data).hexdigest())
                return write_tracks(separated / source_id[:8])

            results = run_folder_automatically(
                folder, FakeClassifier(), skip={done.name}, separate=fake_separation
            )

            self.assertEqual(calls, [good.name])
            by_name = {result.source.name: result for result in results}
            self.assertEqual(set(by_name), {good.name, unknown.name})
            self.assertEqual(by_name[good.name].track, "source_0")
            self.assertEqual(by_name[unknown.name].status, "Fel")
            saved = folder / "out" / f"{good.stem}_auto.wav"
            audio, rate = sf.read(saved)
            self.assertEqual(rate, RATE)
            self.assertGreaterEqual(len(audio) / rate, TARGET_SECONDS - 1.0)
            with (folder / "out" / REVIEW_FILENAME).open(encoding="utf-8-sig") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), 2)
            self.assertTrue((folder / "out" / "auto_credits.csv").is_file())
            self.assertEqual(load_status(folder), {})
            self.assertEqual(done_sources(folder, list(folder.glob("*.wav"))), set())
            for name, data in originals.items():
                self.assertEqual((folder / name).read_bytes(), data)


class Phase2AppTests(unittest.TestCase):
    def test_tracks_are_ranked_and_both_clips_can_be_saved(self):
        project_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(
            perch, "model_is_ready", return_value=True
        ), mock.patch.object(perch, "PerchClassifier", FakeClassifier):
            folder = Path(temp_dir) / "src"
            folder.mkdir()
            sound = folder / f"XC1 - nötskrika - {TARGET}.wav"
            sf.write(sound, song_recording(), RATE)
            tracks = write_tracks(Path(temp_dir) / "tracks")

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=60)
            app.session_state["separated_source_id"] = hashlib.sha256(
                sound.read_bytes()
            ).hexdigest()
            app.session_state["separated_files"] = [str(path) for path in tracks]
            app.run()
            app.sidebar.radio[0].set_value("Välj från mapp").run()
            app.sidebar.text_input[0].set_value(str(folder)).run()
            self.assertFalse(app.exception)

            self.assertEqual(app.selectbox[0].value, "source_0")
            self.assertEqual(app.dataframe[0].value.iloc[0]["Spår"], "source 0")

            next(b for b in app.button if b.label == "Börja från det automatiska klippet").click().run()
            track_id = f"{app.session_state['separated_source_id']}_source_0"
            own = app.session_state[f"own_segments_{track_id}"]
            self.assertGreaterEqual(len(own), 1)
            next(b for b in app.button if b.label == "✕").click().run()
            self.assertEqual(len(app.session_state[f"own_segments_{track_id}"]), len(own) - 1)

            app.session_state[f"start_input_{track_id}"] = 20.0
            app.session_state[f"end_input_{track_id}"] = 25.0
            app.run()
            next(b for b in app.button if b.label == "Lägg till markerad del").click().run()
            self.assertEqual(
                app.session_state[f"own_segments_{track_id}"][-1], Segment(20.0, 25.0)
            )

            chart = json.loads(app.get("plotly_chart")[0].proto.spec)
            self.assertGreater(len(chart["layout"]["shapes"]), 3)

            next(radio for radio in app.radio if radio.label == "Vilket ljud vill du spara?").set_value("Båda").run()
            next(box for box in app.checkbox if box.label.startswith("Markera")).check()
            next(b for b in app.button if b.label == "Spara ljudet").click().run()
            self.assertFalse(app.exception, app.exception)
            self.assertEqual([e.value for e in app.error], [])

            out = folder / "out"
            auto_file = out / f"{sound.stem}_source_0_auto.wav"
            own_file = out / f"{sound.stem}_source_0_egen.wav"
            self.assertTrue(auto_file.is_file())
            self.assertTrue(own_file.is_file())
            entry = load_status(folder)[sound.name]
            self.assertEqual(entry["track"], "source_0")
            self.assertEqual([item["version"] for item in entry["saved"]], ["auto", "egen"])
            self.assertEqual(done_sources(folder, [sound]), {sound.name})


if __name__ == "__main__":
    unittest.main()
