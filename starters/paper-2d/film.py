#!/usr/bin/env python3
"""Заготовка 2D-видео на Pillow + NumPy + ffmpeg.

Команды:
    python3 film.py still   -> out/still.png (пробный кадр + замер мс/кадр)
    python3 film.py demo    -> out/demo.mp4  (5-секундный тест с процедурной музыкой)
"""
import math
import subprocess
import sys
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import sound

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)

W, H, FPS = 1280, 720, 24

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


def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def smoothstep(x):
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


def paper_grain(img_rgba, strength=0.04, seed=7):
    rng = np.random.default_rng(seed)
    arr = np.asarray(img_rgba, np.float32)
    h, w = arr.shape[:2]
    coarse = rng.normal(0.0, 1.0, (max(1, h // 4), max(1, w // 4)))
    coarse = np.asarray(Image.fromarray(coarse).resize((w, h), Image.BILINEAR), np.float32)
    fine = rng.normal(0.0, 0.45, (h, w)).astype(np.float32)
    arr[..., :3] = np.clip(arr[..., :3] + (coarse * 0.7 + fine * 0.3)[..., None] * (255.0 * strength), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def bake_cutout(layer_rgba, dx=6, dy=9, blur=9, opacity=0.28, seed=1):
    """Запекает фактуру бумаги и мягкую падающую тень ОДИН раз до рендера."""
    textured = paper_grain(layer_rgba, strength=0.04, seed=seed)
    pad = blur * 2 + max(abs(dx), abs(dy)) + 4
    w, h = textured.size
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh_a = textured.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", textured.size, (18, 22, 30, 0))
    sh.putalpha(sh_a)
    out.alpha_composite(sh, (pad + dx, pad + dy))
    out.alpha_composite(textured, (pad, pad))
    return out, pad


class DemoScene:
    """Пример запечённой 2D-сцены: замени на свой мир и персонажей."""

    def __init__(self):
        # 1. Фон с тёплым градиентом и фактурой — рисуем 1 раз
        yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        top = np.array([239, 232, 214], np.float32)
        bot = np.array([218, 206, 180], np.float32)
        bg = (top * (1 - yy) + bot * yy)[:, None, :] * np.ones((1, W, 1), np.float32)
        bg_rgba = np.concatenate([bg, np.full((H, W, 1), 255, np.float32)], axis=2)
        self.bg = paper_grain(Image.fromarray(bg_rgba.astype(np.uint8), "RGBA"), strength=0.035, seed=11)

        # 2. Солнце (вырезанный бумажный диск)
        sun_raw = Image.new("RGBA", (220, 220), (0, 0, 0, 0))
        ImageDraw.Draw(sun_raw).ellipse((10, 10, 210, 210), fill=(236, 178, 72, 255))
        self.sun, self.sun_pad = bake_cutout(sun_raw, dx=4, dy=7, blur=8, opacity=0.22, seed=2)

        # 3. Дальний хребет (шире экрана для параллакса)
        far_raw = Image.new("RGBA", (W + 240, 340), (0, 0, 0, 0))
        pts_far = [(0, 340), (0, 180), (220, 95), (460, 165), (760, 62), (1040, 148), (1300, 88), (W + 240, 170), (W + 240, 340)]
        ImageDraw.Draw(far_raw).polygon(pts_far, fill=(108, 134, 146, 255))
        self.far, self.far_pad = bake_cutout(far_raw, dx=0, dy=8, blur=10, opacity=0.26, seed=3)

        # 4. Ближний холм
        near_raw = Image.new("RGBA", (W + 320, 260), (0, 0, 0, 0))
        pts_near = [(0, 260), (0, 110), (310, 48), (640, 118), (980, 38), (1320, 95), (W + 320, 65), (W + 320, 260)]
        ImageDraw.Draw(near_raw).polygon(pts_near, fill=(56, 98, 92, 255))
        self.near, self.near_pad = bake_cutout(near_raw, dx=0, dy=10, blur=11, opacity=0.32, seed=4)

        # 5. Маленький подвижный объект (бумажный воздушный шар)
        bal_raw = Image.new("RGBA", (140, 180), (0, 0, 0, 0))
        db = ImageDraw.Draw(bal_raw)
        db.ellipse((15, 10, 125, 122), fill=(198, 74, 58, 255))
        db.polygon([(46, 114), (94, 114), (82, 134), (58, 134)], fill=(238, 198, 102, 255))
        db.line([(58, 134), (58, 152)], fill=(50, 45, 40, 255), width=2)
        db.line([(82, 134), (82, 152)], fill=(50, 45, 40, 255), width=2)
        db.rounded_rectangle((52, 150, 88, 174), radius=4, fill=(124, 84, 52, 255))
        self.balloon, self.bal_pad = bake_cutout(bal_raw, dx=6, dy=9, blur=8, opacity=0.28, seed=5)

        # 6. Запечённый заголовок с мягкой тенью
        title_raw = Image.new("RGBA", (620, 170), (0, 0, 0, 0))
        dt = ImageDraw.Draw(title_raw)
        dt.text((8, 6), "2026", font=load_font(FONTS_BOLD, 76), fill=(34, 42, 54, 255))
        dt.rectangle((10, 98, 86, 103), fill=(198, 74, 58, 255))
        dt.text((10, 114), "БУМАЖНЫЙ МИР · ЗАГОТОВКА 2D", font=load_font(FONTS_REG, 22), fill=(52, 62, 74, 255))
        self.title = title_raw

        # 7. Мягкая виньетка (1 раз)
        yy_v, xx_v = np.mgrid[0:H, 0:W]
        d = np.sqrt(((xx_v - W * 0.5) / (W * 0.72)) ** 2 + ((yy_v - H * 0.5) / (H * 0.78)) ** 2)
        self.vig = (1.0 - 0.18 * np.clip((d - 0.55) / 0.55, 0, 1) ** 1.6).astype(np.float32)[..., None]

    def render(self, t: float, dur: float = 5.0) -> Image.Image:
        p = smoothstep(t / dur)
        frame = self.bg.copy()

        # Параллакс: дальнее движется медленно, ближнее — быстрее
        sun_x = int(910 - 28 * p)
        sun_y = int(84 + 14 * math.sin(t * 0.6))
        frame.alpha_composite(self.sun, (sun_x - self.sun_pad, sun_y - self.sun_pad))

        far_x = int(-40 - 70 * p)
        frame.alpha_composite(self.far, (far_x - self.far_pad, 360 - self.far_pad))

        # Маленький спрайт крутится и покачивается — дёшево по CPU
        bx = int(420 + 400 * p)
        by = int(310 - 32 * math.sin(t * 1.15))
        ang = 4.5 * math.sin(t * 1.6)
        rot = self.balloon.rotate(ang, resample=Image.BICUBIC, expand=True)
        frame.alpha_composite(rot, (bx - rot.width // 2, by - rot.height // 2))

        near_x = int(-60 - 150 * p)
        frame.alpha_composite(self.near, (near_x - self.near_pad, 480 - self.near_pad))

        # Плавное появление титра
        a_title = smoothstep((t - 0.35) / 0.55)
        if a_title > 0.01:
            t_layer = self.title.copy()
            t_layer.putalpha(t_layer.getchannel("A").point(lambda v: int(v * a_title)))
            frame.alpha_composite(t_layer, (68, int(52 + 14 * (1.0 - a_title))))

        rgb = np.asarray(frame.convert("RGB"), np.float32) * self.vig
        return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "still"
    t0 = time.perf_counter()
    scene = DemoScene()
    t_init = time.perf_counter() - t0

    if mode == "still":
        t1 = time.perf_counter()
        im = scene.render(2.2, 5.0)
        dt = time.perf_counter() - t1
        dst = OUT / "still.png"
        im.save(dst)
        print(f"RESULT still: init={t_init:.2f}s frame={dt:.3f}s -> {dst}")
        return

    if mode == "demo":
        dur = 5.0
        n_frames = int(dur * FPS)
        wav = OUT / "demo_sound.wav"
        sound.build_demo(wav, dur=dur)
        dst = OUT / "demo.mp4"

        ff = subprocess.Popen([
            "ffmpeg", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", str(wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(dst)
        ], stdin=subprocess.PIPE)

        t1 = time.perf_counter()
        for f in range(n_frames):
            im = scene.render(f / FPS, dur)
            ff.stdin.write(im.tobytes())
        ff.stdin.close()
        ret = ff.wait()
        if ret != 0:
            sys.exit(ret)
        dt = time.perf_counter() - t1
        print(f"RESULT demo: {n_frames} frames in {dt:.2f}s ({dt/n_frames*1000:.1f} ms/frame) -> {dst}")
        return

    print("Использование: python3 film.py [still|demo]")


if __name__ == "__main__":
    main()
