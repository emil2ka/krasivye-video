#!/bin/bash
# Параллельный рендер кадров Blender в 3 потока с пропуском готовых кадров.
set -e
cd "$(dirname "$0")"

if [ -n "$BLENDER_BIN" ]; then
  BLENDER="$BLENDER_BIN"
elif [ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]; then
  BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
else
  BLENDER="$(command -v blender || true)"
fi

if [ -z "$BLENDER" ]; then
  echo "Blender не найден. Установи Blender или задай BLENDER_BIN=/путь/к/blender"
  exit 1
fi

mkdir -p render/logs render/frames
find render/frames -name '*.jpg' -size 0 -delete 2>/dev/null || true

WORKERS="${WORKERS:-3}"
TOTAL=$(python3 -c "import sys; sys.path.insert(0, 'script'); import timeline; print(timeline.TOTAL_FRAMES)")

run_worker() {
  local id=$1
  local w=$2
  if command -v caffeinate >/dev/null 2>&1; then
    WORKER_ID=$id WORKERS=$w caffeinate -i "$BLENDER" --factory-startup -b --python-exit-code 1 -P blender/film.py > "render/logs/p$id.log" 2>&1
  else
    WORKER_ID=$id WORKERS=$w "$BLENDER" --factory-startup -b --python-exit-code 1 -P blender/film.py > "render/logs/p$id.log" 2>&1
  fi
}

start=$(date +%s)
for ((i=0; i<WORKERS; i++)); do
  run_worker "$i" "$WORKERS" &
  sleep 4
done
wait

find render/frames -name '*.jpg' -size 0 -delete 2>/dev/null || true
count=$(ls render/frames/*.jpg 2>/dev/null | wc -l | tr -d ' ')
if [ "$count" -lt "$TOTAL" ]; then
  echo "Добираю пропущенные кадры ($count/$TOTAL)..."
  run_worker 0 1
fi

count=$(ls render/frames/*.jpg 2>/dev/null | wc -l | tr -d ' ')
echo "Готово кадров: $count/$TOTAL за $(( $(date +%s) - start )) с"
