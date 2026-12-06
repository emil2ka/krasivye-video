#!/usr/bin/env python3
"""Черновая озвучка через edge-tts + автоматический расчёт timeline.json.

Если в audio/voices/ лежит живой файл NN.m4a (или NN.wav), он подхватывается вместо TTS.
Запуск: python3 tts.py
"""
import asyncio
import json
import subprocess
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
LINES = ROOT / "lines.json"
TTS_DIR = ROOT / "audio" / "tts"
VOICE_DIR = ROOT / "audio" / "voices"
SR = 48000


def decode_mono(path: Path) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(path),
        "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"
    ])
    return np.frombuffer(raw, dtype="<f4").copy()


def trim_silence(x: np.ndarray) -> np.ndarray:
    idx = np.where(np.abs(x) > 0.012)[0]
    if len(idx) == 0:
        return x
    return x[max(0, idx[0] - int(0.04 * SR)):min(len(x), idx[-1] + int(0.12 * SR))]


def write_wav_mono(path: Path, x: np.ndarray):
    pcm = (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


async def synth_one(text: str, voice: str, out_mp3: Path):
    import edge_tts
    comm = edge_tts.Communicate(text, voice=voice)
    await comm.save(str(out_mp3))


async def main():
    data = json.loads(LINES.read_text(encoding="utf-8"))
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    VOICE_DIR.mkdir(parents=True, exist_ok=True)

    voices_map = data.get("voices", {"1": "ru-RU-DmitryNeural", "2": "ru-RU-SvetlanaNeural"})
    t_cursor = float(data.get("lead_in", 0.6))
    timeline = []

    for i, cue in enumerate(data["cues"]):
        live = next((VOICE_DIR / f"{i:02d}{ext}" for ext in (".m4a", ".wav", ".mp3") if (VOICE_DIR / f"{i:02d}{ext}").exists()), None)
        wav_out = TTS_DIR / f"{i:02d}.wav"
        if live:
            x = trim_silence(decode_mono(live))
            src_kind = f"live:{live.name}"
        else:
            mp3 = TTS_DIR / f"{i:02d}.mp3"
            v = voices_map.get(str(cue.get("voice", "1")), "ru-RU-DmitryNeural")
            await synth_one(cue["text"], v, mp3)
            x = trim_silence(decode_mono(mp3))
            src_kind = f"tts:{v}"

        write_wav_mono(wav_out, x)
        dur = len(x) / SR
        gap = float(cue.get("gap_after", 0.55))
        timeline.append({
            "index": i,
            "start": round(t_cursor, 3),
            "end": round(t_cursor + dur, 3),
            "dur": round(dur, 3),
            "source": src_kind,
            "text": cue["text"],
        })
        print(f"[{i:02d}] {t_cursor:5.2f}s..{t_cursor+dur:5.2f}s ({dur:4.2f}s) {src_kind}")
        t_cursor += dur + gap

    out_tl = ROOT / "timeline.json"
    out_tl.write_text(json.dumps({"duration": round(t_cursor + 0.8, 2), "cues": timeline}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"OK: {out_tl} (итого {t_cursor + 0.8:.2f} с)")


if __name__ == "__main__":
    asyncio.run(main())
