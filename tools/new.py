#!/usr/bin/env python3
"""Создать новый видеопроект из заготовки в videos/<имя>.

Использование:
    python3 tools/new.py paper-2d moy-rolik
    python3 tools/new.py blender-3d istoriya-knigi
    python3 tools/new.py web-canvas dom-v-razreze
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STARTERS = ROOT / "starters"
VIDEOS = ROOT / "videos"


def main():
    available = sorted(p.name for p in STARTERS.iterdir() if p.is_dir())
    if len(sys.argv) != 3 or sys.argv[1] not in available:
        print(f"Использование: python3 tools/new.py <{'|'.join(available)}> <имя-проекта>")
        sys.exit(1)

    kind, name = sys.argv[1], sys.argv[2]
    if "/" in name or "\\" in name or name in (".", ".."):
        print("Ошибка: имя проекта должно быть простым именем папки без слэшей.")
        sys.exit(1)

    dst = VIDEOS / name
    if dst.exists():
        print(f"Папка уже существует: {dst}")
        sys.exit(1)

    shutil.copytree(STARTERS / kind, dst)
    print(f"Создан проект: {dst.relative_to(ROOT)} (из starters/{kind})")
    print("Дальнейшие шаги:")
    if kind == "paper-2d":
        print(f"  cd videos/{name}")
        print("  python3 film.py still   # 1 пробный кадр")
        print("  python3 film.py demo    # 5-секундный тест с музыкой")
    elif kind == "blender-3d":
        print(f"  cd videos/{name}")
        print('  STILLS="1.5,3.5" blender --factory-startup -b -P blender/film.py')
        print("  bash render.sh")
    elif kind == "web-canvas":
        print(f"  cd videos/{name}")
        print("  node render.mjs --still 24,72")
        print("  node render.mjs out/demo.mp4")


if __name__ == "__main__":
    main()
