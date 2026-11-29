import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from streamlit.testing.v1 import AppTest


class WaveformChartTests(unittest.TestCase):
    def test_original_recording_is_available_as_a_track(self):
        project_dir = Path(__file__).resolve().parents[1]
        source = next(project_dir.glob("XC1047941*.wav"))
        source_id = hashlib.sha256(source.read_bytes()).hexdigest()

        with tempfile.TemporaryDirectory() as temp_dir:
            tracks = []
            for index in range(4):
                track_path = Path(temp_dir) / f"source_{index}.wav"
                sf.write(track_path, np.linspace(-0.2, 0.2, 22050), 22050)
                tracks.append(str(track_path))

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
            app.session_state["separated_source_id"] = source_id
            app.session_state["separated_files"] = tracks
            app.run()

            original_option = "Originalinspelning (före separering)"
            self.assertEqual(len(app.selectbox[0].options), 5)
            self.assertEqual(app.selectbox[0].options[-1], original_option)

            app.selectbox[0].select(original_option).run()

            self.assertEqual(
                app.session_state["active_track_id"],
                f"{source_id}_original",
            )
            self.assertTrue(
                app.session_state[
                    f"waveform_x_axis_initialized_{source_id}_original"
                ]
            )
            chart = json.loads(app.get("plotly_chart")[0].proto.spec)
            self.assertGreater(chart["layout"]["xaxis"]["range"][1], 40)
            self.assertFalse(app.exception)

    def test_selection_rerun_keeps_zoom_state_and_updates_mode_indicator(self):
        project_dir = Path(__file__).resolve().parents[1]
        source = next(project_dir.glob("XC1047941*.wav"))
        source_id = hashlib.sha256(source.read_bytes()).hexdigest()
        track_id = f"{source_id}_source_test"

        with tempfile.TemporaryDirectory() as temp_dir:
            track_path = Path(temp_dir) / "source_test.wav"
            sf.write(track_path, np.linspace(-0.2, 0.2, 22050), 22050)

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
            app.session_state["separated_source_id"] = source_id
            app.session_state["separated_files"] = [str(track_path)]
            app.run()

            initial_figure = json.loads(app.get("plotly_chart")[0].proto.spec)
            self.assertEqual(initial_figure["layout"]["xaxis"]["range"], [0, 1.0])

            app.session_state["selection_start"] = 0.2
            app.session_state["selection_end"] = 0.8
            app.session_state[f"start_input_{track_id}"] = 0.2
            app.session_state[f"end_input_{track_id}"] = 0.8
            app.run()

            updated_figure = json.loads(app.get("plotly_chart")[0].proto.spec)
            layout = updated_figure["layout"]
            self.assertNotIn("range", layout["xaxis"])
            self.assertEqual(layout["xaxis"]["uirevision"], track_id)
            self.assertEqual(layout["shapes"][0]["x0"], 0.2)
            self.assertEqual(layout["shapes"][0]["x1"], 0.8)
            self.assertTrue(layout["yaxis"]["fixedrange"])
            self.assertEqual(
                layout["annotations"][2]["text"],
                "L\u00e4ge: Markera",
            )
            zoom_action = layout["updatemenus"][0]["buttons"][1]["args"][0]
            self.assertEqual(
                zoom_action["annotations[2].text"],
                "L\u00e4ge: Zooma",
            )

            self.assertFalse(app.exception)

    def test_selected_clip_saves_with_custom_folder_and_filename(self):
        project_dir = Path(__file__).resolve().parents[1]
        source = next(project_dir.glob("XC1047941*.wav"))
        source_id = hashlib.sha256(source.read_bytes()).hexdigest()

        with tempfile.TemporaryDirectory() as temp_dir:
            track_path = Path(temp_dir) / "source_0.wav"
            export_dir = Path(temp_dir) / "exports"
            export_dir.mkdir()
            sf.write(track_path, np.linspace(-0.2, 0.2, 22050), 22050)

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
            app.session_state["separated_source_id"] = source_id
            app.session_state["separated_files"] = [str(track_path)]
            app.run()

            self.assertEqual(app.text_input[0].value, str(Path.home() / "Downloads"))
            self.assertEqual(
                app.text_input[1].value,
                f"{source.stem}_source_0_0-1000ms.wav",
            )
            app.text_input[0].set_value(str(export_dir))
            app.text_input[1].set_value("my_cut")
            next(
                button
                for button in app.button
                if button.label == "Spara markerat ljud"
            ).click().run()

            saved_audio, saved_rate = sf.read(export_dir / "my_cut.wav")
            self.assertEqual(saved_rate, 22050)
            self.assertEqual(len(saved_audio), 22050)
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
