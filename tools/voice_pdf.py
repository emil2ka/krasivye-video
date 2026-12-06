#!/usr/bin/env python3
"""Генератор аккуратного A4 PDF-листа озвучки для команды.

Формат входного JSON (пример):
{
  "title": "Название ролика",
  "subtitle": "Озвучка видео · 2 минуты",
  "cues": [
    {"speaker": "Голос 1", "role": "Вступление", "time": "0:02–0:10", "text": "Текст первой фразы."},
    {"speaker": "Голос 2", "role": "Сцена 2", "time": "0:11–0:20", "text": "Текст второй фразы."}
  ]
}

Использование:
    python3 tools/voice_pdf.py script/lines.json --out "Озвучка.pdf"
"""
import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES_BOLD = [
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]
FONT_CANDIDATES_REG = [
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def load_font(candidates, size):
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        cand = (cur + " " + word).strip()
        if draw.textlength(cand, font=font) > max_w and cur:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def main():
    ap = argparse.ArgumentParser(description="Сделать A4 PDF-памятку озвучки из JSON.")
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    out_pdf = args.out or args.input.with_name("Озвучка.pdf")

    W, H, M = 1654, 2339, 120
    INK, GREY = (22, 26, 38), (105, 110, 125)
    ACCENTS = [(176, 122, 20), (24, 94, 168), (44, 132, 108), (156, 58, 72)]

    f_title = load_font(FONT_CANDIDATES_BOLD, 74)
    f_sub = load_font(FONT_CANDIDATES_REG, 32)
    f_who = load_font(FONT_CANDIDATES_BOLD, 38)
    f_meta = load_font(FONT_CANDIDATES_REG, 28)
    f_body = load_font(FONT_CANDIDATES_REG, 34)

    pages = []

    def new_page():
        pg = Image.new("RGB", (W, H), "white")
        pages.append(pg)
        return pg, ImageDraw.Draw(pg), 100

    pg, d, y = new_page()
    d.text((M, y), data.get("title", "Озвучка ролика"), font=f_title, fill=INK)
    y += 96
    if data.get("subtitle"):
        d.text((M, y), data["subtitle"], font=f_sub, fill=GREY)
        y += 52
    d.rectangle((M, y, W // 2, y + 6), fill=ACCENTS[0])
    d.rectangle((W // 2, y, W - M, y + 6), fill=ACCENTS[1])
    y += 42

    for i, cue in enumerate(data.get("cues", [])):
        lines = wrap(d, cue["text"], f_body, W - 2 * M - 36)
        block_h = 54 + len(lines) * 46 + 28
        if y + block_h > H - 140:
            pg, d, y = new_page()
        col = ACCENTS[i % len(ACCENTS)]
        top = y
        who = cue.get("speaker", f"Голос {i + 1}")
        role = cue.get("role", "")
        tm = cue.get("time", "")
        d.text((M + 32, y), who, font=f_who, fill=col)
        if role:
            d.text((M + 32 + d.textlength(who, font=f_who) + 22, y + 8), f"·  {role}", font=f_meta, fill=GREY)
        if tm:
            d.text((W - M - d.textlength(tm, font=f_meta), y + 8), tm, font=f_meta, fill=GREY)
        y += 52
        for ln in lines:
            d.text((M + 32, y), ln, font=f_body, fill=INK)
            y += 46
        d.rectangle((M, top + 6, M + 8, y - 6), fill=col)
        y += 28

    tips = [
        "Тихая комната без эха (шторы, ковры, закрытые окна).",
        "Обычный диктофон на телефоне в 20–25 см ото рта, чуть сбоку.",
        "Читать спокойно и уверенно. Оставить по секунде тишины в начале и в конце.",
        "Сделать 2–3 дубля подряд. Отправить как файл, а не голосовым сообщением.",
    ]
    if y + 320 > H - 80:
        pg, d, y = new_page()
    y += 12
    d.line((M, y, W - M, y), fill=(215, 218, 224), width=2)
    y += 28
    d.text((M, y), "Как записать чистый голос", font=f_who, fill=INK)
    y += 54
    for tip in tips:
        for ln in wrap(d, "• " + tip, f_meta, W - 2 * M):
            d.text((M, y), ln, font=f_meta, fill=GREY)
            y += 40

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(out_pdf, save_all=True, append_images=pages[1:], resolution=150)
    print(f"OK: {out_pdf} ({len(pages)} стр.)")


if __name__ == "__main__":
    main()
