#!/usr/bin/env python3
"""Проверка репозитория на случайную утечку личных данных, путей и метаданных картинок.

Использование:
    python3 tools/privacy_check.py
    python3 tools/privacy_check.py --forbid слово1,слово2
"""
import argparse
import re
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "material", "videos", "node_modules", ".venv", "__pycache__"}
TEXT_EXTS = {".md", ".py", ".sh", ".js", ".mjs", ".ts", ".tsx", ".json", ".html", ".css", ".txt", ".yml", ".yaml"}
IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

PATTERNS = [
    ("Абсолютный путь macOS", re.compile(r"/Users/[A-Za-z0-9._-]+")),
    ("Абсолютный путь Linux", re.compile(r"/home/[A-Za-z0-9._-]+")),
    ("Абсолютный путь Windows", re.compile(r"[A-Za-z]:\\\\Users\\\\[A-Za-z0-9._-]+")),
    ("Email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("Секрет / API-ключ", re.compile(r"\b(sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|ghp_[A-Za-z0-9]{30,})\b")),
]


def main():
    ap = argparse.ArgumentParser(description="Аудит приватности репозитория.")
    ap.add_argument("--forbid", type=str, default="", help="Дополнительные запрещённые слова через запятую")
    args = ap.parse_args()

    extra = [w.strip() for w in args.forbid.split(",") if w.strip()]
    issues = []

    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_dir():
            continue
        # Не ругаться на сам этот скрипт с регулярками
        if rel == Path("tools/privacy_check.py"):
            continue

        ext = path.suffix.lower()
        if ext in TEXT_EXTS:
            txt = path.read_text(encoding="utf-8", errors="ignore")
            for label, rx in PATTERNS:
                for m in rx.finditer(txt):
                    line = txt.count("\n", 0, m.start()) + 1
                    issues.append(f"[TEXT] {rel}:{line} — {label}: {m.group(0)}")
            low = txt.lower()
            for word in extra:
                if word.lower() in low:
                    issues.append(f"[FORBID] {rel} — найдено запрещённое слово: {word}")

        elif ext in IMG_EXTS:
            try:
                im = Image.open(path)
                exif = im.getexif()
                if exif and len(exif) > 0:
                    issues.append(f"[EXIF] {rel} — найдены EXIF-теги ({len(exif)} шт.)")
                for k in ("exif", "xmp", "comment", "Author", "Software"):
                    if k in im.info and im.info[k]:
                        issues.append(f"[META] {rel} — метаданные картинки: {k}")
            except Exception as e:
                issues.append(f"[IMG-ERR] {rel} — не удалось открыть: {e}")

    if issues:
        print(f"Найдено замечаний: {len(issues)}")
        for it in issues:
            print(" ", it)
        sys.exit(1)

    print("OK: утечек путей, имён, ключей и EXIF-метаданных не обнаружено.")


if __name__ == "__main__":
    main()
