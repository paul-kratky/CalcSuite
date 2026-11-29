"""Readable pictures: text and diagrams kept legible on a calculator's small screen.

A screenshot of code or a formula sheet squeezed onto 265 x 165 (the TI-84 Plus CE's Pic) or
318 x 212 (the TI-Nspire CX II) turns its letters into 2-pixel smudges. So, for a picture with
text or a diagram in it, this module:

- tells it from a photo: a plain background and a few colours of ink (looks_like_text)
- measures its letters: the typical height of the small ink shapes (Analysis.letter)
- scales it so the letters come out LETTER_PX calculator pixels tall, and cuts it into as
  many screens as that takes, across and down, between lines of text where it can (make)
- turns each screen into the calculator's colours the way text wants (text_indices): greys
  without dithering keep letters' soft edges and lose the coloured specks a Windows
  screenshot's ClearType edges otherwise become
- writes the viewers: a TI-Basic program that flips the 84's Pics with the arrow keys
  (viewer_84) and one TI-Nspire Python program holding every page (nspire_pages_program)

Everything works on picture_formats.Img and plain lists: no Tk, no Windows. The self-test
calls each function directly; picture_window.convert puts them together.
"""

import picture_formats as pf

ANALYSE_MAX = 1000     # The analysis copy's longest side (the measuring doesn't need more)
INK_TOL = 48           # How far from the background a pixel must be to count as ink
LETTER_PX = 8          # The letter height wanted on the calculator (median shape height, which
                       # sits between a lower-case letter's and a capital's): 8 reads on both
                       # the 84's and the Nspire's screens; fewer pixels and letters run together
MIN_LETTERS = 12       # Fewer letter-sized shapes than this: no text to measure
NSPIRE_MOST_PAGES = 12 # More pages: the program gets too slow to open on the handheld
MAX_ENLARGE = 1.5      # Tiny source letters are enlarged at most this much (no detail to gain)
ONE_COLUMN = 0.8       # Letters may shrink to this share of LETTER_PX to keep one column of
                       # screens (a page cut down the middle splits every line of text)
LETTER_PX_SMALL = 5.5  # "Smaller text, fewer screens": still readable, closer up

# The text looks, by the Dots setting's key
TEXT, TEXT_COLOUR, BW = "text", "textcolour", "bw"
TEXT_MODES = (TEXT, TEXT_COLOUR, BW)

# The TI-Nspire's palettes for text (the 84 uses its own 15 colours): six greys, plus the
# 84's strong colours for "keep colours" (the same names on both calculators' screens)
NSPIRE_GREYS = ((255, 255, 255), (214, 214, 214), (168, 168, 168), (120, 120, 120), (66, 66, 66), (0, 0, 0))
NSPIRE_COLOURS = NSPIRE_GREYS + ((0, 0, 255), (255, 0, 0), (0, 158, 0), (255, 0, 255), (255, 142, 32),
                                 (0, 0, 134), (0, 146, 255), (182, 32, 0))
MONO_BW = ((255, 255, 255), (0, 0, 0))


# ---- Looking at the picture ----

def lum(r, g, b):
    """Brightness 0..255 (Rec. 601, as picture_formats.grey)"""
    return (299 * r + 587 * g + 114 * b + 500) // 1000


