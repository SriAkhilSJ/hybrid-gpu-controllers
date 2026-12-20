"""Generate the Hybrid AI app icon (assets/hgc.ico) with Pillow.

Reproducible: python scripts/make_icon.py
"""
from __future__ import annotations
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
S = 1024


def lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)

    # Diagonal indigo -> violet gradient.
    top = (67, 56, 202)
    bottom = (124, 58, 237)
    grad = Image.new("RGB", (S, S))
    px = grad.load()
    for y in range(S):
        for x in range(0, S, 4):
            t = (x + y) / (2 * S)
            c = (lerp(top[0], bottom[0], t), lerp(top[1], bottom[1], t), lerp(top[2], bottom[2], t))
            for dx in range(4):
                if x + dx < S:
                    px[x + dx, y] = c

    mask = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, S - 1, S - 1], radius=220, fill=255)
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(icon)
    # Soft inner highlight at the top.
    d.rounded_rectangle([30, 30, S - 31, S - 31], radius=195,
                        outline=(255, 255, 255, 34), width=10)

    # Cloud (slightly blue-white), with a soft shadow.
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    cloud = (242, 246, 255, 255)
    sd.ellipse([222, 420, 542, 740], fill=(10, 10, 30, 90))
    sd.ellipse([452, 360, 782, 690], fill=(10, 10, 30, 90))
    sd.ellipse([620, 470, 880, 730], fill=(10, 10, 30, 90))
    sd.rounded_rectangle([250, 560, 860, 800], radius=120, fill=(10, 10, 30, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(34))
    icon.alpha_composite(shadow)

    d.ellipse([222, 420, 542, 740], fill=cloud)
    d.ellipse([452, 360, 782, 690], fill=cloud)
    d.ellipse([620, 470, 880, 730], fill=cloud)
    d.rounded_rectangle([250, 560, 860, 800], radius=120, fill=cloud)

    # Lightning bolt.
    bolt = [(552, 250), (356, 600), (500, 600), (430, 880), (690, 470), (536, 470)]
    d.polygon(bolt, fill=(251, 191, 36, 255))
    d.line(bolt + [bolt[0]], fill=(180, 120, 10, 255), width=10, joint="curve")

    # Small status dot (engine-ready green) bottom-right.
    d.ellipse([812, 792, 936, 916], fill=(15, 23, 42, 255))
    d.ellipse([828, 808, 920, 900], fill=(52, 211, 153, 255))

    icon.save(ASSETS / "hgc.png")
    sizes = [16, 24, 32, 48, 64, 128, 256]
    icon.resize((256, 256), Image.LANCZOS).save(
        ASSETS / "hgc.ico", format="ICO", sizes=[(s, s) for s in sizes])
    print("wrote", ASSETS / "hgc.ico", "and", ASSETS / "hgc.png")


if __name__ == "__main__":
    main()
