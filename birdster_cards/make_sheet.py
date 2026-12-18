"""Kvitter prototype: A4 sheets of bird cards, fronts on page 1, mirrored backs on page 2.

Usage:  python make_sheet.py bridge|poker [--all]
Reads bird_src/Vanliga fåglar.xlsx (sheet "Fåglar endast xeno") and bird_src/Fågelbilder.
Secret QR codes live in card_codes.csv and are made only once.
"""
import csv, io, os, re, secrets, sys, unicodedata
import openpyxl, segno
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "bird_src")
def _find_images():
    """$KVITTER_IMAGES if set, else bird_src/Fågelbilder, or else the newest downloaded copy (Fågelbilder-<date>/Fågelbilder)."""
    import glob
    if os.environ.get("KVITTER_IMAGES"):
        return os.environ["KVITTER_IMAGES"]
    direct = os.path.join(SRC, "Fågelbilder")
    if os.path.isdir(direct):
        return direct
    found = sorted(glob.glob(os.path.join(SRC, "Fågelbilder-*", "Fågelbilder")))
    return found[-1] if found else direct


IMG_DIR = _find_images()
CODES = os.path.join(HERE, "card_codes.csv")

SIZES = {  # card trim (mm) and gap between cards (0 = cards touch, bleed only outside)
    "bridge": dict(w=58, h=88, gap=6),
    "poker": dict(w=63, h=88, gap=0),
}
BLEED = 3
DPI = 350
FADE_MM = 3.2  # how far in from the painting's edge it fades into the card
PAGE_W, PAGE_H = 210, 297
TEST_BIRDS = ["Gärdsmyg", "Blåmes", "Domherre", "Kungsfiskare", "Backsvala",
              "Gräsand", "Storlom", "Berguv", "Sångsvan"]

INK, TEAL, GREY, RULE = "#0e0e0e", "#2a9fa8", "#9a9a90", "#cfc8b8"
CARD_BG = BACK_BG = "#f4efe4"  # warm beige paper


def hex_rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]

for name, w in (("MR", 500), ("MB", 700), ("MX", 800)):
    pdfmetrics.registerFont(TTFont(name, os.path.join(HERE, "fonts", f"Manrope-{w}.ttf")))


# ---------- bird data ----------
def norm(s):
    return unicodedata.normalize("NFC", str(s)).strip().lower().replace("_", " ")


def load_birds():
    ws = openpyxl.load_workbook(os.path.join(SRC, "Vanliga fåglar.xlsx"), data_only=True)["Fåglar endast xeno"]
    files = os.listdir(IMG_DIR)
    by_full = {norm(f): f for f in files}
    by_stem = {norm(os.path.splitext(f)[0]): f for f in files}
    birds, seen = [], set()
    for row in ws.iter_rows(min_row=2, values_only=True):
        name = row[0]
        if not name:
            continue
        name = str(name).strip()
        if name.startswith("ratade"):  # rejected birds below this line
            break
        if name in seen:
            continue
        seen.add(name)
        if name == "Större korsnäbb":  # Excel points at the wrong picture
            img = "Större korsnäbb.jfif"
        elif row[3] and norm(row[3]) in by_full:
            img = by_full[norm(row[3])]
        else:
            img = by_stem.get(norm(name))
        if not img:
            print("no picture:", name)
            continue
        birds.append(dict(name=name, latin=str(row[4]).strip(), lo=row[7], hi=row[8],
                          avg=row[9], img=img))
    return birds


