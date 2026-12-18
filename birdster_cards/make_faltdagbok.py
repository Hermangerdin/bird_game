"""Kvitter cards in the Fältdagbok style (from the "Kvitter nature card designs"
artifact): Cormorant Garamond with Caveat handwriting, soft watercolour blooms on
the back. Hege's changes: dark brown text on very light beige paper, no
"skanna och lyssna", and the wingspan as a big number with the range below it.
The back is identical on every card except for the card's own QR code.

Usage:  python make_faltdagbok.py poker|bridge [--all] [--back-offset X,Y]
QR codes hold the bird's Latin name in base64 (see latin_code()).
Fonts (all OFL, in fonts/): Cormorant Garamond (digits remapped to lining
figures), Caveat. See README.md.
"""
import base64, io, os, sys
import numpy as np
import segno
from PIL import Image
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

import make_sheet as ms
import make_designs as md
from make_designs import text, tw, fit, wordmark, put_pic, span

PAPER = "#f7f1e5"   # very light beige
BROWN = "#3a2a1d"   # dark brown ink
HAND = "#7a6a4f"    # handwriting brown (from the design)
LATIN = "#6e5d4a"
RULE = "#d9cfba"
WEAK = "#a3957f"    # weak colour for the range

for _n, _f in (("CG", "CormorantGaramond-SemiBold"), ("CGM", "CormorantGaramond-Medium"),
               ("CGI", "CormorantGaramond-MediumItalic"), ("CV", "Caveat-Bold"), ("CVM", "Caveat-Medium")):
    pdfmetrics.registerFont(TTFont(_n, os.path.join(ms.HERE, "fonts", _f + ".ttf")))


def paper(card, bl, br, bt, bb):
    c, w, h = card.c, card.w, card.h
    c.saveState()
    ms.clip_card(card, bl, br, bt, bb)
    card.rect(-bl, -bt, w + bl + br, h + bt + bb, PAPER)
    c.restoreState()


PIC_BOTTOM = 54   # mm from the top: the painting fills the card down to here
FADE = 7          # mm of watercolour fade at the painting's lower edge


MAX_CROP = 0.15   # never cut more than this share of the painting's height
CROP_TOP = 0.3    # of what is cut, this share comes off the top


def cover_picture(bird, w_mm, h_mm, seed):
    """The painting fills the top of the card like the original Fältdagbok. At most
    MAX_CROP of its height is cut, so birds are not chopped; where it does not
    reach the card's sides, and along its lower edge, it dissolves into the paper
    with a ragged watercolour fade."""
    a = md.prepared(os.path.join(ms.IMG_DIR, bird["img"]))
    bw, bh = round(w_mm / 25.4 * ms.DPI), round(h_mm / 25.4 * ms.DPI)
    H0, W0 = a.shape[:2]
    s = min(max(bw / W0, bh / H0), bh / (H0 * (1 - MAX_CROP)))
    pw, ph = round(W0 * s), round(H0 * s)
    img = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((pw, ph), Image.LANCZOS)).astype(np.float32)
    y0 = max(0, round((ph - bh) * CROP_TOP))
    img = img[y0:y0 + bh]
    if pw > bw:
        x0 = (pw - bw) // 2
        img = img[:, x0:x0 + bw]
    hh, ww = img.shape[:2]
    full = np.full((bh, bw, 3), 255, np.float32)
    ox = (bw - ww) // 2
    full[:hh, ox:ox + ww] = img
    pmm = ms.DPI / 25.4
    rng = np.random.default_rng(seed)
    noise = 0.75 * md.smooth_noise((bh, bw), 5 * pmm, rng) + 0.3 * md.smooth_noise((bh, bw), 1.6 * pmm, rng)
    yy = np.arange(bh, dtype=np.float32)[:, None]
    xx = np.arange(bw, dtype=np.float32)[None, :]
    d = np.minimum(hh - yy, np.minimum(xx - ox, ox + ww - xx)) / pmm  # mm inside the painting (not the top)
    edge = d - 1.5 + noise * 1.3
    alpha = md.smoothstep(edge / (FADE * 0.55))
    thin = 0.6 + 0.4 * md.smoothstep(edge / FADE)
    paint = 1 - (alpha * thin)[..., None] * (1 - full / 255.0)
    out = np.array(ms.hex_rgb(PAPER), np.float32)[None, None, :] * paint
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def draw_front(card, bird, bl, br, bt, bb):
    c, w, h = card.c, card.w, card.h
    b = ms.BLEED
    paper(card, bl, br, bt, bb)
    im = cover_picture(bird, w + 2 * b, PIC_BOTTOM + b, seed=sum(map(ord, bird["name"])))
    buf = io.BytesIO(); im.save(buf, "PNG"); buf.seek(0)
    c.saveState()
    ms.clip_card(card, bl, br, bt, bb)
    c.drawImage(ImageReader(buf), card.X(-b), card.Y(PIC_BOTTOM), (w + 2 * b) * ms.mm, (PIC_BOTTOM + b) * ms.mm)
    c.restoreState()
    sz = fit(bird["name"], "CG", 19, w - 9)
    text(card, bird["name"], 4.5, 60.8, "CG", sz, BROWN)
    text(card, bird["latin"], 4.5, 65, "CGI", 10, LATIN)
    md.rule(card, 4.5, 67.8, w - 4.5, RULE, 0.5)
    big, rng = span(bird)
    # the wingspan is central to the game: largest text on the card
    text(card, "vingspann", 4.5, 76.5, "CVM", 14, HAND)
    num = str(int(bird["avg"]))
    unit_w = tw(" cm", "CG", 14)
    text(card, num, w - 4.5 - unit_w, 77.6, "CG", 30, BROWN, "right")
    text(card, " cm", w - 4.5, 77.6, "CG", 14, BROWN, "right")
    text(card, rng, w - 4.5, 82.6, "CGM", 9, WEAK, "right")
    wordmark(card, 4.5, 83, 10, "CVM", HAND, HAND, PAPER)
    return 0


