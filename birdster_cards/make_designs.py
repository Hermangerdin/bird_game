"""Kvitter: 10 front-design variations, each shown on 3 birds (one design per row).

Usage:  python make_designs.py
Writes kvitter_designs_poker_63x88_A4.pdf (4 pages, full-length cut lines) and
kvitter_designs_overview.png (all 10 designs on Berguv).
The painting is laid on the card with a ragged watercolour edge (see wash()).
"""
import io, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

import make_sheet as ms
from make_sheet import Card, cm, load_birds, IMG_DIR, DPI, PAGE_W, PAGE_H, hex_rgb

HERE = ms.HERE
W, H = 63, 88  # poker
BIRDS = ["Berguv", "Kungsfiskare", "Sångsvan"]
INK, TEAL, GREY = "#16191a", "#2a9fa8", "#9a9a90"
BEIGE = "#f4efe4"

FONTS = r"C:\Windows\Fonts"
# Palatino and Constantia ship with Windows only; they are needed just for the
# 10 design sketches (main() below), not for make_faltdagbok.py, which imports helpers.
for name, f in (("PR", "pala"), ("PI", "palai"), ("PB", "palab"),
                ("CR", "constan"), ("CI", "constani"), ("CB", "constanb")):
    if os.path.exists(os.path.join(FONTS, f + ".ttf")):
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONTS, f + ".ttf")))


# ---------------------------------------------------------------- picture ---
_prep = {}


def prepared(path):
    """Painting on pure white paper, trimmed to its painted area (cached)."""
    if path not in _prep:
        im = Image.open(path)
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.split()[-1])
            im = bg
        a = np.asarray(im.convert("RGB")).astype(np.float32)
        k = max(8, min(a.shape[:2]) // 40)
        corners = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
                                  a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)])
        a = np.clip(a * (255.0 / np.maximum(np.median(corners, axis=0), 1)), 0, 255)
        ys, xs = np.where(a.min(axis=2) < 232)
        x0, x1 = np.percentile(xs, [0.02, 99.98]).astype(int)
        y0, y1 = np.percentile(ys, [0.02, 99.98]).astype(int)
        _prep[path] = a[y0:y1 + 1, x0:x1 + 1]
    return _prep[path]


def smooth_noise(shape, sigma_px, rng):
    n = ndimage.gaussian_filter(rng.normal(size=shape), sigma_px)
    return n / (n.std() + 1e-6)


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def wash(path, w_mm, h_mm, bg, seed):
    """Whole painting, fitted in the box, with a ragged watercolour edge:
    the outline is eaten into by layered noise, the paint thins out toward the
    edge, and the result is multiplied onto the card colour."""
    a = prepared(path)
    bw, bh = round(w_mm / 25.4 * DPI), round(h_mm / 25.4 * DPI)
    s = min(bw / a.shape[1], bh / a.shape[0])
    pw, ph = round(a.shape[1] * s), round(a.shape[0] * s)
    img = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((pw, ph), Image.LANCZOS)).astype(np.float32)
    full = np.full((bh, bw, 3), 255, np.float32)
    ox, oy = (bw - pw) // 2, (bh - ph) // 2
    full[oy:oy + ph, ox:ox + pw] = img
    pmm = DPI / 25.4  # px per mm
    ink = full.min(axis=2) < 238
    ink = ndimage.binary_closing(ink, iterations=int(0.8 * pmm))
    ink = ndimage.binary_fill_holes(ink)
    lab, n = ndimage.label(ink)  # keep only the painting, drop stray specks
    if n > 1:
        ink = lab == (np.argmax(ndimage.sum(ink, lab, range(1, n + 1))) + 1)
    d = ndimage.distance_transform_edt(ink) / pmm  # mm inside the outline
    rng = np.random.default_rng(seed)
    noise = 0.75 * smooth_noise((bh, bw), 5 * pmm, rng) + 0.3 * smooth_noise((bh, bw), 1.6 * pmm, rng)
    edge = d - 1.8 + noise * 1.0            # > 0 inside the new irregular outline
    alpha = smoothstep(edge / 0.8 + 0.5)    # soft but defined, like a dried wash
    keep, n = ndimage.label(alpha > 0.5)
    if n > 1:
        big = keep == (np.argmax(ndimage.sum(alpha > 0.5, keep, range(1, n + 1))) + 1)
        big = ndimage.gaussian_filter(ndimage.binary_dilation(big, iterations=int(0.5 * pmm)).astype(np.float32), 0.3 * pmm)
        alpha = alpha * big
    thin = 0.6 + 0.4 * smoothstep(edge / 2.5)  # paint thins near the edge
    rim = 0
    paint = full / 255.0
    cover = alpha * thin
    paint = 1 - cover[..., None] * (1 - paint)
    out = np.array(hex_rgb(bg), np.float32)[None, None, :] * paint
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def put_pic(card, bird, x, y, w, h, bg):
    im = wash(os.path.join(IMG_DIR, bird["img"]), w, h, bg, seed=sum(map(ord, bird["name"])) + int(x * 7 + y))
    # pixels that are plain card colour become transparent, so no box edge shows
    a = np.asarray(im).astype(np.int16)
    plain = (np.abs(a - np.array(hex_rgb(bg), np.int16)).max(axis=2) <= 1)
    im = im.convert("RGBA")
    im.putalpha(Image.fromarray(np.where(plain, 0, 255).astype(np.uint8)))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    card.c.drawImage(ImageReader(buf), card.X(x), card.Y(y + h), w * mm, h * mm, mask="auto")


