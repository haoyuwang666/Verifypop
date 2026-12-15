"""The VerifyPop envelope icon, drawn in code so no image files are needed."""
from __future__ import annotations

from pathlib import Path

ICO_PATH = Path(__file__).resolve().parent.parent / "VerifyPop.ico"


def make_image(size: int = 64):
    from PIL import Image, ImageDraw

    s = size / 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((4 * s, 12 * s, 60 * s, 52 * s), radius=8 * s, fill=(76, 141, 255))
    d.line((8 * s, 18 * s, 32 * s, 36 * s, 56 * s, 18 * s), fill="white", width=max(1, round(4 * s)))
    d.ellipse((40 * s, 34 * s, 62 * s, 56 * s), fill=(62, 207, 142))
    return img


def write_ico(path: Path = ICO_PATH) -> Path:
    make_image(256).save(path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
    return path
