"""Draws the dark and tinted app icons into appicons/. Needs Pillow; run once, the PNGs are
in the repo. Anki's come from appicons/AnkiIcon60x60@3x.png, Kioku's are drawn as its own icon is
(a pale card behind, a blue one in front, a white star).

    python3 tools/make_icons.py [appicons]
"""

from __future__ import annotations

import math
import os
import sys

from PIL import Image, ImageDraw

SIZES = {
    "40x40@2x": 80,
    "40x40@3x": 120,
    "60x60@2x": 120,
    "60x60@3x": 180,
    "76x76@2x~ipad": 152,
    "83.5x83.5@2x~ipad": 167,
}
BIG = 1440  # drawn at this size, then scaled down
TINT = (10, 132, 255)


def card(w: float, h: float, r: float, fill: tuple, star: tuple | None, angle: float) -> Image.Image:
    im = Image.new("RGBA", (BIG, BIG), fill[:3] + (0,))
    d = ImageDraw.Draw(im)
    c = BIG / 2
    d.rounded_rectangle((c - w / 2, c - h / 2, c + w / 2, c + h / 2), r, fill=fill)
    if star:
        # the star's points are rounded as in Kioku's icon: drawn small, then a round pen around it
        mask = Image.new("L", (BIG, BIG), 0)
        m = ImageDraw.Draw(mask)
        pen = BIG * 0.012
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rad = BIG * (0.107 if i % 2 == 0 else 0.046)
            pts.append((c + math.cos(a) * rad, c + math.sin(a) * rad))
        m.polygon(pts, fill=255)
        for i, (x, y) in enumerate(pts):
            x2, y2 = pts[(i + 1) % 10]
            m.line((x, y, x2, y2), fill=255, width=int(pen * 2))
            m.ellipse((x - pen, y - pen, x + pen, y + pen), fill=255)
        im.paste(Image.new("RGBA", im.size, star), (0, 0), mask)
    return im.rotate(angle, resample=Image.BICUBIC, center=(c, c))


def backdrop(top: tuple, bottom: tuple) -> Image.Image:
    im = Image.new("RGB", (1, 256))
    for y in range(256):
        im.putpixel((0, y), tuple(round(a + (b - a) * y / 255) for a, b in zip(top, bottom)))
    return im.resize((BIG, BIG), Image.BICUBIC).convert("RGBA")


def kioku(kind: str) -> Image.Image:
    if kind == "dark":
        bg, back, front, star = (
            backdrop((36, 36, 40), (12, 12, 14)),
            (92, 132, 214, 255),
            (47, 109, 246, 255),
            (255,) * 4,
        )
    else:
        bg = backdrop((30, 30, 32), (8, 8, 9))
        back, front, star = (10, 62, 122, 255), TINT + (255,), (8, 16, 28, 255)
    w, h, r = BIG * 0.39, BIG * 0.55, BIG * 0.055
    for piece, dx, dy in (
        (card(w, h, r, back, None, -9), 0.083, -0.053),
        (card(w, h, r, front, star, 4.5), -0.06, 0.05),
    ):
        layer = Image.new("RGBA", (BIG, BIG), (0, 0, 0, 0))
        layer.paste(piece, (round(BIG * dx), round(BIG * dy)))
        bg = Image.alpha_composite(bg, layer)
    return bg.convert("RGB")


def anki(kind: str, source: str) -> Image.Image:
    im = Image.open(source).convert("RGB").resize((BIG // 2, BIG // 2), Image.LANCZOS)
    out = []
    for r, g, b in im.getdata():
        light = (r + g + b) / 3
        blue = max(0.0, min(1.0, (b - r - 8) / 40))  # 1 inside the star
        edge = max(0.0, min(1.0, (light - 165) / 70)) * (1 - blue)  # 1 on the white outline
        ground = light * 0.22
        if kind == "dark":
            star = (r * 0.62, g * 0.74, b * 0.95)
            rim = (236, 236, 241)
            base = (ground, ground, ground * 1.06)
        else:
            k = light / 255
            star = (TINT[0] * k * 0.5, TINT[1] * k * 0.42, TINT[2] * k * 0.5)
            rim = TINT
            base = (ground * 0.6,) * 3
        out.append(
            tuple(
                min(255, round(blue * s + (1 - blue) * (edge * e + (1 - edge) * n))) for s, e, n in zip(star, rim, base)
            )
        )
    im.putdata(out)
    return im


def main(folder: str) -> None:
    source = os.path.join(folder, "AnkiIcon60x60@3x.png")
    for name, im in (
        ("KiokuDark", kioku("dark")),
        ("KiokuTinted", kioku("tinted")),
        ("AnkiDark", anki("dark", source)),
        ("AnkiTinted", anki("tinted", source)),
    ):
        for size, px in SIZES.items():
            im.resize((px, px), Image.LANCZOS).save(os.path.join(folder, f"{name}Icon{size}.png"), optimize=True)


if __name__ == "__main__":
    main(
        sys.argv[1]
        if len(sys.argv) > 1
        else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "appicons")
    )
