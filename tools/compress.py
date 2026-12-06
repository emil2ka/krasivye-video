#!/usr/bin/env python3
"""Двухпроходное сжатие видео в 720p ≤ 20 МБ (+ версия без голоса) и проверка ffprobe.

Использование:
    python3 tools/compress.py master.mp4 --out "Фильм.mp4"
    python3 tools/compress.py master.mp4 --audio mix_voice.wav --music mix_music.wav --out "Фильм.mp4"
"""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


def probe(path: Path) -> dict:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], text=True)
    return json.loads(out)


def encode_2pass(src: Path, dst: Path, audio: Path | None, target_mb: float, height: int, audio_kbps: int, tune: str):
    info = probe(src)
    dur = float(info["format"]["duration"])
    # Считаем точный видеобитрейт с запасом под контейнер и звук
    total_kbps = (target_mb * 8192.0) / max(dur, 1.0)
    video_kbps = int(max(350, min(6500, total_kbps - (audio_kbps if audio or len(info["streams"]) > 1 else 0))))
    vf = f"scale=-2:'min({height},ih)'"

    with tempfile.TemporaryDirectory() as td:
        passlog = str(Path(td) / "ffmpeg2pass")
        common = [
            "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p",
            "-vf", vf, "-b:v", f"{video_kbps}k",
            "-maxrate", f"{int(video_kbps * 1.6)}k", "-bufsize", f"{int(video_kbps * 3.2)}k",
        ]
        if tune:
            common += ["-tune", tune]

        null_out = "NUL" if os.name == "nt" else "/dev/null"
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-i", str(src),
            *common, "-pass", "1", "-passlogfile", passlog, "-an", "-f", "mp4", null_out
        ], check=True)

        cmd2 = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
        if audio is not None:
            cmd2 += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-shortest"]
        cmd2 += [
            *common, "-pass", "2", "-passlogfile", passlog,
            "-c:a", "aac", "-b:a", f"{audio_kbps}k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(dst)
        ]
        subprocess.run(cmd2, check=True)

    # Проверка результата через ffprobe
    res = probe(dst)
    v = next(s for s in res["streams"] if s["codec_type"] == "video")
    sz_mb = dst.stat().st_size / (1024 * 1024)
    print(f"OK: {dst.name} | {v['width']}x{v['height']} | {float(res['format']['duration']):.2f}s | {sz_mb:.2f} MB | {v['codec_name']}/{v['pix_fmt']}")


def main():
    ap = argparse.ArgumentParser(description="Сжатие 2-pass до ≤ 20 МБ и проверка через ffprobe.")
    ap.add_argument("source", type=Path, help="Исходное мастер-видео")
    ap.add_argument("--out", type=Path, default=None, help="Путь к итоговому mp4")
    ap.add_argument("--audio", type=Path, default=None, help="Отдельная дорожка с голосом+музыкой (wav/mp3)")
    ap.add_argument("--music", type=Path, default=None, help="Отдельная дорожка только с музыкой (соберёт «без голоса»)")
    ap.add_argument("--target-mb", type=float, default=18.2, help="Целевой вес в МБ (по умолчанию 18.2, чтобы гарантированно ≤ 20)")
    ap.add_argument("--height", type=int, default=720, help="Максимальная высота (720 или 1080)")
    ap.add_argument("--audio-kbps", type=int, default=128)
    ap.add_argument("--tune", type=str, default="", help="Например animation для 2D-мультфильмов")
    args = ap.parse_args()

    out = args.out or args.source.with_name(args.source.stem + "_720p.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    encode_2pass(args.source, out, args.audio, args.target_mb, args.height, args.audio_kbps, args.tune)

    if args.music is not None:
        nomusic = out.with_name(f"{out.stem} - без голоса.mp4")
        encode_2pass(args.source, nomusic, args.music, args.target_mb, args.height, args.audio_kbps, args.tune)


if __name__ == "__main__":
    main()
