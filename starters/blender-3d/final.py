#!/usr/bin/env python3
"""Финальная сборка Blender-ролика: постобработка кадров, титры и сжатие.

Команды:
    python3 final.py frames   -> render/master.mp4 (кадры + bloom + титры)
    python3 final.py encode   -> out/Фильм.mp4 (2-pass ≤ 20 МБ + версия без голоса)
"""
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "script"))
import post
import timeline as tl

FR = ROOT / "render" / "frames"
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def window(t: float, a: float, b: float, fin: float = 0.4, fout: float = 0.35) -> float:
    return min(ease((t - a) / fin), ease((b - t) / fout))


def process_one(f: int) -> bytes:
    t = f / tl.FPS
    im = post.grade(Image.open(FR / f"{f:05d}.jpg"))
    for a, b, big, head, sub in tl.TITLES:
        alpha = window(t, a, b)
        if alpha > 0.01:
            im = post.overlay_title(im, big, head, sub, alpha=alpha)
    return im.tobytes()


def build_frames():
    master = ROOT / "render" / "master.mp4"
    ff = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{post.W}x{post.H}", "-r", str(tl.FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", str(master)
    ], stdin=subprocess.PIPE)

    with Pool() as pool:
        for raw in pool.imap(process_one, range(tl.TOTAL_FRAMES), chunksize=4):
            ff.stdin.write(raw)
    ff.stdin.close()
    ret = ff.wait()
    if ret != 0:
        sys.exit(ret)
    print(f"OK master: {master}")


def encode_final():
    master = ROOT / "render" / "master.mp4"
    music = ROOT / "audio" / "mix_music.wav"
    voice = ROOT / "audio" / "mix_voice.wav"
    compress = ROOT.parent.parent / "tools" / "compress.py"

    cmd = [sys.executable, str(compress), str(master), "--out", str(OUT / "Фильм.mp4")]
    if voice.exists():
        cmd += ["--audio", str(voice)]
        if music.exists():
            cmd += ["--music", str(music)]
    elif music.exists():
        cmd += ["--audio", str(music)]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "frames"
    if cmd == "frames":
        build_frames()
    elif cmd == "encode":
        encode_final()
    else:
        print("Использование: python3 final.py [frames|encode]")
