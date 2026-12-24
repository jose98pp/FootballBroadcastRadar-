# FootballBroadcastRadar

Motor independiente de análisis táctico para transmisiones de fútbol con cámara broadcast.

## Plataforma objetivo

- Windows 10/11
- NVIDIA GPU (perfil inicial optimizado para GTX 1050)
- Entrada HLS (.m3u8)
- OBS Studio mediante Browser Source
- Seguimiento híbrido: IA con corrección humana

## Arquitectura

HLS limpio -> FFmpeg -> pipeline de visión artificial -> FastAPI/WebSocket -> panel de operador y overlay OBS.

El motor se conecta a la misma fuente HLS que OBS, no captura la salida compuesta con el overlay. Así se evita realimentación visual.

## Estado de desarrollo

### Etapa 1 — Base de captura y transporte
- Captura HLS con FFmpeg y reconexión.
- Intento de decodificación NVDEC con alternativa por software.
- API FastAPI y transporte WebSocket.
- Detector YOLO opcional con pesos locales.

### Etapa 2 — Radar híbrido y perfil GTX 1050
- Campo táctico 2D editable desde el panel de operador.
- Alta, movimiento y eliminación de jugadores; selección Local/Visitante y dorsal.
- Ubicación y movimiento manual del balón.
- Sincronización en tiempo real del radar con el Browser Source de OBS.
- Coordenadas de radar validadas y limitadas en el servidor.
- Perfil conservador de inferencia YOLO: 512 px y 3 inferencias por segundo por defecto.

**Importante:** el radar de esta etapa es manual/híbrido. Las cajas YOLO siguen expresadas en coordenadas de imagen y todavía no se proyectan automáticamente sobre la cancha. Tampoco están implementados todavía el tracking persistente de jugadores, la clasificación automática de equipos, la detección fiable de cortes ni la homografía.

## Ejecución

Consulta docs/SETUP_WINDOWS.md para instalar, configurar la GTX 1050 y ejecutar el motor. Para OBS consulta docs/OBS.md.

## Seguridad

No publiques URLs HLS privadas, tokens ni cookies en el repositorio. Configura la fuente mediante variables de entorno o el archivo local .env (ignorado por Git).
