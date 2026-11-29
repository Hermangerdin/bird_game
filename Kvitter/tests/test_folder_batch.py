import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from streamlit.testing.v1 import AppTest

from folder_status import (
    done_sources,
    mark_done,
    output_folder_for,
    unmark_done,
    write_allowed,
)
from folder_batch import (
    default_output_folder,
    list_audio_files,
    parse_recording_name,
    process_folder,
    read_licences,
)


def write_tone(path: Path, seconds: float, amplitude: float, rate: int = 44_100) -> None:
    times = np.arange(int(seconds * rate)) / rate
    audio = amplitude * np.sin(2 * np.pi * 3_000 * times)
    sf.write(path, np.column_stack([audio, audio]), rate)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


class RecordingNameTests(unittest.TestCase):
    def test_reads_xc_number_and_names(self):
        name = parse_recording_name("XC705883 - knölsvan - Cygnus olor.mp3")

        self.assertEqual(name.xc_number, "705883")
        self.assertEqual(name.name, "knölsvan")
        self.assertEqual(name.latin_name, "Cygnus olor")
        self.assertEqual(name.xeno_canto_url, "https://xeno-canto.org/705883")

    def test_ignores_copy_suffix_and_keeps_subspecies_apart(self):
        name = parse_recording_name(
            "XC436939 - kaja - Coloeus monedula spermologus (1).mp3"
        )

        self.assertEqual(name.latin_name, "Coloeus monedula spermologus")
        self.assertEqual(name.species, "Coloeus monedula")

    def test_other_names_still_work(self):
        name = parse_recording_name("min inspelning.wav")

        self.assertIsNone(name.xc_number)
        self.assertEqual(name.name, "min inspelning")
        self.assertIsNone(name.species)