def background(img):
    """The background colour: the commonest colour round the picture's edge (colours within
    8 of each other counted together), as the average of the pixels that had it"""
    w, h, p = img.w, img.h, img.px
    counts, sums = {}, {}
    step = max(1, (w + h) // 400)

    def add(x, y):
        i = 3 * (y * w + x)
        r, g, b = p[i], p[i + 1], p[i + 2]
        k = (r >> 3, g >> 3, b >> 3)
        counts[k] = counts.get(k, 0) + 1
        s = sums.setdefault(k, [0, 0, 0])
        s[0] += r
        s[1] += g
        s[2] += b
    for x in range(0, w, step):
        add(x, 0)
        add(x, h - 1)
    for y in range(0, h, step):
        add(0, y)
        add(w - 1, y)
    k = max(counts, key=counts.get)
    n = counts[k]
    return tuple((v + n // 2) // n for v in sums[k])


def ink_mask(img, bg, tol=INK_TOL):
    """A bytearray, 1 where the pixel is more than tol from bg in any channel. Each channel is
    looked up with bytes.translate and the three ORed as big integers: fast in pure Python."""
    n = img.w * img.h
    planes = []
    for c in range(3):
        table = bytes(1 if abs(v - bg[c]) > tol else 0 for v in range(256))
        planes.append(int.from_bytes(bytes(img.px[c::3]).translate(table), "big"))
    return bytearray((planes[0] | planes[1] | planes[2]).to_bytes(n, "big"))


def ink_box(mask, w, h):
    """(x0, y0, x1, y1) round the ink (x1, y1 exclusive), or None for a blank picture"""
    rows = [y for y in range(h) if mask.find(1, y * w, (y + 1) * w) >= 0]
    if not rows:
        return None
    acc = 0
    for y in range(rows[0], rows[-1] + 1):
        acc |= int.from_bytes(mask[y * w:(y + 1) * w], "big")
    cols = acc.to_bytes(w, "big")
    x0 = cols.find(1)
    x1 = cols.rfind(1) + 1
    return x0, rows[0], x1, rows[-1] + 1


def shapes(mask, w, h, most=20000):
    """The ink's connected shapes (8 neighbours) as (width, height) of each one's box: a
    letter is a shape (or two: i, j), a wire or a box outline a big one. Stops after `most`."""
    seen = bytearray(mask)  # 1: ink not yet visited
    out = []
    i = seen.find(1)
    while i >= 0 and len(out) < most:
        seen[i] = 0
        stack = [i]
        x0 = x1 = i % w
        y0 = y1 = i // w
        while stack:
            k = stack.pop()
            y, x = divmod(k, w)
            if x < x0:
                x0 = x
            elif x > x1:
                x1 = x
            if y < y0:
                y0 = y
            elif y > y1:
                y1 = y
            for dy in (-1, 0, 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    continue
                base = yy * w
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if 0 <= xx < w and seen[base + xx]:
                        seen[base + xx] = 0
                        stack.append(base + xx)
        out.append((x1 - x0 + 1, y1 - y0 + 1))
        i = seen.find(1, i + 1)
    return out


def letter_height(found, h):
    """The typical letter height (pixels) among the shapes, or None when there aren't enough
    letter-like ones: 3 pixels or taller, not a long line (wires, rules, underlines, a
    table's borders) and not a big shape (a box, a photo's blob)"""
    tall = max(6, h // 5)
    hs = sorted(bh for bw, bh in found
                if 3 <= bh <= tall and bw <= 2.5 * bh and not (bh > 4 * bw and bh > 24))
    if len(hs) < MIN_LETTERS:
        return None
    return float(hs[len(hs) // 2])


def colour_spread(img, mask):
    """How many 16-step colour boxes (16 x 16 x 16) it takes to cover 90% of the ink: text and
    diagrams (a few inks with soft edges) need few, a photo hundreds"""
    counts = {}
    p = img.px
    n = 0
    i = mask.find(1)
    while i >= 0:
        k = ((p[3 * i] >> 4) << 8) | ((p[3 * i + 1] >> 4) << 4) | (p[3 * i + 2] >> 4)
        counts[k] = counts.get(k, 0) + 1
        n += 1
        i = mask.find(1, i + 1)
    if not n:
        return 0
    run, boxes = 0, 0
    for c in sorted(counts.values(), reverse=True):
        run += c
        boxes += 1
        if run >= 0.9 * n:
            break
    return boxes


class Analysis(object):
    """What a picture is: text (or a diagram) or not, its background, where its ink is, its
    letters' height; in the source's own pixels"""

    def __init__(self, text, bg, box, letter, why):
        self.text, self.bg, self.box, self.letter, self.why = text, bg, box, letter, why


def analyse_img(img, k=1.0):
    """An Analysis of img, which is the source at k times its size (box and letter are given
    back in the source's pixels)"""
    bg = background(img)
    mask = ink_mask(img, bg)
    box = ink_box(mask, img.w, img.h)
    if box is None:
        return Analysis(False, bg, None, None, "blank")
    ink = mask.count(1) / float(len(mask))
    src_box = tuple(v / k for v in box)
    if ink > 0.5:
        return Analysis(False, bg, src_box, None, "no plain background")
    spread = colour_spread(img, mask)
    if spread > 160:
        return Analysis(False, bg, src_box, None, "a photo (%d colour boxes)" % spread)
    letter = letter_height(shapes(mask, img.w, img.h), img.h)
    if letter is None:
        return Analysis(False, bg, src_box, None, "no letters found")
    return Analysis(True, bg, src_box, letter / k, "text")


def analyse(source):
    """analyse_img on a copy of the source at most ANALYSE_MAX on a side, kept on the source
    (the measuring runs once per picture, not once per setting changed)"""
    cache = source.cache.setdefault("pages", {})
    if "analysis" not in cache:
        k = min(1.0, ANALYSE_MAX / float(max(source.w, source.h)))
        aw, ah = max(1, int(round(source.w * k))), max(1, int(round(source.h * k)))
        img = source.render(aw, ah, pf.STRETCH, (255, 255, 255))
        cache["analysis"] = analyse_img(img, aw / float(source.w))
    return cache["analysis"]


# ---- Cutting into screens ----

def ink_counts(mask, w, h, across):
    """How many ink pixels each row (across=False) or column (across=True) has"""
    if not across:
        return [mask.count(1, y * w, (y + 1) * w) for y in range(h)]
    return [mask[x::w].count(1) for x in range(w)]


def cut_spans(counts, size, overlap=0):
    """Cut len(counts) lines (each its ink count) into spans of at most `size`. Each cut goes
    at the last blank line in the span's second half (between lines of text), else at the
    line with the least ink in its last quarter (the gap between two letters, rarely through
    one), so spans stay nearly full. A cut that isn't on a blank line has the next span start
    `overlap` lines earlier: a word cut at one page's edge is whole on the next. Blank lines
    at a span's start are skipped. [(start, end)], end exclusive."""
    overlap = max(0, min(int(overlap), size // 4))
    n = len(counts)
    out, start = [], 0
    while start < n:
        while start < n and not counts[start]:
            start += 1
        if start >= n:
            break
        end = min(n, start + size)
        nxt = end
        if end < n:
            blank = [k for k in range(start + size // 2, end + 1) if not counts[k]]
            if blank:
                end = nxt = blank[-1]  # The page ends just before a blank line
            else:
                end = min(range(start + 3 * size // 4, end + 1), key=lambda k: (counts[k], -k))
                nxt = end - overlap
        out.append((start, end))
        start = nxt
    return out


def crop_img(img, x0, y0, x1, y1):
    rows = [bytes(img.px[3 * (y * img.w + x0):3 * (y * img.w + x1)]) for y in range(y0, y1)]
    return pf.Img(x1 - x0, y1 - y0, b"".join(rows))


def place(piece, sw, sh, bg, centre_x, centre_y):
    """piece on an sw x sh screen of colour bg: top left, or centred along an axis"""
    out = pf.Img(sw, sh, fill=bg)
    x = (sw - piece.w) // 2 if centre_x else 0
    y = (sh - piece.h) // 2 if centre_y else 0
    for r in range(piece.h):
        o = 3 * ((y + r) * sw + x)
        out.px[o:o + 3 * piece.w] = piece.px[3 * r * piece.w:3 * (r + 1) * piece.w]
    return out


class Pages(object):
    """A picture cut into screens: imgs (each sw x sh, in reading order), where each came from
    in the grid (col, row), the grid's size, the scale used, the letter height it gives, and
    whether it had to be made smaller than LETTER_PX to fit `most` screens"""

    def __init__(self, imgs, where, cols, rows, scale, letter_px, squeezed, bg):
        self.imgs, self.where, self.cols, self.rows = imgs, where, cols, rows
        self.scale, self.letter_px, self.squeezed, self.bg = scale, letter_px, squeezed, bg
        self.tail = 1.0  # How full the last row of screens is (make() tries to save a thin one)


def make(source, sw, sh, most, letter_px=LETTER_PX):
    """The source as readable screens (a Pages), or None when it isn't text or a diagram
    (then one screen as before). Trims the empty margin, scales so letters come out
    letter_px tall (never more than MAX_ENLARGE x), cuts between lines; more than `most`
    screens: smaller until it fits."""
    a = analyse(source)
    if not a.text:
        return None
    x0, y0, x1, y1 = a.box
    pad = max(2.0, a.letter * 0.6)
    x0, y0 = max(0.0, x0 - pad), max(0.0, y0 - pad)
    x1, y1 = min(float(source.w), x1 + pad), min(float(source.h), y1 + pad)
    bw, bh = x1 - x0, y1 - y0
    crop = (x0, y0, bw, bh)
    fit = min(sw / bw, sh / bh)            # All of it on one screen
    need = min(MAX_ENLARGE, letter_px / a.letter)
    if bw * need > sw and sw / bw >= ONE_COLUMN * need:
        need = sw / bw  # A little smaller beats cutting every line in two: one column of screens
    def cut(scale, squeezed):
        """The Pages at this scale"""
        if scale <= fit:                    # It fits one screen at a readable size: fill it
            tw, th = max(1, int(round(bw * fit))), max(1, int(round(bh * fit)))
            img = source.render(tw, th, pf.STRETCH, a.bg, crop)
            screen = place(img, sw, sh, a.bg, True, True)
            return Pages([screen], [(0, 0)], 1, 1, fit, a.letter * fit, squeezed, a.bg)
        tw, th = max(1, int(round(bw * scale))), max(1, int(round(bh * scale)))
        big = source.render(tw, th, pf.STRETCH, a.bg, crop)
        mask = ink_mask(big, a.bg)
        lap = int(round(2.5 * a.letter * scale))  # About two letters
        xs = cut_spans(ink_counts(mask, tw, th, True), sw, lap)
        ys = cut_spans(ink_counts(mask, tw, th, False), sh, lap)
        imgs, where = [], []
        for r, (ya, yb) in enumerate(ys):
            for c, (xa, xb) in enumerate(xs):
                if mask_blank(mask, tw, xa, ya, xb, yb):
                    continue  # Nothing on this part of the grid: no screen for it
                imgs.append(place(crop_img(big, xa, ya, xb, yb), sw, sh, a.bg, len(xs) == 1, len(ys) == 1))
                where.append((c, r))
        pages = Pages(imgs, where, len(xs), len(ys), scale, a.letter * scale, squeezed, a.bg)
        pages.tail = (ys[-1][1] - ys[-1][0]) / float(sh) if len(ys) > 1 else 1.0
        return pages

    scale, squeezed = need, False
    pages = cut(scale, squeezed)
    while len(pages.imgs) > most:           # Too many: smaller until they fit
        squeezed = True
        scale *= max(0.5, min(0.92, (most / float(len(pages.imgs))) ** 0.5))
        pages = cut(scale, squeezed)
    if len(pages.imgs) > 1 and getattr(pages, "tail", 1.0) < 0.3:
        # The last row of screens is nearly empty: 8% smaller letters may save it
        fewer = cut(scale * 0.92, squeezed)
        if len(fewer.imgs) < len(pages.imgs):
            pages = fewer
    return pages


def mask_blank(mask, w, x0, y0, x1, y1):
    for y in range(y0, y1):
        row = mask[y * w + x0:y * w + x1]
        if 1 in row:
            return False
    return True


# ---- Text colours ----

def push(img, bg, k=1.35):
    """Each pixel moved k times further from the background's brightness (faint strokes and
    thin letters get darker on a light background, lighter on a dark one), as an Img"""
    bl = lum(*bg)
    lut = bytes(max(0, min(255, int(round(bl + (v - bl) * k)))) for v in range(256))
    return pf.Img(img.w, img.h, bytes(img.px).translate(lut))


def _greys(palette):
    return [i for i, c in enumerate(palette) if max(c) - min(c) <= 16]


def otsu(levels):
    """The brightness that best splits a histogram (256 counts) in two"""
    total = sum(levels)
    sum_all = sum(i * n for i, n in enumerate(levels))
    wb = sb = 0
    best, at = -1.0, 128
    for t in range(256):
        wb += levels[t]
        if not wb or wb == total:
            continue
        sb += t * levels[t]
        mb, mf = sb / float(wb), (sum_all - sb) / float(total - wb)
        v = wb * (total - wb) * (mb - mf) ** 2
        if v > best:
            best, at = v, t
    return at


def text_indices(img, palette, mode, bg):
    """img -> [palette index] for text: TEXT the palette's greys by brightness (pushed from
    the background), no dither; TEXT_COLOUR the same but strongly coloured ink keeps the
    nearest strong colour; BW two colours split at the picture's own threshold, nudged so
    thin strokes stay ink"""
    w, h, p = img.w, img.h, img.px
    n = w * h
    bl = lum(*bg)
    if mode == BW:
        ls = [lum(p[3 * i], p[3 * i + 1], p[3 * i + 2]) for i in range(n)]
        hist = [0] * 256
        for v in ls:
            hist[v] += 1
        t = otsu(hist)
        t = int(round(t + (bl - t) * 0.25))  # Leaning towards the background: thin strokes stay
        near = pf.Nearest(palette)
        light, dark = near(255, 255, 255), near(0, 0, 0)
        back, ink = (light, dark) if bl >= 128 else (dark, light)
        if bl >= 128:
            return [back if v > t else ink for v in ls]
        return [back if v < t else ink for v in ls]
    greys = _greys(palette) or list(range(len(palette)))
    gnear = pf.Nearest([palette[i] for i in greys])
    by_lum = [greys[gnear(v, v, v)] for v in range(256)]
    pushed = push(img, bg).px
    strong = [i for i in range(len(palette)) if i not in greys]
    cnear = pf.Nearest([palette[i] for i in strong]) if strong else None
    out = [0] * n
    for i in range(n):
        r, g, b = p[3 * i], p[3 * i + 1], p[3 * i + 2]
        if mode == TEXT_COLOUR and cnear is not None and max(r, g, b) - min(r, g, b) > 70 \
                and max(abs(r - bg[0]), abs(g - bg[1]), abs(b - bg[2])) > 90:
            out[i] = strong[cnear(r, g, b)]
        else:
            out[i] = by_lum[lum(pushed[3 * i], pushed[3 * i + 1], pushed[3 * i + 2])]
    return out


def text_rgb(img, mode, bg):
    """For pictures in full colour (the 84's Image): TEXT greys, TEXT_COLOUR the colours
    pushed from the background, BW two colours; as an Img (to_565 without dithering next)"""
    if mode == BW:
        idx = text_indices(img, MONO_BW, BW, bg)
        return pf.paint(img.w, img.h, idx, MONO_BW)
    out = push(img, bg)
    return pf.grey(out) if mode == TEXT else out


# ---- The viewers ----

PIC_ORDER = (1, 2, 3, 4, 5, 6, 7, 8, 9, 0)   # The 84's Pic slots in its own menu order
VIEWER_84 = "PAGES"


def pic_numbers(first, n):
    """n Pic numbers from Pic`first` on, in the menu's order (Pic9 is followed by Pic0)"""
    i = PIC_ORDER.index(first)
    return list(PIC_ORDER[i:i + n])


def pics_free_from(first):
    return len(PIC_ORDER) - PIC_ORDER.index(first)


def viewer_84(nums):
    """TI-Basic for the TI-84 Plus CE: shows Pic nums[0], the arrow keys (and enter) move to
    the next or previous page, clear ends and clears the graph screen. Each page fills the
    whole graph screen, so no ClrDraw between them (no flicker). Uses the variables P and K."""
    n = len(nums)
    lines = ["ClrDraw", "1->P", "0->K", "Repeat K=45"]
    for k, num in enumerate(nums, 1):
        lines.append("If P=%d:RecallPic %d" % (k, num))
    lines += ["Repeat K=24 or K=25 or K=26 or K=34 or K=105 or K=45",
              "getKey->K",
              "End",
              "P+(K=26 or K=34 or K=105)-(K=24 or K=25)->P",
              "max(1,min(%d,P))->P" % n,
              "End",
              "ClrDraw"]
    return "\n".join(lines) + "\n"


_NSPIRE_PAGES = '''# %(name)s: %(count)d pages made by CalcSuite (%(w)d x %(h)d pixels each)
# Run it: ctrl+R. The arrow keys (and enter) turn the pages; esc ends.
from ti_draw import *
from ti_system import get_key

W = %(w)d
H = %(h)d
N = %(n)d
R = %(r)d
P = (%(pal)s)
BG = (%(bgs)s)
PAGES = (
%(pages)s
)


def v(c):
    k = ord(c) - 35
    if k > 57:
        k -= 1
    return k


def draw(p):
    use_buffer()
    D = PAGES[p]
    bg = BG[p]
    c = P[bg]
    set_color(c[0], c[1], c[2])
    fill_rect(0, 0, 318, 212)
    cur = bg
    NR = N * R
    i = 0
    x = 0
    y = 0
    k = len(D)
    while i < k:
        s = v(D[i])
        if s < NR:
            col = s %% N
            run = s // N + 1
            i += 1
        else:
            col = v(D[i + 1])
            run = v(D[i + 2]) + R + 1
            i += 3
        if col != bg:
            if col != cur:
                c = P[col]
                set_color(c[0], c[1], c[2])
                cur = col
            fill_rect(x, y, run, 1)
        x += run
        if x >= W:
            x = 0
            y += 1
    if len(PAGES) > 1:
        set_color(120, 120, 120)
        draw_text(282, 208, "%%d/%%d" %% (p + 1, len(PAGES)))
    paint_buffer()


p = 0
while True:
    draw(p)
    key = get_key(1)
    if key in ("right", "down", "enter"):
        p = min(p + 1, len(PAGES) - 1)
    elif key in ("left", "up"):
        p = max(p - 1, 0)
    elif key == "esc" or len(PAGES) == 1:
        break
'''


def nspire_pages_program(pages, palette, name="zzpic"):
    """Several full screens (lists of palette indices, 318 x 212 each) -> one TI-Nspire
    Python program that shows them one at a time"""
    if not pf.NSPIRE_NAME.match(name or ""):
        raise ValueError("a program name is lower-case letters, digits and _, a letter first")
    w, h = pf.NSPIRE_W, pf.NSPIRE_H
    n = len(palette)
    blocks, bgs = [], []
    for idx in pages:
        if len(idx) != w * h:
            raise ValueError("a page is %d pixels, not %d" % (len(idx), w * h))
        counts = [0] * n
        for k in idx:
            counts[k] += 1
        bgs.append(counts.index(max(counts)))
        data = pf.encode_runs(idx, w, n)
        lines = ['"%s"' % data[i:i + 100] for i in range(0, len(data), 100)] or ['""']
        blocks.append("    (" + "\n     ".join(lines) + "),")
    pal = []
    for k in range(0, n, 6):
        pal.append(", ".join("(%d, %d, %d)" % tuple(c) for c in palette[k:k + 6]))
    return _NSPIRE_PAGES % dict(name=name, count=len(pages), w=w, h=h, n=n, r=(pf.B - 1) // n,
                                pal=",\n     ".join(pal) + ("," if n == 1 else ""),
                                bgs=", ".join(str(b) for b in bgs) + ("," if len(bgs) == 1 else ""),
                                pages="\n".join(blocks))
