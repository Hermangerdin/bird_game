# Repo inventory

A snapshot of what is in this repository (master as of 2026-12-07) and a guess
at what is still in use. **Nothing has been moved, changed or deleted.** The
"Guess" column is a suggestion for you to confirm.

Background: the new Kvitter app (`kvitter-app/`) uses a new bird list and new
cards made from scratch. The GitHub-hosted sounds don't have the right licence,
and the old card generator was a proof of concept. Anything that only served
those is marked as deprecated.

## Folders

| Folder | What it is | Last changed | Size | Used now? | Guess |
| --- | --- | --- | --- | --- | --- |
| `Kvitter/` | Streamlit tool for cleaning up bird recordings: separation (Bird-MixIT), denoise, loudness, folder batches. Started by `start.bat` in the repo root. Has its own tests in `Kvitter/tests/`. | 2026-11-30 | 13 MB | Yes | **Keep.** Most recent work in the repo, and likely the tool for preparing the new sounds. Its sample recording `XC1047941 - nötskrika - Garrulus glandarius.wav` is a test file. |
| `kvitter-app/` | The new Expo app for Android and iOS (pull request 3). | 2026-12-06 | small (without `node_modules`) | Yes | **Keep.** |
| `sounds/` | 93 MP3 files `bird1.mp3` … `bird94.mp3` played by the old web player, plus an empty `New Text Document.txt`. | 2026-04-03 | 51 MB | Only by the old web player | **Deprecate.** Not under the right licence; the app won't use them. |
| `python_scripts/` | The old card generator: `main.py`, `Card.py`, `cardGenerator.py` and `qr.py` read `Fågelinfo.xlsx` and print a PDF of cards whose QR codes point at the old web player. `generate_source_mapping` (a script without a file ending) writes `soundMap.js`. Also holds a copy of `Fågelinfo.xlsx` and `qrcode.png`. | 2025-06-18 | 28 MB | No | **Deprecate.** Proof of concept; new cards start from scratch. |
| `python_scripts/fonts/` | Montserrat font files and their licence (OFL). | 2025-06-16 | 7.2 MB | Only by the old generator | **Deprecate** with the generator. Montserrat is free to reuse if you want it later. |
| `python_scripts/images/` | `bird.png`, `bird2.png`, `wingspan.png`, `wingspan2.png` used on the old cards. | 2025-06-16 | 2.9 MB | Only by the old generator | **Deprecate.** |
| `python_scripts/output_cards/` | 1,368 generated card images (many timestamped test runs). | 2025-06-16 | 18 MB | No | **Deprecate.** Generated output. |
| `python_scripts/__pycache__/` | Python's compiled cache files, committed by accident. | 2025-06-18 | 28 KB | No | **Deprecate.** Never needs to be in git. |
| `output_cards/` | 467 generated card images (`card_0_f.jpg`, `card_0_b.jpg` and timestamped copies). | 2025-06-16 | 4.6 MB | No | **Deprecate.** Generated output of the old generator. |
| `output/` | `playing_cards.pdf` and `playing_cards.zip` from the old generator. | 2025-06-18 | 42 MB | No | **Deprecate.** |
| `data/` | `sounds.json` with three placeholder entries ("Sound 1" … "Sound 3"). Nothing reads it. | 2025-05-29 | 8 KB | No | **Deprecate.** Leftover from the first commit. |
| `herman_testing/` | `bird_selection.py`, a list of ~150 common Swedish birds and a check against `Fågelinfo.xlsx` (sheet "Nya fåglar"), plus a copy of `Fågelinfo.xlsx`. | 2026-11-29 | 52 KB | No code depends on it | **Unsure.** Probably an early version of the bird selection. Keep only if the 150-bird list helps with the new list. |
| `.vscode/` | Editor setting (`python.REPL.enableREPLSmartSend`). | 2025-06-16 | 8 KB | Editor only | **Keep.** Harmless. |

## Files in the repo root

| File | What it is | Used now? | Guess |
| --- | --- | --- | --- |
| `start.bat` | Starts the `Kvitter/` clean-up tool. | Yes | **Keep.** |
| `.gitignore` | Ignores `*.png`, `*.jpg`, `*.pdf`. Note: many images and PDFs were committed before this rule. | Yes | **Keep.** |
| `index.html`, `script.js`, `style.css` | The old web player on GitHub Pages: reads `?token=…&sound=birdN` and plays `sounds/birdN.mp3`. | Only by old printed cards | **Deprecate.** The app replaces it. The token in `script.js` is visible to anyone. |
| `soundMap.js` | Links `bird1` … `bird94` to xeno-canto recordings for the old player's "Visa källa" button. | Only by the old web player | **Deprecate.** |
| `Fågelinfo.xlsx` | The old bird list (127 birds: name, Latin, wingspan, XC number, `birdN` mapping, "non commercial" notes). | Only by the old generator | **Deprecate.** Replaced by your new bird list. |
| `Fågelinfo_.xlsx` | An older copy of the same list, with recording links. | No | **Deprecate.** |
| `example_qr.png` | A sample QR code made by `qr.py`. | No | **Deprecate.** |
| `Untitled 1.odt` | Early card text mock-up ("Birdster 1–6", tjäder placeholders). | No | **Deprecate.** |

## In numbers

About 150 MB of the repo is deprecated material, mostly `sounds/` (51 MB),
`output/` (42 MB), `python_scripts/` (28 MB) and the two card output folders
(23 MB). If you later want a tidier repo, these could move into one
`deprecated/` folder or be removed. Removing them from the current files does
not shrink git's history.

If the old web player is switched off, cards already printed will stop playing
sounds. That only matters if those cards are still in use.
