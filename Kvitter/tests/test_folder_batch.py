import csv
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from streamlit.testing.v1 import AppTest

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

            self.assertEqual(output, Path(temp_dir).resolve() / "out")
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
    def test_folder_mode_lists_files_and_levels_the_folder(self):
        project_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "src"
            source.mkdir()
            write_tone(source / "XC707698 - kornsparv - Emberiza calandra.wav", 2.0, 0.05)

            app = AppTest.from_file(str(project_dir / "app.py"), default_timeout=30)
            app.run()
            app.sidebar.radio[0].set_value("Välj från mapp").run()
            app.sidebar.text_input[0].set_value(str(source)).run()

            self.assertEqual(
                app.sidebar.selectbox[0].value.name,
                "XC707698 - kornsparv - Emberiza calandra.wav",
            )
            self.assertIn("Emberiza calandra", app.markdown[0].value)
            next(
                button for button in app.sidebar.button if button.label == "Normalisera alla filer"
            ).click().run()

            output = Path(temp_dir).resolve() / "out"
            self.assertTrue((output / "XC707698 - kornsparv - Emberiza calandra.wav").is_file())
            self.assertTrue((output / "credits.csv").is_file())
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