# ------------------------------------------------------------ type helpers ---
def tw(s, font, size, track=0):
    return pdfmetrics.stringWidth(s, font, size) / mm + track * (len(s) - 1) * 0.3528


def text(card, s, x, y, font, size, color, anchor="left", track=0, angle=0):
    c = card.c
    w = tw(s, font, size, track)
    dx = {"left": 0, "center": -w / 2, "right": -w}[anchor]
    c.saveState()
    c.translate(card.X(x), card.Y(y))
    if angle:
        c.rotate(angle)
    t = c.beginText(dx * mm, 0)
    t.setFont(font, size)
    t.setCharSpace(track)
    t.setFillColor(color)
    t.textOut(s)
    c.drawText(t)
    c.restoreState()


def fit(s, font, size, max_w, track=0, min_size=8):
    while tw(s, font, size, track) > max_w and size > min_size:
        size -= 0.25
    return size


def wordmark(card, x, base, size, font, color, bird, eye, anchor="left"):
    word = "Kvıtter"
    w = tw(word, font, size)
    if anchor == "center":
        x -= w / 2
    elif anchor == "right":
        x -= w
    text(card, word, x, base, font, size, color)
    em = size * 0.3528
    ix = x + tw("Kv", font, size)
    iw = tw("ı", font, size)
    b = em * 0.62
    card.bird_mark(ix + iw / 2 - b * 0.55, base - em * 0.74 - b * 0.55, b, bird, eye)


def rule(card, x0, y, x1, color, width=0.5, dash=None):
    c = card.c
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(width)
    if dash:
        c.setDash(*dash)
    c.line(card.X(x0), card.Y(y), card.X(x1), card.Y(y))
    c.restoreState()


def frame(card, inset, color, width=0.5, r=0):
    c = card.c
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(width)
    c.roundRect(card.X(inset), card.Y(H - inset), (W - 2 * inset) * mm, (H - 2 * inset) * mm, r * mm, stroke=1, fill=0)
    c.restoreState()


def span(b):
    return f"{int(b['avg'])} cm", f"{cm(b['lo'])}–{cm(b['hi'])} cm"


def wing(card, cx, cy, size, color, flip=False):
    """A simple line-drawn wing of five feathers."""
    c = card.c
    c.saveState()
    c.setStrokeColor(color)
    c.setLineWidth(0.45)
    c.setLineCap(1)
    k = -1 if flip else 1
    for i in range(5):
        L = size * (1 - i * 0.15)
        y_off = -i * size * 0.09
        p = c.beginPath()
        p.moveTo(card.X(cx), card.Y(cy + y_off * 0.3))
        p.curveTo(card.X(cx + k * L * 0.35), card.Y(cy - size * 0.35 + y_off),
                  card.X(cx + k * L * 0.7), card.Y(cy - size * 0.3 + y_off),
                  card.X(cx + k * L), card.Y(cy - size * 0.05 + y_off))
        c.drawPath(p, stroke=1, fill=0)
    c.restoreState()


# ---------------------------------------------------------------- designs ---
def d1_klassisk(card, b):
    """Reference-like: serif capitals centred, number in italic at the foot."""
    OCHRE = "#a88a4c"
    frame(card, 4, OCHRE, 0.6, r=2.5)
    wordmark(card, W / 2, 9.2, 6.5, "PB", OCHRE, OCHRE, BEIGE, "center")
    n = b["name"].upper()
    sz = fit(n, "PR", 15, W - 12, track=1.2)
    text(card, n, W / 2, 17, "PR", sz, INK, "center", track=1.2)
    text(card, b["latin"], W / 2, 21.3, "PI", 8, INK, "center")
    put_pic(card, b, 7, 23.5, W - 14, 46, BEIGE)
    big, rng = span(b)
    text(card, "VINGSPANN", W / 2, 74, "PR", 5.5, GREY, "center", track=1.2)
    text(card, big, W / 2, 79.6, "PI", 14, INK, "center")
    text(card, rng, W / 2, 83, "PR", 6, GREY, "center")


