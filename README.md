# FootballBroadcastRadar

Motor independiente de análisis táctico para transmisiones de fútbol con cámara broadcast.

## Plataforma objetivo

- Windows 10/11.
- NVIDIA GPU (perfil inicial optimizado para GTX 1050).
- Entrada HLS/MP4 compatible con FFmpeg.
- OBS Studio mediante Browser Source.
- Seguimiento híbrido: IA con corrección humana.

## Arquitectura

Página pública -> detector de fuentes compatibles -> fuente multimedia seleccionada -> FFmpeg -> pipeline de visión artificial -> FastAPI/WebSocket -> panel de operador y overlay OBS.

El motor se conecta a la fuente multimedia original, no captura la salida compuesta de OBS. Así se evita realimentación visual.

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

### Etapa 3 — Detección web básica (fusionada en main)
- Campo para pegar la URL de una página pública.
- Inspección limitada de HTML estático para detectar fuentes HLS y MP4/WebM.
- Identificación de iframes como reproductores externos, sin inspeccionar su interior.
- Selector de fuente y vista previa HTML5/HLS.
- Fuente seleccionada conectada al pipeline FFmpeg.
- Validación de destinos públicos HTTP/HTTPS, rechazo de hosts locales/privados, límite de tamaño y timeout.
- Hoja de ruta detallada en docs/ROADMAP_NEXT_STAGES.md.

**Limitaciones de Etapa 3:** no ejecuta JavaScript de páginas externas ni usa Chromium/Playwright todavía. Por eso no detectará todos los reproductores dinámicos. La reproducción puede fallar por CORS, códecs, permisos, autenticación o DRM. No se intentará eludir ninguna protección. La vista previa del navegador no garantiza que FFmpeg pueda leer la fuente.

**Importante:** el radar actual sigue siendo manual/híbrido. Las cajas YOLO siguen expresadas en coordenadas de imagen y todavía no se proyectan automáticamente sobre la cancha. El tracking persistente, clasificación de equipos, detección fiable de cortes y homografía pertenecen a etapas posteriores.

## Ejecución

Consulta docs/SETUP_WINDOWS.md para instalar, configurar la GTX 1050, habilitar opcionalmente Chromium y ejecutar el motor. Para OBS consulta docs/OBS.md.

1. Ejecuta el servidor local.
2. Abre http://127.0.0.1:8765/overlay/.
3. Pega la URL de la página pública y pulsa «Analizar página».
4. Selecciona una fuente compatible; revisa la vista previa.
5. Pulsa «Iniciar análisis».
6. En OBS usa http://127.0.0.1:8765/overlay/?view=obs como Browser Source.

Si una página no expone una fuente compatible, configura una URL multimedia directa autorizada en el archivo local .env mediante HLS_URL.

## Pruebas

Desde la raíz del proyecto:

    python -m unittest discover -s tests -v

## Seguridad

No publiques URLs HLS privadas, tokens ni cookies en el repositorio. La URL seleccionada se mantiene en memoria durante la ejecución, pero el navegador del operador necesita conocer la dirección multimedia para reproducirla; evita compartir capturas, logs o sesiones que puedan contener URLs firmadas. Configura fuentes privadas mediante el archivo local .env (ignorado por Git).

El servidor escucha en localhost por defecto. No lo expongas a Internet sin autenticación, TLS, CORS restringido y protección de endpoints. La inspección web es best-effort y solo debe usarse con páginas y transmisiones a las que tengas derecho de acceso.
