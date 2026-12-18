# Kvitter cards

This folder makes the printable Kvitter bird cards. It produces A4 sheets with 9 cards each: fronts on one page, backs on the next, for double-sided printing and cutting by hand.

The chosen style is **Fältdagbok**. The front has the painting on top, the Swedish name, the Latin name, and the wingspan as a big number with the range below it. The back is the same on every card: "Kvitter" and a QR code.

## Quick start

```powershell
cd birdster_cards
pip install -r requirements.txt
python make_faltdagbok.py poker          # 9 test birds, poker size 63 x 88 mm
python make_faltdagbok.py bridge         # 9 test birds, bridge size 58 x 88 mm
python make_faltdagbok.py poker --all    # all 154 birds (18 sheets)
python make_duplex_test.py               # printer alignment test sheet
```

The output goes into this folder as `kvitter_faltdagbok_<size>_A4.pdf` and `kvitter_duplex_test_A4.pdf`. PDFs and PNGs are git-ignored, so build them yourself.

## What you need besides this repo

| What | Where |
|---|---|
| Bird list | `bird_src/Vanliga fåglar.xlsx` (in the repo), sheet **"Fåglar endast xeno"** |
| Bird paintings (about 1.2 GB, so not in git) | Hege's Google Drive folder **Fågelbilder**. Download it and put it at `bird_src/Fågelbilder/`, or set `KVITTER_IMAGES` to the folder. A Drive download named `bird_src/Fågelbilder-<date>/Fågelbilder` is found automatically. |
| Fonts | `fonts/`, all SIL Open Font License (licence files are next to them) |

Columns used from the Excel sheet:

| Column | Content |
|---|---|
| A | Swedish name |
| D | Image file name |
| E | Latin name |
| H / I | Lowest and highest wingspan (cm) |
| J | Rounded average wingspan |

Rows below the "ratade fåglar från ML" heading are skipped. See `load_birds()` in `make_sheet.py` for the data quirks it works around:

- Större korsnäbb points to the wrong image.
- Stenskvätta appears twice.
- 24 rows have no image name, so the image is matched by the bird's name.

## Files

- **`make_faltdagbok.py`**: the cards to use. Front and back design, the QR codes, and the command line.
- **`make_sheet.py`**: the shared machinery.
  - Reading the Excel sheet and matching images.
  - The A4 grid and the mirrored back page.
  - Bleed, the cut lines, and the print note.
  - It also has the first "Nordisk minimal" design. That design is superseded, but `python make_sheet.py poker` still works.
- **`make_designs.py`**: helpers used by the Fältdagbok script.
  - `wash()` lays a painting onto the paper colour with a ragged watercolour edge.
  - It also has text and wordmark helpers.
  - Run on its own, it makes the 10 design sketches Hege chose from. Those need Windows' Palatino and Constantia fonts.
- **`make_duplex_test.py`**: the alignment test sheet, see below.
- **`card_codes.csv`**: obsolete. These are the old random QR codes; the QR codes are now base64 of the Latin name. It is not used by `make_faltdagbok.py`.

## Design decisions (from Hege)

- **Paper and ink:** very light beige paper `#f7f1e5` with dark brown text `#3a2a1d`. The handwriting colour is `#7a6a4f`.
- **Fonts:** Cormorant Garamond for names and numbers, and Caveat for the handwriting ("vingspann", the wordmark). The Cormorant digits in `fonts/` were remapped to lining figures, so "154" sits evenly on the line. Keep these font files.
- **Wordmark:** "Kvitter" with a small bird as the dot on the i (`wordmark()` and `Card.bird_mark()`).
- **Painting:**
  - It fills the top of the card down to 54 mm (`PIC_BOTTOM`).
  - It must never look hard-cropped. At most 15 % of its height is cut (`MAX_CROP`), and the sides and bottom fade raggedly into the paper.
  - Hege rejected hard edges and cut-off heads several times.
- **Wingspan:** it is central to the game, so it is the largest text on the card. The 30 pt number comes first, with the range small and light below it.
- **Back:**
  - It must look the same on every card. It has soft blue and green watercolour blooms, "Kvitter" in Caveat, and the QR code in a fixed 33 mm square.
  - There is no card number and no "skanna och lyssna".
- **No frames or borders.**

## QR codes

Each QR code holds the bird's Latin name in plain base64. For example, `Tetrao urogallus` becomes `VGV0cmFvIHVyb2dhbGx1cw==` (see `latin_code()`). The app reads this format in `kvitter-app/src/lib/qr.ts`, and the server looks the bird up by Latin name.

Every code uses QR version 3, error level M, so all codes are the same size. Version 3 fits the longest name, *Chroicocephalus ridibundus*.

To check a sheet, render the back page and decode it with `zxing-cpp`. All 9 test codes decoded, and each one sits behind the right bird.

## Printing and cutting

1. Print at **100 % / actual size** (not "fit to page"), double-sided, **flipping on the long edge**. The same note is printed at the top of each front page.
2. The cut lines are on the fronts only. Cut from the front side. The backs have 6 mm of extra colour past every cut, so a small shift doesn't show.

The PDF lines up exactly: the grid is centred on the page and the back columns are mirrored. When the first print didn't match, the cause was the printer, either scaling or the duplex shift of home printers.

**To correct a printer's shift:**

1. Print `kvitter_duplex_test_A4.pdf` the same way.
2. Hold it up to a lamp and read where the front crosses show through on the back's mm scales.
3. Build the cards with `--back-offset X,Y` (mm; right and down are plus, as seen on the back).

If the readings differ between the top and the bottom, the printer is scaling the page.

## Still to do

1. **Duplex alignment is not confirmed yet.** Print the test sheet, measure the offset, rebuild with `--back-offset`, and print a sheet of cards to check.
2. **Server bird list:** the server's `birds.json` (repo `JoErTeGe/birdster-audio-server`) has 92 birds. 80 of the 154 card birds are missing from it, including the test birds Backsvala, Gärdsmyg and Kungsfiskare. Those cards scan, but the server won't know them.
3. **Card size:** the manufacturer quote says 57 × 87 mm. Their guide's standard is bridge 58 × 88, and poker is 63 × 88. Decide on one and add it to `SIZES` in `make_sheet.py` if it's new.
4. **Production files for the printer (Fabryka Kart):** not made yet. Their guide asks for:
   - CMYK with the ISO Coated v2 (300 %) profile
   - one card per page
   - TrimBox and BleedBox set
   - 3 mm bleed and a 3 mm safe margin
   - ASCII file names

   The current PDFs are RGB A4 sheets for home printing.
5. **Images:**
   - The Korp painting is only 687 px wide (about 277 dpi at card width). It may need a better source.
   - Check that every bird looks right with the crop and fade, using `--all`.
