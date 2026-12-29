"""Frosted glass. Slint has no backdrop blur, so we pre-blur with Pillow.

* every wallpaper gets a blurred twin; glass tiles show the part behind them
* when a panel opens, a blurred picture of the home screen is composed for it
"""
import atexit
import shutil
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from .geometry import W, H

WALL_W = 480                      # wider than the screen, for parallax
GRADIENTS = [["#56616b", "#1c2125", "#0a0a0b"], ["#9a7654", "#2e221a", "#0b0a0a"]]


class Frost:
    def __init__(self, assets: Path):
        self.assets = assets
        self.dir = Path(tempfile.mkdtemp(prefix="koko-frost-"))
        atexit.register(shutil.rmtree, self.dir, True)
        self.cache = {}
        self.count = 0

    def wallpaper(self, index):
        """(sharp path, blurred path). Index 0 is assets/wallpaper.jpg."""
        if index not in self.cache:
            if index == 0:
                source = Image.open(self.assets / "wallpaper.jpg").convert("RGB")
            else:
                source = Image.new("RGB", (1, 3))
                for y, colour in enumerate(GRADIENTS[index - 1]):
                    source.putpixel((0, y), tuple(bytes.fromhex(colour[1:])))
                source = source.resize((WALL_W, H), Image.BILINEAR)
            sharp = ImageOps.fit(source, (WALL_W * 2, H * 2))
            soft = sharp.resize((WALL_W, H)).filter(ImageFilter.GaussianBlur(16))
            soft = ImageEnhance.Brightness(soft).enhance(1.12)
            paths = self.dir / f"wall{index}.jpg", self.dir / f"wall{index}-soft.jpg"
            sharp.save(paths[0], quality=90)
            soft.save(paths[1], quality=90)
            self.cache[index] = paths
        return self.cache[index]

    def backdrop(self, view):
        """A blurred, dimmed snapshot of the home screen (half resolution)."""
        sharp, _ = self.wallpaper(view["wallpaper"])
        left = int(-view["shift"])
        base = Image.open(sharp).resize((WALL_W // 2, H // 2)).crop((left // 2, 0, left // 2 + W // 2, H // 2))
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        for tile in view["icons"]:
            x = tile["x"] + (0 if tile["fixed"] else tile["page"] * W - view["scroll"])
            if tile["hidden"] or not -W < x < W:
                continue
            box = [x / 2, tile["y"] / 2, (x + tile["w"]) / 2, (tile["y"] + tile["h"]) / 2]
            radius = (box[2] - box[0]) * (0.5 if tile["kind"] in ("circle", "folder") else 0.25)
            draw.rounded_rectangle(box, radius=radius, fill=(70, 72, 78, 170))
            cx, cy, r = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, min(box[2] - box[0], box[3] - box[1]) * 0.24
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 150))
        base = Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")
        base = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(9))).enhance(0.82)
        self.count += 1
        path = self.dir / f"back{self.count}.jpg"
        base.save(path, quality=85)
        (self.dir / f"back{self.count - 4}.jpg").unlink(missing_ok=True)
        return path
