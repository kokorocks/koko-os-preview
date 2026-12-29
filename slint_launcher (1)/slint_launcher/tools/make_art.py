"""Regenerates the placeholder wallpaper and art tile (needs: pip install pillow numpy).

The app does not need this to run. To use your own pictures, just replace
assets/wallpaper.jpg (780 x 1600) or assets/art.png (square).
"""
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets"
W, H = 780, 1600


def noise(w, h, scale, rng):
    small = rng.random((max(2, h // scale), max(2, w // scale))) * 255
    big = Image.fromarray(small.astype("uint8")).resize((w, h), Image.BICUBIC)
    return np.asarray(big, dtype=float) / 255


def pine(draw, x, top, height, spread, shade):
    draw.line([(x, top), (x, top + height)], fill=shade, width=max(2, int(spread / 28)))
    y = top + 4
    while y < top + height:
        reach = 4 + spread * ((y - top) / height) ** 0.85
        for side in (-1, 1):
            tip = x + side * reach * random.uniform(0.55, 1.1)
            droop = reach * random.uniform(0.18, 0.42)
            draw.polygon([(x, y - 5), (tip, y + droop), (x, y + 9)], fill=shade)
            for k in range(3, int(reach / 7)):
                nx = x + side * k * 7
                ny = y + droop * (k * 7 / reach)
                draw.line([(nx, ny), (nx + side * 7, ny + random.uniform(6, 15))], fill=shade, width=2)
        y += random.uniform(9, 15)


def forest():
    random.seed(11)
    rng = np.random.default_rng(11)
    ys = np.linspace(0, 1, H)
    sky = np.interp(ys, [0, 0.2, 0.42, 0.6, 1], [178, 138, 70, 22, 12])
    img = np.repeat(sky[:, None], W, axis=1)
    fade = np.interp(ys, [0, 0.3, 0.55, 1], [1, 0.8, 0.1, 0])[:, None]
    img += (noise(W, H, 190, rng) - 0.5) * 72 * fade + (noise(W, H, 60, rng) - 0.5) * 22 * fade
    canvas = Image.fromarray(np.clip(img, 0, 255).astype("uint8"))

    def layer(trees, shade, blur, alpha):
        mask = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(mask)
        for x, top, height, spread in trees:
            pine(d, x, top, height, spread, 255)
        mask = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha))
        canvas.paste(Image.new("L", (W, H), shade), (0, 0), mask)

    layer([(x, random.randint(400, 620), 620, random.randint(60, 100)) for x in range(20, 800, 95)], 62, 6, 0.55)
    layer([(670, 330, 800, 130), (120, 560, 600, 110), (760, 520, 700, 120)], 40, 3, 0.75)
    layer([(455, 310, 1000, 190)], 19, 0.8, 1.0)
    layer([(x + random.randint(-25, 25), random.randint(690, 880), 700, random.randint(90, 140))
           for x in range(0, 820, 82)], 17, 1.2, 0.97)
    # mist, then fade the lower half to near black
    out = np.asarray(canvas, dtype=float)
    mist = np.exp(-((ys - 0.40) / 0.09) ** 2)[:, None]
    out += noise(W, H, 150, rng) * mist * 34
    dark = np.interp(ys, [0, 0.5, 0.72, 1], [0, 0, 0.62, 0.8])[:, None]
    out = out * (1 - dark) + 11 * dark + (rng.random((H, W)) - 0.5) * 5
    Image.fromarray(np.clip(out, 0, 255).astype("uint8")).convert("RGB").save(OUT / "wallpaper.jpg", quality=88)


def art():
    random.seed(5)
    S = 600
    img = Image.new("L", (S, S), 218)
    d = ImageDraw.Draw(img)
    for i in range(70):                                   # tapering brush strokes
        x = 40 + i * 8 + random.randint(-12, 12)
        crest = 250 - 190 * np.exp(-((x - 270) / 170) ** 2) + random.randint(-35, 55)
        length = random.randint(170, 520)
        width = random.randint(5, 19)
        d.polygon([(x, crest), (x + length * 0.42 - width, crest + length * 0.6),
                   (x + length * 0.62, crest + length), (x + length * 0.42 + width, crest + length * 0.6)], fill=8)
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(1.4)), dtype=float)
    a = a + np.sin(np.arange(S) / 22 * 2 * np.pi)[None, :] * 15      # fluted-glass ribs
    rgb = Image.fromarray(np.clip(a, 0, 255).astype("uint8")).convert("RGBA")
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=128, fill=255)
    rgb.putalpha(mask)
    rgb.save(OUT / "art.png")


if __name__ == "__main__":
    forest()
    art()
