"""Процедурная музыка к 3D-заготовке на NumPy (48 кГц, стерео)."""
import sys
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "script"))
import timeline as tl

SR = 48000


def midi(n: float) -> float:
    return 440.0 * (2.0 ** ((n - 69.0) / 12.0))


def build_music():
    dur = tl.DUR
    n = int(dur * SR)
    t = np.arange(n) / SR
    bus = np.zeros((n, 2), np.float64)

    # Тёплый эмбиент-аккорд
    chord = [48, 55, 60, 64, 67]
    pad = np.zeros(n, np.float64)
    for note in chord:
        f = midi(note)
        pad += 0.6 * np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 1.0025 * t)
    env = np.minimum(1.0, t / 0.7) * np.minimum(1.0, (dur - t) / 0.9)
    pad = (pad / len(chord)) * env * 0.18
    bus[:, 0] += pad
    bus[:, 1] += pad

    # Мягкий колокольчик на ключевых секундах
    for idx, (sec, note) in enumerate([(0.4, 72), (1.8, 76), (3.2, 79)]):
        i = int(sec * SR)
        ln = min(int(1.6 * SR), n - i)
        if ln <= 0:
            continue
        tt = np.arange(ln) / SR
        f = midi(note)
        bell = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 4.0)) * np.exp(-tt * 2.4)
        pan = 0.3 if idx % 2 else -0.3
        ang = (pan + 1.0) * np.pi / 4.0
        bus[i:i + ln, 0] += bell * 0.16 * np.cos(ang) * 1.414
        bus[i:i + ln, 1] += bell * 0.16 * np.sin(ang) * 1.414

    out = Path(__file__).resolve().parent / "mix_music.wav"
    pcm = (np.clip(np.tanh(bus * 0.92), -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"OK music: {out} ({dur:.1f}s)")


if __name__ == "__main__":
    build_music()
