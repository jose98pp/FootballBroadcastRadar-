# FootballBroadcastRadar

Motor independiente de análisis táctico para transmisiones de fútbol con cámara broadcast.

## Plataforma objetivo

- Windows 10/11
- NVIDIA GPU (CUDA / NVDEC cuando el hardware y el códec lo permitan)
- Entrada HLS (.m3u8)
- OBS Studio mediante Browser Source
- Seguimiento híbrido: IA con corrección humana

## Arquitectura

HLS limpio -> FFmpeg -> pipeline de visión artificial -> FastAPI/WebSocket -> panel de operador y overlay OBS.

El motor debe conectarse a la misma fuente HLS que OBS, no capturar la salida compuesta con el overlay. Así se evita realimentación visual.

## Estado

La primera fase prepara la captura HLS, telemetría del motor y transporte WebSocket. La detección automática de jugadores, balón, tracking y calibración de cancha se incorporarán progresivamente y deben validarse con vídeo real. No se considera que el radar automático esté completo en esta fase.

## Seguridad

No publiques URLs HLS privadas, tokens ni cookies en el repositorio. Configura la fuente mediante variables de entorno o el archivo local `.env` (ignorado por Git).

Consulta [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md) para instalación y [docs/OBS.md](docs/OBS.md) para integrar el overlay.
