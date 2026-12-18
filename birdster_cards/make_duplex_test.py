"""One A4 sheet that measures how far your printer shifts the back side.

Usage:  python make_duplex_test.py      -> kvitter_duplex_test_A4.pdf

Print it double-sided exactly like the cards (100 %, flip on the long edge).
The front has thin crosses. The back has millimetre scales at the same places.
Hold the sheet up to a lamp, look at the BACK, and read where each front line
shows through on the scale. Then build the cards with
    python make_faltdagbok.py poker --back-offset X,Y
where X is the reading on the horizontal scales and Y on the vertical ones.
"""
import os
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
import make_sheet as ms

W, H = ms.PAGE_W, ms.PAGE_H
POINTS = [(W / 2, 40), (W / 2, H - 40), (35, H / 2), (W - 35, H / 2), (W / 2, H / 2)]
SPAN = 8  # scale runs -8..+8 mm


def Y(y):
    return (H - y) * mm


def front(pdf):
    pdf.setStrokeColor("#000000"); pdf.setLineWidth(0.25)
    for x, y in POINTS:
        pdf.line((x - 12) * mm, Y(y), (x + 12) * mm, Y(y))
        pdf.line(x * mm, Y(y - 12), x * mm, Y(y + 12))
    pdf.setFont("MB", 11)
    pdf.drawCentredString(W / 2 * mm, Y(18), "Kvitter duplex-test: FRAMSIDA")
    pdf.setFont("MR", 8)
    pdf.drawCentredString(W / 2 * mm, Y(24), "Skriv ut i 100 %, dubbelsidigt, vänd längs långsidan.")


def scale(pdf, x, y, horizontal):
    pdf.setStrokeColor("#000000")
    for v in range(-SPAN, SPAN + 1):
        L = 4 if v % 5 == 0 else (2.5 if v else 6)
        L = 6 if v == 0 else L
        pdf.setLineWidth(0.35 if v == 0 else 0.2)
        if horizontal:  # ticks along x, for reading the front's vertical line
            pdf.line((x + v) * mm, Y(y - 14), (x + v) * mm, Y(y - 14 + L))
            pdf.line((x + v) * mm, Y(y + 14), (x + v) * mm, Y(y + 14 - L))
        else:           # ticks along y, for reading the front's horizontal line
            pdf.line((x - 14) * mm, Y(y + v), (x - 14 + L) * mm, Y(y + v))
            pdf.line((x + 14) * mm, Y(y + v), (x + 14 - L) * mm, Y(y + v))
    pdf.setFont("MR", 4.5)
    for v in (-SPAN, -5, 0, 5, SPAN):
        if horizontal:
            pdf.drawCentredString((x + v) * mm, Y(y - 16.5), f"{v:+d}" if v else "0")
        else:
            pdf.drawRightString((x - 15) * mm, Y(y + v + 0.6), f"{v:+d}" if v else "0")


def back(pdf):
    # the back page is seen flipped on the long edge: front x maps to W - x
    for x, y in POINTS:
        bx = W - x
        scale(pdf, bx, y, True)
        scale(pdf, bx, y, False)
    pdf.setFont("MB", 11)
    pdf.drawCentredString(W / 2 * mm, Y(18), "BAKSIDA: håll mot ljuset")
    pdf.setFont("MR", 8)
    for i, t in enumerate([
            "Läs var framsidans streck syns på skalorna.",
            "X = avläsning på de vågräta skalorna (ovanför/under korsen), höger = plus.",
            "Y = avläsning på de lodräta skalorna (bredvid korsen), nedåt = plus.",
            "Bygg korten med:  python make_faltdagbok.py poker --back-offset X,Y",
            "Olika värden uppe och nere, eller till vänster och höger, betyder att",
            "skrivaren skalar sidan: välj 100 % / faktisk storlek och skriv ut igen."]):
        pdf.drawCentredString(W / 2 * mm, Y(H / 2 + 30 + i * 5), t)


if __name__ == "__main__":
    out = os.path.join(ms.HERE, "kvitter_duplex_test_A4.pdf")
    pdf = canvas.Canvas(out, pagesize=(W * mm, H * mm))
    pdf.setTitle("Kvitter duplex test")
    front(pdf); pdf.showPage()
    back(pdf); pdf.showPage()
    pdf.save()
    print("wrote", out)
