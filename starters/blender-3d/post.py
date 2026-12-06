"""Постобработка кадра: мягкое тёплое свечение (bloom), виньетка и титры с тенью."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720

FONTS_BOLD = [
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "C:/Windows/Fonts/georgiab.ttf",
]
FONTS_REG = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def load_font(candidates, size):
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def grade(img: Image.Image) -> Image.Image:
    a = np.asarray(img.convert("RGB"), np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    warm = np.clip((r - b - 0.18) * 2.4, 0, 1) * np.clip((r - 0.55) * 2.6, 0, 1)
    halo = Image.fromarray((np.clip(a * warm[..., None], 0, 1) * 255).astype(np.uint8))
    glow = (
        np.asarray(halo.filter(ImageFilter.GaussianBlur(5)), np.float32) / 255.0 * 0.28
        + np.asarray(halo.filter(ImageFilter.GaussianBlur(22)), np.float32) / 255.0 * 0.32
    )
    a = 1.0 - (1.0 - a) * (1.0 - np.clip(glow, 0, 1))
    a = np.clip((a - 0.5) * 1.035 + 0.5, 0, 1)

    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W * 0.5) / (W * 0.74)) ** 2 + ((yy - H * 0.55) / (H * 0.82)) ** 2)
    a *= (1.0 - 0.28 * np.clip((d - 0.55) / 0.55, 0, 1) ** 1.6)[..., None]
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8))


def corner_shade() -> Image.Image:
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx / 700.0) ** 2 + (yy / 330.0) ** 2)
    alpha = (np.clip(1.0 - d, 0, 1) ** 0.8 * 115).astype(np.uint8)
    im = Image.new("RGBA", (W, H), (4, 34, 48, 0))
    im.putalpha(Image.fromarray(alpha))
    return im


def overlay_title(img: Image.Image, big: str, head: str, sub: str, alpha: float = 1.0) -> Image.Image:
    if alpha <= 0.01:
        return img
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = 66, 44
    d.text((x - 2, y - 10), big, font=load_font(FONTS_BOLD, 84), fill=(255, 253, 247, 255))
    d.rectangle([x, y + 96, x + 64, y + 100], fill=(244, 196, 88, 255))
    d.text((x, y + 114), head, font=load_font(FONTS_BOLD, 24), fill=(255, 253, 247, 255))
    d.text((x, y + 148), sub, font=load_font(FONTS_REG, 20), fill=(255, 224, 156, 255))

    sh_a = layer.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.55 * alpha))
    sh = Image.new("RGBA", (W, H), (4, 32, 46, 0))
    sh.putalpha(sh_a)

    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * alpha)))
    shade = corner_shade()
    shade.putalpha(shade.getchannel("A").point(lambda v: int(v * alpha)))

    out = Image.alpha_composite(img.convert("RGBA"), shade)
    out = Image.alpha_composite(out, sh)
    out = Image.alpha_composite(out, layer)
    return out.convert("RGB")