class FolderBatchTests(unittest.TestCase):
    def test_folder_is_leveled_with_report_and_credits(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "src"
            source.mkdir()
            write_tone(source / "XC705883 - knölsvan - Cygnus olor.wav", 4.0, 0.01)
            write_tone(source / "XC249309 - mindre flugsnappare - Ficedula parva.flac", 12.0, 0.6)
            (source / "anteckningar.txt").write_text("inte ljud")
            (source / "licences.csv").write_text(
                "xc;recordist;licence\n"
                "XC249309;Zdeněk Vermouzek;CC BY-SA 4.0\n",
                encoding="utf-8",
            )
            output = default_output_folder(source)

            results = process_folder(source, output, target_lufs=-20)

            self.assertEqual(output, source / "out")
            self.assertEqual(len(results), 2)
            for result in results:
                self.assertAlmostEqual(result.output_lufs, -20, delta=0.3)
                leveled, rate = sf.read(result.output)
                self.assertEqual(rate, 44_100)
                self.assertEqual(leveled.shape[1], 2)

            report = {row["fil"]: row for row in read_csv(output / "loudness_report.csv")}
            short = report["XC705883 - knölsvan - Cygnus olor.wav"]
            self.assertEqual(short["status"], "Kontrollera")
            self.assertIn("Kortare än 10 s", short["noteringar"])
            self.assertEqual(
                report["XC249309 - mindre flugsnappare - Ficedula parva.flac"]["status"],
                "OK",
            )

            credits = {row["xc"]: row for row in read_csv(output / "credits.csv")}
            self.assertEqual(credits["XC249309"]["inspelare"], "Zdeněk Vermouzek")
            self.assertEqual(credits["XC249309"]["licens"], "CC BY-SA 4.0")
            self.assertEqual(credits["XC705883"]["licens"], "OKÄND, kontrollera")
            self.assertEqual(credits["XC705883"]["länk"], "https://xeno-canto.org/705883")

    def test_output_folder_must_differ_from_source(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with self.assertRaises(ValueError):
                process_folder(temp_dir, temp_dir)

    def test_missing_folder_and_licences_are_handled(self):
        with self.assertRaises(ValueError):
            list_audio_files("/finns/inte")
        self.assertEqual(read_licences("/finns/inte/licences.csv"), {})


class FolderModeAppTests(unittest.TestCase):
    def open_folder(self, folder: Path) -> AppTest:
        project_dir = Path(__file__).resolve().parents[1]
        app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
        app.run()
        app.sidebar.radio[0].set_value("Välj från mapp").run()
        app.sidebar.text_input[0].set_value(str(folder)).run()
        return app

    def test_folder_tree_lists_sounds_and_batch_writes_only_to_out(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "src"
            source.mkdir()
            sound = source / "XC707698 - kornsparv - Emberiza calandra.wav"
            write_tone(sound, 2.0, 0.05)
            original_bytes = sound.read_bytes()

            app = self.open_folder(source)

            tree = app.sidebar.radio[1]
            self.assertEqual(tree.value.name, sound.name)
            self.assertEqual(tree.options[0], f"◻️ {sound.name}")
            self.assertIn("Emberiza calandra", app.markdown[-1].value + "".join(
                element.value for element in app.markdown
            ))
            next(
                button for button in app.sidebar.button if button.label == "Normalisera alla filer"
            ).click().run()

            self.assertTrue((source / "out" / sound.name).is_file())
            self.assertTrue((source / "out" / "credits.csv").is_file())
            self.assertEqual(sound.read_bytes(), original_bytes)
            self.assertEqual(sorted(path.name for path in source.iterdir()), [sound.name, "out"])
            self.assertEqual(app.sidebar.radio[1].options[0], f"◻️ {sound.name}")
            self.assertFalse(app.exception)

    def test_saving_with_permission_marks_the_sound_as_done(self):
        project_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "src"
            source.mkdir()
            sound = source / "XC707698 - kornsparv - Emberiza calandra.wav"
            write_tone(sound, 2.0, 0.05)
            track_path = Path(temp_dir) / "source_0.wav"
            sf.write(track_path, 0.1 * np.sin(np.linspace(0, 2000, 22050)), 22050)

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
            app.session_state["separated_source_id"] = hashlib.sha256(
                sound.read_bytes()
            ).hexdigest()
            app.session_state["separated_files"] = [str(track_path)]
            app.run()
            app.sidebar.radio[0].set_value("Välj från mapp").run()
            app.sidebar.text_input[0].set_value(str(source)).run()

            next(box for box in app.text_input if box.label == "Filnamn").set_value(
                "kornsparv_klar"
            )
            mark = next(box for box in app.checkbox if box.label.startswith("Markera"))
            self.assertFalse(mark.value)
            mark.check()
            next(
                button for button in app.button if button.label == "Spara markerat ljud"
            ).click().run()

            self.assertTrue((source / "out" / "kornsparv_klar.wav").is_file())
            self.assertEqual(
                done_sources(source, [sound]),
                {sound.name},
            )
            self.assertEqual(app.sidebar.radio[1].options[0], f"✅ {sound.name}")
            self.assertFalse(app.exception)


class FolderStatusTests(unittest.TestCase):
    def test_done_needs_unchanged_source_and_existing_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = Path(temp_dir)
            sound = folder / "XC1 - fågel - Avis avis.wav"
            write_tone(sound, 1.0, 0.1)
            out = output_folder_for(folder)
            out.mkdir()
            saved = out / "fågel.wav"
            write_tone(saved, 1.0, 0.1)

            self.assertEqual(done_sources(folder, [sound]), set())
            mark_done(folder, sound, saved)
            self.assertEqual(done_sources(folder, [sound]), {sound.name})

            write_tone(sound, 1.0, 0.2)
            self.assertEqual(done_sources(folder, [sound]), set())

            mark_done(folder, sound, saved)
            saved.unlink()
            self.assertEqual(done_sources(folder, [sound]), set())

            write_tone(saved, 1.0, 0.1)
            unmark_done(folder, sound)
            self.assertEqual(done_sources(folder, [sound]), set())

    def test_only_the_out_folder_may_be_written(self):
        folder = Path("/data/fåglar/src")

        self.assertTrue(write_allowed(folder / "out" / "a.wav", folder))
        self.assertFalse(write_allowed(folder / "a.wav", folder))
        self.assertFalse(write_allowed(folder.parent / "a.wav", folder))


if __name__ == "__main__":
    unittest.main()
