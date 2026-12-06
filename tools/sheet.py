#!/usr/bin/env python3
"""Собрать контакт-лист из ключевых кадров видео для быстрой визуальной проверки.

Использование:
    python3 tools/sheet.py video.mp4 check_sheet.jpg
    python3 tools/sheet.py video.mp4 check_sheet.jpg --count 16 --cols 4
    python3 tools/sheet.py video.mp4 caps.jpg --times 2.5,14.0,32.5,60.0
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw


def get_duration(video_path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "json", str(video_path)
    ], text=True)
    return float(json.loads(out)["format"]["duration"])


def fmt_time(sec: float) -> str:
    m, s = divmod(sec, 60)
    return f"{int(m):02d}:{s:04.1f}"


def main():
    ap = argparse.ArgumentParser(description="Контакт-лист видео для проверки глазами.")
    ap.add_argument("video", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--count", type=int, default=12, help="Сколько кадров вытащить (по умолчанию 12)")
    ap.add_argument("--cols", type=int, default=4, help="Колонок в сетке")
    ap.add_argument("--times", type=str, default="", help="Конкретные секунды через запятую")
    ap.add_argument("--width", type=int, default=420, help="Ширина одной миниатюры")
    args = ap.parse_args()

    dur = get_duration(args.video)
    if args.times:
        times = [float(x.strip()) for x in args.times.split(",") if x.strip()]
    else:
        n = max(1, args.count)
        times = [dur * (i + 0.5) / n for i in range(n)]

    thumbs = []
    with tempfile.TemporaryDirectory() as td:
        for idx, t in enumerate(times):
            t_clamped = max(0.0, min(max(0.0, dur - 0.05), t))
            frame_p = Path(td) / f"f_{idx:03d}.png"
            subprocess.run([
                "ffmpeg", "-v", "error", "-y", "-ss", f"{t_clamped:.3f}", "-i", str(args.video),
                "-frames:v", "1", str(frame_p)
            ], check=True)
            im = Image.open(frame_p).convert("RGB")
            ratio = args.width / im.width
            im = im.resize((args.width, int(round(im.height * ratio))), Image.LANCZOS)
            thumbs.append((t_clamped, im))

    tw, th = thumbs[0][1].size
    pad, label_h = 8, 22
    cols = max(1, args.cols)
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + label_h + pad) + pad), (18, 20, 25))
    draw = ImageDraw.Draw(sheet)

    for i, (t, im) in enumerate(thumbs):
        r, c = divmod(i, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + label_h + pad)
        draw.text((x + 4, y + 3), f"#{i+1:02d}  {fmt_time(t)}  ({t:.1f}s)", fill=(230, 235, 245))
        sheet.paste(im, (x, y + label_h))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.output, "JPEG", quality=88, optimize=True)
    print(f"OK: {args.output} ({len(thumbs)} кадров, длительность видео {dur:.2f} с)")


if __name__ == "__main__":
    main()