_blooms = {}


def blooms(w, h, bleed):
    """Soft blue and green watercolour blooms, the same on every back."""
    key = (w, h)
    if key not in _blooms:
        dpi = 150
        W, H = w + 2 * bleed, h + 2 * bleed
        px, py = round(W / 25.4 * dpi), round(H / 25.4 * dpi)
        y, x = np.mgrid[0:py, 0:px] / (dpi / 25.4) - bleed  # mm in card space
        bg = np.array(ms.hex_rgb(PAPER), np.float32)

        def blob(cx, cy, rx, ry, col, a):
            d = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
            return np.clip(1 - d, 0, 1) ** 1.6 * a, np.array(col, np.float32)

        out = np.broadcast_to(bg, (py, px, 3)).copy()
        for cx, cy, rx, ry, col, a in ((w / 2, h * 0.47, w * 0.72, h * 0.3, (150, 186, 214), 0.42),
                                       (w / 2, h + 1.5, w * 0.62, h * 0.17, (170, 196, 140), 0.45)):
            t, colv = blob(cx, cy, rx, ry, col, a)
            out = out * (1 - t[..., None]) + colv * t[..., None]
        buf = io.BytesIO()
        Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(buf, "PNG")
        _blooms[key] = buf.getvalue()
    return io.BytesIO(_blooms[key])


QR_VERSION = 3
QR_BOX = 33  # mm


def draw_back(card, code, bl, br, bt, bb):
    c, w, h = card.c, card.w, card.h
    b = ms.BACK_BLEED
    c.saveState()
    ms.clip_card(card, bl, br, bt, bb)
    c.drawImage(ImageReader(blooms(w, h, b)), card.X(-b), card.Y(h + b), (w + 2 * b) * ms.mm, (h + 2 * b) * ms.mm)
    c.restoreState()
    wordmark(card, w / 2, 29, 34, "CV", BROWN, HAND, PAPER, "center")
    # every QR is version 3 (fits the longest Latin name), drawn in the same 33 mm
    # square, so all backs look the same; only the pattern differs
    qr = segno.make(code, error="m", version=QR_VERSION, micro=False)
    mat = qr.matrix
    n = len(mat)
    box = QR_BOX
    mod = box / (n + 8)  # 4-module quiet zone on each side
    bx, by = (w - box) / 2, 36
    c.saveState()
    c.setFillColor("#fffdf8"); c.setStrokeColor("#ddd5c1"); c.setLineWidth(0.5)
    c.roundRect(card.X(bx), card.Y(by + box), box * ms.mm, box * ms.mm, 2 * ms.mm, stroke=1, fill=1)
    c.restoreState()
    p = c.beginPath()
    for r, row in enumerate(mat):
        for col, v in enumerate(row):
            if v:
                p.rect(card.X(bx + (col + 4) * mod), card.Y(by + (r + 5) * mod), mod * ms.mm, mod * ms.mm)
    c.setFillColor("#2b2016")
    c.drawPath(p, stroke=0, fill=1)
    return qr.version


ms.draw_front = draw_front
ms.draw_back = draw_back

def latin_code(latin):
    """What the QR code holds: the Latin name in base64, e.g. Tetrao urogallus ->
    VGV0cmFvIHVyb2dhbGx1cw== (read by kvitter-app/src/lib/qr.ts)."""
    return base64.b64encode(" ".join(latin.split()).encode("utf-8")).decode("ascii")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", nargs="?", default="poker", choices=list(ms.SIZES))
    ap.add_argument("--all", action="store_true", help="all birds instead of the 9 test birds")
    ap.add_argument("--back-offset", default="0,0",
                    help="dx,dy in mm to move the back page (read them off the duplex test sheet)")
    a = ap.parse_args()
    dx, dy = (float(v) for v in a.back_offset.split(","))
    birds = ms.load_birds()
    if not a.all:
        byname = {b["name"]: b for b in birds}
        birds = [byname[n] for n in ms.TEST_BIRDS]
    codes = {b["name"]: latin_code(b["latin"]) for b in birds}
    s = ms.SIZES[a.kind]
    out = os.path.join(ms.HERE, f"kvitter_faltdagbok_{a.kind}_{s['w']}x{s['h']}_A4.pdf")
    ms.make_pdf(a.kind, birds, codes, out, back_offset=(dx, dy))
    print("wrote", out, round(os.path.getsize(out) / 1e6, 1), "MB")