def load_codes(birds):
    codes = {}
    if os.path.exists(CODES):
        with open(CODES, encoding="utf-8") as f:
            codes = {r["name"]: r["code"] for r in csv.DictReader(f)}
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
    used = set(codes.values())
    added = False
    for b in birds:
        if b["name"] not in codes:
            while True:
                c = "".join(secrets.choice(alphabet) for _ in range(6))
                if c not in used:
                    break
            codes[b["name"]] = c
            used.add(c)
            added = True
    if added:
        with open(CODES, "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["code", "name", "latin", "image"])
            for b in birds:
                wr.writerow([codes[b["name"]], b["name"], b["latin"], b["img"]])
    return codes


def cm(v):
    v = float(v)
    return (str(int(v)) if v == int(v) else f"{v:.1f}".replace(".", ","))


# ---------- drawing helpers (card coordinates: mm from top-left of trim) ----------
class Card:
    def __init__(self, c, x0, y0, w, h):
        self.c, self.x0, self.y0, self.w, self.h = c, x0, y0, w, h  # x0,y0 = trim top-left on page (mm, from top)

    def X(self, x):
        return (self.x0 + x) * mm

    def Y(self, y):
        return (PAGE_H - self.y0 - y) * mm

    def rect(self, x, y, w, h, fill, r=0):
        self.c.setFillColor(fill)
        if r:
            self.c.roundRect(self.X(x), self.Y(y + h), w * mm, h * mm, r * mm, stroke=0, fill=1)
        else:
            self.c.rect(self.X(x), self.Y(y + h), w * mm, h * mm, stroke=0, fill=1)

    def text(self, s, x, y, font, size, color, anchor="left", slant=0):
        c = self.c
        c.saveState()
        c.setFillColor(color)
        c.translate(self.X(x), self.Y(y))
        if slant:
            c.skew(0, slant)
        c.setFont(font, size)
        {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}[anchor](0, 0, s)
        c.restoreState()

    def bird_mark(self, x, y, size, color, eye):
        """The plan's bird mark (100-unit box), top-left at (x, y), size in mm."""
        c, k = self.c, size / 100
        P = lambda px, py: (self.X(x + px * k), self.Y(y + py * k))
        d = "M18 66c8-2 15-6 20-12-6-9-6-22 2-31 9-10 25-11 34-1 3 3 5 7 6 11l12 4-12 4c-1 17-13 31-30 34-10 2-20 0-28-5z"
        p = c.beginPath()
        cur = (0, 0)
        for cmd, args in re.findall(r"([MclZz])([^MclZz]*)", d):
            nums = [float(n) for n in re.findall(r"-?\d+\.?\d*", args)]
            if cmd == "M":
                cur = (nums[0], nums[1]); p.moveTo(*P(*cur))
            elif cmd == "c":
                for i in range(0, len(nums), 6):
                    a = nums[i:i + 6]
                    pts = [(cur[0] + a[j], cur[1] + a[j + 1]) for j in (0, 2, 4)]
                    p.curveTo(*P(*pts[0]), *P(*pts[1]), *P(*pts[2])); cur = pts[2]
            elif cmd == "l":
                for i in range(0, len(nums), 2):
                    cur = (cur[0] + nums[i], cur[1] + nums[i + 1]); p.lineTo(*P(*cur))
            else:
                p.close()
        c.setFillColor(color)
        c.drawPath(p, stroke=0, fill=1)
        c.setFillColor(eye)
        ex, ey = P(66, 33)
        c.circle(ex, ey, 3.6 * k * mm, stroke=0, fill=1)


def picture(path, w_mm, h_mm, seed=0):
    """Fit the painting to the box width, keep its own soft edges, and fade any
    cropped top/bottom edge softly into white. Returns an RGB image at DPI."""
    import numpy as np
    from PIL import ImageFilter
    im = Image.open(path)
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    else:
        im = im.convert("RGB")
    a = np.asarray(im).astype(np.float32)
    # make the paper tone pure white (sampled from the corners)
    k = max(8, min(a.shape[:2]) // 40)
    corners = np.concatenate([a[:k, :k].reshape(-1, 3), a[:k, -k:].reshape(-1, 3),
                              a[-k:, :k].reshape(-1, 3), a[-k:, -k:].reshape(-1, 3)])
    paper = np.median(corners, axis=0)
    a = np.clip(a * (255.0 / np.maximum(paper, 1)), 0, 255)
    # bounding box of the painted part
    ink = a.min(axis=2) < 232
    ys, xs = np.where(ink)
    x0, x1 = np.percentile(xs, [0.02, 99.98]).astype(int)
    y0, y1 = np.percentile(ys, [0.02, 99.98]).astype(int)
    a = a[y0:y1 + 1, x0:x1 + 1]
    H, W = a.shape[:2]
    box_w = round(w_mm / 25.4 * DPI)
    box_h = round(h_mm / 25.4 * DPI)
    # which sides of the painting run into the file's border (no natural edge there)
    Hf, Wf = ink.shape
    tol = 0.01
    touch = dict(left=x0 <= Wf * tol, right=x1 >= Wf * (1 - tol), top=y0 <= Hf * tol, bottom=y1 >= Hf * (1 - tol))
    # show the whole painting: fit inside the box, never crop
    scale = min(box_w / W, box_h / H)
    px_w, px_h = round(W * scale), round(H * scale)
    eff_dpi = W / (px_w / DPI)
    img = np.asarray(Image.fromarray(a.astype(np.uint8)).resize((px_w, px_h), Image.LANCZOS)).astype(np.float32)
    # soft, ragged fade only where the painting hits the file border
    rng = np.random.default_rng(seed)
    hh, ww = img.shape[:2]
    def ragged(n_px, length, amp):
        n = rng.normal(size=n_px // 40 + 3)
        n = np.interp(np.linspace(0, len(n) - 1, n_px), np.arange(len(n)), n) * amp
        d = np.arange(length, dtype=np.float32)[:, None] / length
        t = np.clip(d * 1.25 - 0.1 + n[None, :], 0, 1)
        return t * t * (3 - 2 * t)
    alpha = np.ones((hh, ww), np.float32)
    f = round(5 / 25.4 * DPI)
    if touch["top"]: alpha[:f] = np.minimum(alpha[:f], ragged(ww, f, 0.3))
    if touch["bottom"]: alpha[-f:] = np.minimum(alpha[-f:], ragged(ww, f, 0.3)[::-1])
    if touch["left"]: alpha[:, :f] = np.minimum(alpha[:, :f], ragged(hh, f, 0.3).T)
    if touch["right"]: alpha[:, -f:] = np.minimum(alpha[:, -f:], ragged(hh, f, 0.3).T[:, ::-1])
    if any(touch.values()):
        alpha = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))) / 255.0
        img = img * alpha[..., None] + 255 * (1 - alpha[..., None])
    # feather the painting's outline so it melts into the card, then lay it on
    # the beige card like ink on paper (multiply: white paper becomes the card colour)
    full = np.full((box_h, box_w, 3), 255, np.float32)
    ox, oy = (box_w - ww) // 2, (box_h - hh) // 2
    full[oy:oy + hh, ox:ox + ww] = img
    # wide fade: opacity grows with the distance inside the painting's outline
    from scipy import ndimage
    ink_m = full.min(axis=2) < 236
    ink_m = ndimage.binary_closing(ink_m, iterations=12)
    ink_m = ndimage.binary_fill_holes(ink_m)
    dist = ndimage.distance_transform_edt(ink_m)
    R = FADE_MM / 25.4 * DPI
    rng2 = np.random.default_rng(seed + 1)
    noise = ndimage.gaussian_filter(rng2.normal(size=(box_h // 20 + 2, box_w // 20 + 2)), 1.5)
    noise = ndimage.zoom(noise, (box_h / noise.shape[0], box_w / noise.shape[1]), order=1)[:box_h, :box_w]
    noise = noise / (np.abs(noise).max() + 1e-6) * 0.2
    t = np.clip(dist / R + noise, 0, 1)
    soft = t * t * (3 - 2 * t)
    soft = ndimage.gaussian_filter(soft, R / 8)
    paint = full / 255.0
    paint = 1 - soft[..., None] * (1 - paint)  # fade toward paper at the outline
    bg = np.array(hex_rgb(CARD_BG), np.float32)
    out = bg[None, None, :] * paint
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), eff_dpi


def to_reader(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    return ImageReader(buf)


def wordmark(card, x, baseline, size, color, bird_color, eye, anchor="left"):
    """'Kvitter' with a small bird instead of the dot on the i."""
    word = "Kvıtter"
    tw = pdfmetrics.stringWidth(word, "MX", size) / mm
    if anchor == "center":
        x -= tw / 2
    card.text(word, x, baseline, "MX", size, color)
    em = size * 0.3528  # mm
    ix = x + pdfmetrics.stringWidth("Kv", "MX", size) / mm
    iw = pdfmetrics.stringWidth("ı", "MX", size) / mm
    bsize = em * 0.62  # bird mark box (content ~75% of it)
    bx = ix + iw / 2 - bsize * 0.55
    by = baseline - em * 0.74 - bsize * 0.55
    card.bird_mark(bx, by, bsize, bird_color, eye)


def clip_card(card, bl, br, bt, bb):
    c = card.c
    p = c.beginPath()
    p.rect(card.X(-bl), card.Y(card.h + bb), (card.w + bl + br) * mm, (card.h + bt + bb) * mm)
    c.clipPath(p, stroke=0, fill=0)


def draw_front(card, bird, bl, br, bt, bb):
    c, w, h = card.c, card.w, card.h
    c.saveState()
    clip_card(card, bl, br, bt, bb)
    card.rect(-bl, -bt, w + bl + br, h + bt + bb, CARD_BG)
    c.restoreState()
    pic_top, pic_bottom = 3, h - 28.5
    im, dpi = picture(os.path.join(IMG_DIR, bird["img"]), w - 6, pic_bottom - pic_top,
                      seed=sum(map(ord, bird["name"])))
    c.drawImage(to_reader(im), card.X(3), card.Y(pic_bottom), (w - 6) * mm, (pic_bottom - pic_top) * mm)

    left, right = 4, w - 4
    size = 14
    while pdfmetrics.stringWidth(bird["name"], "MX", size) > (right - left) * mm and size > 9:
        size -= 0.25
    card.text(bird["name"], left, h - 23, "MX", size, INK)
    card.text(bird["latin"], left, h - 18.5, "MR", 8, INK, slant=12)
    c.setStrokeColor(RULE); c.setLineWidth(0.5)
    c.line(card.X(left), card.Y(h - 15), card.X(right), card.Y(h - 15))
    card.text("Vingspann", left, h - 10, "MB", 7, INK)
    card.text(f"{int(bird['avg'])} cm", right, h - 10, "MX", 12, TEAL, "right")
    card.text(f"{cm(bird['lo'])}–{cm(bird['hi'])} cm", right, h - 6, "MR", 6, GREY, "right")
    wordmark(card, left, h - 5, 8, TEAL, TEAL, CARD_BG)
    return dpi


def draw_back(card, code, bl, br, bt, bb):
    c, w, h = card.c, card.w, card.h
    c.saveState()
    clip_card(card, bl, br, bt, bb)
    card.rect(-bl, -bt, w + bl + br, h + bt + bb, BACK_BG)
    c.restoreState()
    wordmark(card, w / 2, 16, 20, INK, TEAL, BACK_BG, anchor="center")
    # QR: 1 mm modules + 4-module quiet zone on a white rounded square
    qr = segno.make(f"kvitter://kort/{code}", error="m", micro=False)
    mat = qr.matrix
    n = len(mat)
    mod = 1.0
    box = (n + 8) * mod
    bx, by = (w - box) / 2, h / 2 - box / 2
    card.rect(bx, by, box, box, "#ffffff", r=2.5)
    p = c.beginPath()
    for r, row in enumerate(mat):
        for col, v in enumerate(row):
            if v:
                x, y = bx + (col + 4) * mod, by + (r + 4) * mod
                p.rect(card.X(x), card.Y(y + mod), mod * mm, mod * mm)
    c.setFillColor("#000000")
    c.drawPath(p, stroke=0, fill=1)
    card.text("Skanna och lyssna", w / 2, by + box + 6, "MB", 8, INK, "center")
    return qr.version


def crop_marks(c, xs, ys, top, bottom, left, right):
    """Cut lines running the full width and height of the page, for scissors."""
    c.setStrokeColor("#8f8a7e"); c.setLineWidth(0.3)
    for x in xs:
        c.line(x * mm, 0, x * mm, PAGE_H * mm)
    for y in ys:
        Yp = (PAGE_H - y) * mm
        c.line(0, Yp, PAGE_W * mm, Yp)


BACK_BLEED = 6  # extra bleed on the backs' outer edges, so a duplex shift never shows white


def print_note(pdf):
    pdf.saveState()
    pdf.setFont("MR", 6.5)
    pdf.setFillColor("#8a8478")
    pdf.drawCentredString(PAGE_W / 2 * mm, (PAGE_H - 6) * mm,
                          "Skriv ut i faktisk storlek (100 %, inte \u201canpassa till sida\u201d), "
                          "dubbelsidigt, v\u00e4nd l\u00e4ngs l\u00e5ngsidan. Klipp fr\u00e5n framsidan.")
    pdf.restoreState()


def make_pdf(kind, birds, codes, out, back_offset=(0.0, 0.0)):
    """Fronts on odd pages, backs on even pages (columns mirrored for a long-edge flip).
    The grid is centred on the page, so front and back line up exactly when printed
    at 100 %. Cut lines go on the fronts only. back_offset (dx, dy in mm, right and
    down as seen on the back) moves the back page to cancel a printer's duplex shift:
    measure it with make_duplex_test.py."""
    s = SIZES[kind]
    w, h, gap = s["w"], s["h"], s["gap"]
    grid_w, grid_h = 3 * w + 2 * gap, 3 * h + 2 * gap
    lt, tt = (PAGE_W - grid_w) / 2, (PAGE_H - grid_h) / 2  # trim area top-left
    xs = sorted({lt + c * (w + gap) for c in range(3)} | {lt + c * (w + gap) + w for c in range(3)})
    ys = sorted({tt + r * (h + gap) for r in range(3)} | {tt + r * (h + gap) + h for r in range(3)})
    pdf = canvas.Canvas(out, pagesize=(PAGE_W * mm, PAGE_H * mm))
    pdf.setTitle(f"Kvitter prototype, {kind} {w} x {h} mm")
    report = []
    pages = [birds[i:i + 9] for i in range(0, len(birds), 9)]
    for sheet in pages:
        for side in ("front", "back"):
            if side == "back":
                pdf.saveState()
                pdf.translate(back_offset[0] * mm, -back_offset[1] * mm)
            for i, bird in enumerate(sheet):
                r, col = divmod(i, 3)
                if side == "back":
                    col = 2 - col
                x0, y0 = lt + col * (w + gap), tt + r * (h + gap)
                card = Card(pdf, x0, y0, w, h)
                inner = BLEED if gap else 0
                outer = BLEED if side == "front" else BACK_BLEED
                bl = outer if col == 0 else inner
                br = outer if col == 2 else inner
                bt = outer if r == 0 else inner
                bb = outer if r == 2 else inner
                if side == "front":
                    dpi = draw_front(card, bird, bl, br, bt, bb)
                    report.append((bird["name"], round(dpi)))
                else:
                    draw_back(card, codes[bird["name"]], bl, br, bt, bb)
            if side == "front":
                crop_marks(pdf, xs, ys, tt, PAGE_H - tt - grid_h + 0, lt, lt + grid_w)
                print_note(pdf)
            else:
                pdf.restoreState()
            pdf.showPage()
    pdf.save()
    return report


if __name__ == "__main__":
    kind = sys.argv[1] if len(sys.argv) > 1 else "bridge"
    birds = load_birds()
    codes = load_codes(birds)
    if "--all" not in sys.argv:
        byname = {b["name"]: b for b in birds}
        birds = [byname[n] for n in TEST_BIRDS]
    s = SIZES[kind]
    out = os.path.join(HERE, f"kvitter_prototype_{kind}_{s['w']}x{s['h']}_A4.pdf")
    for name, dpi in make_pdf(kind, birds, codes, out):
        print(f"{name:20s} source {dpi} dpi")
    print("wrote", out)
