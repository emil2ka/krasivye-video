# Заготовка `web-canvas` (HTML5 Canvas / Three.js + Chrome → `ffmpeg`)

Подходит для векторных 2D-мультфильмов, архитектурных разрезов тушью, кинетической типографики и длинных 3D-мультиков (можно подключить Three.js прямо в `scene.html`).

Работает **без `npm install`**: используется встроенный HTTP-сервер Node 22+ и Chrome DevTools Protocol (CDP) с потоковой записью в `ffmpeg`.

## Команды
```bash
node render.mjs --still 24,72        # пробные кадры -> out/still_24.png, out/still_72.png
node render.mjs out/demo.mp4         # 5-секундный тест -> out/demo.mp4
```