def d2_nordisk(card, b):
    """The current Nordisk minimal layout, with the new watercolour edge."""
    put_pic(card, b, 4, 4, W - 8, 56, BEIGE)
    sz = fit(b["name"], "MX", 14, W - 8)
    text(card, b["name"], 4, 65.5, "MX", sz, INK)
    text(card, b["latin"], 4, 70, "PI", 8.5, INK)
    rule(card, 4, 73, W - 4, "#cfc8b8")
    big, rng = span(b)
    text(card, "Vingspann", 4, 78, "MB", 7, INK)
    text(card, big, W - 4, 78, "MX", 12, TEAL, "right")
    text(card, rng, W - 4, 82, "MR", 6, GREY, "right")
    wordmark(card, 4, 83, 8, "MX", TEAL, TEAL, BEIGE)


def d3_linjal(card, b):
    """Wingspan as a ruler: the bar shows the range on a 0–250 cm scale."""
    wordmark(card, W - 4, 7.5, 7, "MX", TEAL, TEAL, BEIGE, "right")
    put_pic(card, b, 4, 9, W - 8, 50, BEIGE)
    sz = fit(b["name"], "MX", 14, W - 8)
    text(card, b["name"], 4, 65, "MX", sz, INK)
    text(card, b["latin"], 4, 69.3, "MR", 7.5, INK)
    big, rng = span(b)
    text(card, "Vingspann", 4, 75, "MB", 6.5, INK)
    text(card, big, W - 4 - tw(rng, "MR", 5.5) - 2, 75, "MX", 11, TEAL, "right")
    text(card, rng, W - 4, 75, "MR", 5.5, GREY, "right")
    x0, x1, y = 4, W - 4, 79
    sc = lambda v: x0 + (x1 - x0) * min(v, 250) / 250
    c = card.c
    c.saveState()
    c.setLineCap(1)
    c.setStrokeColor("#d8d1c2"); c.setLineWidth(1.6)
    c.line(card.X(x0), card.Y(y), card.X(x1), card.Y(y))
    c.setStrokeColor(TEAL); c.setLineWidth(1.6)
    c.line(card.X(sc(b["lo"])), card.Y(y), card.X(max(sc(b["hi"]), sc(b["lo"]) + 0.4)), card.Y(y))
    c.setStrokeColor("#b7b0a2"); c.setLineWidth(0.3)
    for v in (0, 50, 100, 150, 200, 250):
        c.line(card.X(sc(v)), card.Y(y + 1.3), card.X(sc(v)), card.Y(y + 2.1))
    c.restoreState()
    for v in (0, 100, 200):
        text(card, str(v), sc(v), 84, "MR", 4.5, GREY, "left" if v == 0 else "center")
    text(card, "250 cm", W - 4, 84, "MR", 4.5, GREY, "right")


def d4_stort_tal(card, b):
    """A big wingspan number anchors the foot of the card."""
    wordmark(card, 4, 7.5, 7, "MX", TEAL, TEAL, BEIGE)
    put_pic(card, b, 4, 9.5, W - 8, 46, BEIGE)
    sz = fit(b["name"], "MX", 13, W - 8)
    text(card, b["name"], 4, 61.5, "MX", sz, INK)
    text(card, b["latin"], 4, 65.8, "MR", 7.5, INK)
    num = str(int(b["avg"]))
    text(card, num, W - 4 - tw(" cm", "MX", 9), 83, "MX", 34, TEAL, "right")
    text(card, " cm", W - 4, 83, "MX", 9, TEAL, "right")
    _, rng = span(b)
    text(card, "Vingspann", 4, 78.5, "MB", 6.5, INK)
    text(card, rng, 4, 82.5, "MR", 6, GREY)


