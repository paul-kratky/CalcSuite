"""Draws the app icon into assets/ (python -I tools/make_icon.py; needs Pillow). Icon v2 (the owner's pick, 2026-11-28): the PC screen outline and the orange calculator, no tile.
Big sizes come from a 1024 px drawing; 16, 20, 24 and 32 px are laid out by hand on whole pixels
so they stay sharp. Writes assets/app.ico (16 to 256 px) and assets/app.png (256 px)."""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "assets")
ORANGE = (255, 122, 61, 255)
GREY = (120, 128, 140, 255)
INK = (21, 24, 30, 255)


def big():
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 150, 700, 620), radius=70, outline=GREY, width=78)
    body = (420, 300, 980, 1000)
    d.rounded_rectangle((body[0] - 26, body[1] - 26, body[2] + 26, body[3] + 26), radius=130, fill=INK)
    d.rounded_rectangle(body, radius=110, fill=ORANGE)
    d.rounded_rectangle((510, 390, 890, 580), radius=34, fill=INK)
    for row in range(2):
        for col in range(3):
            cx, cy = 560 + col * 140, 720 + row * 150
            d.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), fill=INK)
    return im


# Small sizes on a pixel grid: (screen box x0,y0,x1,y1, screen line, body box, display box,
# key dots [(x, y, w, h)]). Boxes are inclusive pixel coordinates. The keys sit centred on the
# body, the same margin left and right (the first layout leaned left: the owner spotted it)
SMALL = {
    16: dict(screen=(0, 2, 10, 9), line=1, body=(7, 5, 15, 15), disp=(8, 6, 14, 8),
             keys=[(9, 11, 1, 1), (11, 11, 1, 1), (13, 11, 1, 1), (9, 13, 1, 1), (11, 13, 1, 1), (13, 13, 1, 1)]),
    20: dict(screen=(0, 3, 13, 12), line=2, body=(8, 6, 19, 19), disp=(10, 8, 17, 10),
             keys=[(9, 13, 2, 2), (13, 13, 2, 2), (17, 13, 2, 2), (9, 16, 2, 2), (13, 16, 2, 2), (17, 16, 2, 2)]),
    24: dict(screen=(1, 3, 16, 14), line=2, body=(10, 7, 23, 23), disp=(12, 9, 21, 12),
             keys=[(12, 16, 2, 2), (16, 16, 2, 2), (20, 16, 2, 2), (12, 20, 2, 2), (16, 20, 2, 2), (20, 20, 2, 2)]),
    32: dict(screen=(1, 4, 21, 19), line=3, body=(13, 9, 31, 31), disp=(16, 12, 28, 17),
             keys=[(16, 21, 3, 3), (21, 21, 3, 3), (26, 21, 3, 3), (16, 26, 3, 3), (21, 26, 3, 3), (26, 26, 3, 3)]),
}


def small(s):
    g = SMALL[s]
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    px = im.load()

    def fill(box, c):
        x0, y0, x1, y1 = box
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if 0 <= x < s and 0 <= y < s:
                    px[x, y] = c

    x0, y0, x1, y1 = g["screen"]
    t = g["line"]
    fill((x0, y0, x1, y0 + t - 1), GREY)
    fill((x0, y1 - t + 1, x1, y1), GREY)
    fill((x0, y0, x0 + t - 1, y1), GREY)
    fill((x1 - t + 1, y0, x1, y1), GREY)
    for c in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):  # Softened outer corners
        px[c] = (GREY[0], GREY[1], GREY[2], 110)
    bx0, by0, bx1, by1 = g["body"]
    fill((bx0 - 1, by0 - 1, bx1 + 1 if bx1 + 1 < s else bx1, by1), INK)  # The dark edge parting it from the screen
    fill(g["body"], ORANGE)
    for c in ((bx0, by0), (bx1, by0), (bx0, by1), (bx1, by1)):
        px[c] = (ORANGE[0], ORANGE[1], ORANGE[2], 120)
    fill(g["disp"], INK)
    for (x, y, w, h) in g["keys"]:
        fill((x, y, x + w - 1, y + h - 1), INK)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    b = big()
    images = {}
    for s in (256, 128, 64, 48, 40):
        images[s] = b.resize((s, s), Image.LANCZOS)
    for s in SMALL:
        images[s] = small(s)
    order = sorted(images, reverse=True)
    images[256].save(os.path.join(OUT, "app.png"))
    images[256].save(os.path.join(OUT, "app.ico"), sizes=[(s, s) for s in order],
                     append_images=[images[s] for s in order[1:]])
    # Preview: each small size at 1x and 8x, on dark and light
    prev = Image.new("RGBA", (8 * (16 + 20 + 24 + 32) + 60, 2 * (8 * 32 + 20)), (16, 18, 22, 255))
    d = ImageDraw.Draw(prev)
    d.rectangle((0, 8 * 32 + 20, prev.width, prev.height), fill=(240, 240, 240, 255))
    for row in range(2):
        x = 10
        for s in (16, 20, 24, 32):
            z = images[s].resize((s * 8, s * 8), Image.NEAREST)
            prev.alpha_composite(z, (x, row * (8 * 32 + 20) + 10))
            x += s * 8 + 12
    if len(sys.argv) > 1:  # A folder given: the preview too
        prev.save(os.path.join(OUT, "v2_small_preview.png"))
    print("ok")


main()
