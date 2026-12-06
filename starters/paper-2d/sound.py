"""Процедурная музыка и SFX на чистом NumPy (48 кГц, стерео, без авторских прав)."""
import wave
from pathlib import Path
import numpy as np

SR = 48000


def midi(n: float) -> float:
    return 440.0 * (2.0 ** ((n - 69.0) / 12.0))


def pluck(freq: float, dur: float = 1.6, damping: float = 0.994, seed: int = 0) -> np.ndarray:
    """Щипковая струна (домбра / арфа / акустика) по Карплусу–Стронгу."""
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    period = max(2, int(round(SR / freq)))
    buf = rng.uniform(-1.0, 1.0, period).astype(np.float64)
    buf = np.convolve(buf, [0.25, 0.5, 0.25], mode="same")
    out = np.zeros(n, np.float64)
    for i in range(n):
        idx = i % period
        nxt = (idx + 1) % period
        out[i] = buf[idx]
        buf[idx] = damping * 0.5 * (buf[idx] + buf[nxt])
    fade = np.minimum(1.0, np.arange(n) / (0.004 * SR))
    return out * fade


def pad_chord(notes, dur: float, gain: float = 0.14) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    x = np.zeros_like(t)
    for n in notes:
        f = midi(n)
        x += 0.55 * np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 1.003 * t) + 0.12 * np.sin(2 * np.pi * f * 2 * t)
    env = np.minimum(1.0, t / 0.8) * np.minimum(1.0, (dur - t) / 0.8)
    return (x / max(1, len(notes))) * env * gain


def paper_whoosh(dur: float = 0.42, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    noise = rng.normal(0.0, 1.0, n)
    X = np.fft.rfft(noise)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    band = np.exp(-0.5 * ((np.log2(np.maximum(f, 20.0) / 1300.0)) / 0.85) ** 2)
    y = np.fft.irfft(X * band, n)
    env = np.sin(np.pi * np.linspace(0.0, 1.0, n)) ** 1.8
    return y * env / (np.max(np.abs(y)) + 1e-6)


def put(bus: np.ndarray, mono: np.ndarray, sec: float, gain: float = 1.0, pan: float = 0.0):
    i = int(round(sec * SR))
    if i >= len(bus):
        return
    if i < 0:
        mono, i = mono[-i:], 0
    mono = mono[:len(bus) - i]
    ang = (pan + 1.0) * np.pi / 4.0
    bus[i:i + len(mono), 0] += mono * gain * np.cos(ang) * 1.414
    bus[i:i + len(mono), 1] += mono * gain * np.sin(ang) * 1.414


def duck(music_stereo: np.ndarray, voice_mono: np.ndarray, depth: float = 0.65) -> np.ndarray:
    """Мягко приглушает музыку в местах, где звучит голос."""
    win = int(SR * 0.28)
    env = np.convolve(np.abs(voice_mono), np.ones(win, np.float32) / win, mode="same")
    env = np.clip(env / (np.percentile(env, 95) + 1e-6), 0.0, 1.0)
    return music_stereo * (1.0 - depth * env)[:, None]


def save_wav(path: Path, stereo: np.ndarray):
    stereo = np.tanh(stereo * 0.92)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def build_demo(out_wav: Path, dur: float = 5.0):
    bus = np.zeros((int(dur * SR), 2), np.float64)
    put(bus, pad_chord([50, 57, 62, 66], dur, gain=0.18), 0.0, gain=1.0, pan=0.0)
    put(bus, paper_whoosh(0.45, seed=3), 0.25, gain=0.14, pan=-0.2)
    notes = [(0.4, 62), (1.1, 66), (1.8, 69), (2.6, 74), (3.4, 69), (4.1, 66)]
    for idx, (sec, note) in enumerate(notes):
        put(bus, pluck(midi(note), dur=1.4, seed=idx + 10), sec, gain=0.22, pan=-0.25 if idx % 2 else 0.25)
    save_wav(out_wav, bus)