def d5_faltguide(card, b):
    """Field-guide header: wordmark left, wingspan pill right; centred names."""
    wordmark(card, 4.5, 8.5, 7.5, "MX", TEAL, TEAL, BEIGE)
    big, rng = span(b)
    pw = tw(big, "MX", 8.5) + 4.5
    c = card.c
    c.saveState()
    c.setStrokeColor(TEAL); c.setLineWidth(0.6)
    c.roundRect(card.X(W - 4.5 - pw), card.Y(9.8), pw * mm, 5.6 * mm, 2.8 * mm, stroke=1, fill=0)
    c.restoreState()
    text(card, big, W - 4.5 - pw / 2, 8.3, "MX", 8.5, TEAL, "center")
    text(card, rng, W - 4.5 - pw / 2, 13, "MR", 5, GREY, "center")
    put_pic(card, b, 4, 15, W - 8, 52, BEIGE)
    sz = fit(b["name"], "MX", 14, W - 10)
    text(card, b["name"], W / 2, 74.5, "MX", sz, INK, "center")
    text(card, b["latin"], W / 2, 79, "PI", 8.5, INK, "center")
    rule(card, W / 2 - 6, 82.3, W / 2 + 6, TEAL, 0.6)


def d6_vingar(card, b):
    """Serif, with two small line-drawn wings flanking the wingspan."""
    OCHRE = "#9c7d43"
    wordmark(card, W / 2, 7.2, 6, "PB", OCHRE, OCHRE, BEIGE, "center")
    n = b["name"]
    sz = fit(n, "PB", 16, W - 10)
    text(card, n, W / 2, 15, "PB", sz, INK, "center")
    text(card, b["latin"], W / 2, 19.3, "PI", 8, INK, "center")
    put_pic(card, b, 5, 22, W - 10, 50, BEIGE)
    big, rng = span(b)
    text(card, big, W / 2, 79.5, "PI", 15, INK, "center")
    half = tw(big, "PI", 15) / 2
    wing(card, W / 2 - half - 2.5, 77.5, 8, OCHRE, flip=True)
    wing(card, W / 2 + half + 2.5, 77.5, 8, OCHRE)
    text(card, rng, W / 2, 83.3, "PR", 6, GREY, "center")


def d7_medalj(card, b):
    """Double frame and a round wingspan medal over the picture's corner."""
    frame(card, 3.6, "#b9c9c6", 0.4)
    frame(card, 4.4, "#b9c9c6", 0.4)
    put_pic(card, b, 6, 6.5, W - 12, 57, BEIGE)
    big, rng = span(b)
    c = card.c
    cx, cy, r = W - 13.5, 60.5, 7
    c.saveState()
    c.setFillColor(BEIGE); c.setStrokeColor(TEAL); c.setLineWidth(0.7)
    c.circle(card.X(cx), card.Y(cy), r * mm, stroke=1, fill=1)
    c.restoreState()
    num = str(int(b["avg"]))
    text(card, num, cx, cy + 0.9, "MX", fit(num, "MX", 12, 2 * r - 3), TEAL, "center")
    text(card, "cm", cx, cy + 3.9, "MR", 5.5, TEAL, "center")
    sz = fit(b["name"], "MX", 13, W - 26)
    text(card, b["name"], 7, 71.5, "MX", sz, INK)
    text(card, b["latin"], 7, 75.8, "PI", 8, INK)
    text(card, "Vingspann " + rng, 7, 79.6, "MR", 5.8, GREY)
    wordmark(card, W - 7, 83, 6.5, "MX", TEAL, TEAL, BEIGE, "right")


def d8_sidoband(card, b, bl):
    """A tinted band down the left edge carries the name, read bottom-up."""
    BAND = "#e3ebe6"
    card.rect(-bl, -3, 15 + bl, H + 6, BAND)
    sz = fit(b["name"], "MX", 14, H - 30)
    text(card, b["name"], 9.3, H - 5, "MX", sz, INK, angle=90)
    text(card, b["latin"], 13, H - 5, "PI", 7.5, INK, angle=90)
    put_pic(card, b, 17, 4, W - 21, 62, BEIGE)
    big, rng = span(b)
    text(card, "Vingspann", 18, 72.5, "MB", 6.5, INK)
    text(card, big, W - 4, 74, "MX", 15, TEAL, "right")
    text(card, rng, W - 4, 78, "MR", 6, GREY, "right")
    wordmark(card, W - 4, 84, 7, "MX", TEAL, TEAL, BEIGE, "right")


def d9_etikett(card, b):
    """Museum label: a pale paper label under the painting."""
    put_pic(card, b, 4, 4, W - 8, 57, BEIGE)
    c = card.c
    lx, ly, lw, lh = 4, 63, W - 8, 21
    c.saveState()
    c.setFillColor("#fbf8f1"); c.setStrokeColor("#d9d0bd"); c.setLineWidth(0.45)
    c.roundRect(card.X(lx), card.Y(ly + lh), lw * mm, lh * mm, 1.2 * mm, stroke=1, fill=1)
    c.restoreState()
    sz = fit(b["name"], "MX", 12.5, lw - 6)
    text(card, b["name"], lx + 3, ly + 6.5, "MX", sz, INK)
    text(card, b["latin"], lx + 3, ly + 10.5, "PI", 8, INK)
    rule(card, lx + 3, ly + 12.8, lx + lw - 3, "#e2dac8", 0.4)
    big, rng = span(b)
    text(card, big, lx + lw - 3, ly + 18.2, "MX", 10.5, TEAL, "right")
    text(card, rng, lx + lw - 3 - tw(big, "MX", 10.5) - 2, ly + 18.2, "MR", 5.5, GREY, "right")
    wordmark(card, lx + 3, ly + 18.2, 6.5, "MX", TEAL, TEAL, "#fbf8f1")


def d10_salvia(card, b):
    """Sage paper, dark green type and an ochre leader line."""
    GREEN, OCHRE = "#24392f", "#a8813a"
    put_pic(card, b, 4, 4, W - 8, 55, SAGE)
    sz = fit(b["name"], "CB", 16, W - 8)
    text(card, b["name"], 4, 66.5, "CB", sz, GREEN)
    text(card, b["latin"], 4, 71, "CI", 8.5, GREEN)
    big, rng = span(b)
    text(card, "Vingspann", 4, 77.5, "CR", 7.5, GREEN)
    text(card, big, W - 4, 77.5, "CB", 11, OCHRE, "right")
    x0 = 4 + tw("Vingspann", "CR", 7.5) + 1.2
    x1 = W - 4 - tw(big, "CB", 11) - 1.2
    rule(card, x0, 77.3, x1, "#b7b49f", 0.5, dash=(0.4, 1.4))
    text(card, rng, W - 4, 81.3, "CR", 6, "#8b8f80", "right")
    wordmark(card, 4, 83.5, 7, "CB", OCHRE, OCHRE, SAGE)


SAGE = "#eceee2"
DESIGNS = [
    ("Klassisk", d1_klassisk, BEIGE),
    ("Nordisk", d2_nordisk, BEIGE),
    ("Linjal", d3_linjal, BEIGE),
    ("Stort tal", d4_stort_tal, BEIGE),
    ("Fältguide", d5_faltguide, BEIGE),
    ("Vingar", d6_vingar, BEIGE),
    ("Medalj", d7_medalj, BEIGE),
    ("Sidoband", d8_sidoband, BEIGE),
    ("Etikett", d9_etikett, BEIGE),
    ("Salvia", d10_salvia, SAGE),
]


# -------------------------------------------------------------------- page ---
def main():
    birds = {b["name"]: b for b in load_birds()}
    rows = [birds[n] for n in BIRDS]
    out = os.path.join(HERE, "kvitter_designs_poker_63x88_A4.pdf")
    pdf = canvas.Canvas(out, pagesize=(PAGE_W * mm, PAGE_H * mm))
    pdf.setTitle("Kvitter: 10 front designs (poker 63 x 88 mm)")
    gw, gh = 3 * W, 3 * H
    lt, tt = (PAGE_W - gw) / 2, (PAGE_H - gh) / 2
    for p in range(0, len(DESIGNS), 3):
        for r, (label, fn, bg) in enumerate(DESIGNS[p:p + 3]):
            for col, b in enumerate(rows):
                card = Card(pdf, lt + col * W, tt + r * H, W, H)
                bl = 3 if col == 0 else 0
                br = 3 if col == 2 else 0
                bt = 3 if r == 0 else 0
                bb = 3 if r == 2 else 0
                pdf.saveState()
                ms.clip_card(card, bl, br, bt, bb)
                card.rect(-bl, -bt, W + bl + br, H + bt + bb, bg)
                if fn is d8_sidoband:
                    fn(card, b, bl)
                else:
                    fn(card, b)
                pdf.restoreState()
            # design label in the left margin
            pdf.saveState()
            pdf.setFillColor("#6d6a62")
            pdf.setFont("MB", 7)
            pdf.translate((lt - 5) * mm, (PAGE_H - tt - r * H - H / 2) * mm)
            pdf.rotate(90)
            pdf.drawCentredString(0, 0, f"{p + r + 1}  {label}")
            pdf.restoreState()
        n_rows = len(DESIGNS[p:p + 3])
        xs = [lt + i * W for i in range(4)]
        ys = [tt + i * H for i in range(n_rows + 1)]
        ms.crop_marks(pdf, xs, ys, tt, 0, lt, lt + gw)
        pdf.showPage()
    pdf.save()
    print("wrote", out, round(os.path.getsize(out) / 1e6, 1), "MB")
    return out


if __name__ == "__main__":
    main()
