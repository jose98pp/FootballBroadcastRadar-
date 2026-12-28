# Instalación en Windows + NVIDIA

## Requisitos
- Windows 10/11 de 64 bits.
- Driver NVIDIA actualizado.
- Python 3.11.
- FFmpeg reciente compilado con soporte CUDA/NVDEC cuando esté disponible.
- OBS Studio 28 o superior.

Comprueba la GPU en PowerShell:

    nvidia-smi

Comprueba FFmpeg:

    ffmpeg -hide_banner -hwaccels
    ffmpeg -hide_banner -decoders | findstr /i cuvid

La presencia de CUDA/NVDEC en FFmpeg no garantiza que todos los códecs y perfiles de la señal sean compatibles.

## Instalar Python y dependencias

Desde la carpeta del repositorio:

    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    Copy-Item .env.example .env

La inspección básica no requiere Playwright. Para habilitar la Etapa 4 (detección de fuentes cargadas dinámicamente), instala el complemento opcional:

## Activar inspector Chromium (Etapa 4, opcional)\n\n    pip install -r requirements-browser.txt\n    playwright install chromium\n\nReinicia el servidor después de instalar Chromium. En el panel aparecerá «Detección avanzada · Chromium». Cada análisis abre un contexto temporal aislado, sin perfil personal ni almacenamiento de sesión. El inspector observa recursos multimedia públicos solicitados durante la carga normal de la página y cierra el navegador al terminar. No recopila cookies ni cabeceras de autorización, no automatiza inicios de sesión y no intenta evitar DRM, CAPTCHA o paywalls.\n\nSi no instalas este complemento, el botón de análisis básico sigue disponible. Chromium puede ser bloqueado por algunos sitios; la ausencia de resultados no demuestra que no exista vídeo.\n\n## PyTorch con CUDA

Instala PyTorch con el comando vigente para tu versión de CUDA desde:
https://pytorch.org/get-started/locally/

Verifica:

    python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"

## Ejecutar

    uvicorn server.main:app --host 127.0.0.1 --port 8765

Abre http://127.0.0.1:8765/overlay/ y consulta http://127.0.0.1:8765/api/status.

## Usar detección de página web

1. Abre el panel /overlay/.
2. Pega la URL HTTP/HTTPS de una página pública con el partido.
3. Pulsa «Analizar página».
4. Selecciona una fuente HLS o vídeo compatible que aparezca en la lista.
5. Comprueba la vista previa y pulsa «Iniciar análisis».
6. Si no se detecta una fuente, puedes usar una URL multimedia directa autorizada o configurar HLS_URL en .env.
7. Para detener el motor, pulsa «Detener análisis».

El análisis básico inspecciona HTML recibido directamente y referencias visibles a video/source/iframe. El inspector Chromium opcional observa solicitudes públicas que se producen al cargar páginas con JavaScript, pero no inspecciona el contenido protegido de iframes. Si la página solo muestra un iframe, se informa como reproductor externo, no como fuente extraíble.

La vista previa HLS usa hls.js desde CDN y puede estar bloqueada por CORS o por las reglas del proveedor. FFmpeg puede tener un resultado diferente. La señal seleccionada puede contener una URL firmada temporal; no la compartas en capturas ni logs. La selección se mantiene en memoria y se pierde al reiniciar el servidor.

El detector rechaza destinos locales/privados, URLs con credenciales y puertos no estándar. Utiliza únicamente páginas y señales a las que tengas derecho de acceso. No se elude DRM, autenticación, paywalls ni controles del proveedor.

## Perfil recomendado para GTX 1050

La GTX 1050 pertenece a la arquitectura Pascal (compute capability 6.1) y no tiene Tensor Cores. Empieza con un perfil conservador:

    CAPTURE_WIDTH=960
    CAPTURE_HEIGHT=540
    CAPTURE_FPS=12
    YOLO_IMG_SIZE=512
    YOLO_INFERENCE_FPS=3
    YOLO_HALF=false

El motor captura a su ritmo configurado, pero limita las inferencias YOLO a 3 por segundo para no saturar la GPU. No actives FP16 por defecto en esta tarjeta; primero valida estabilidad y memoria. La decodificación NVDEC depende del códec/perfil de la señal y de la compilación de FFmpeg; si falla, desactiva USE_NVDEC y usa decodificación por software.

Si PyTorch indica que CUDA no está disponible o que la arquitectura sm_61 no está incluida en el paquete, instala una versión de PyTorch/CUDA compatible con Pascal. No asumas que cualquier rueda CUDA reciente admite GTX 1050.

## Operador y overlay

- Abre /overlay/ para el panel de operador y la selección de fuente.
- Selecciona Local o Visitante y un dorsal; pulsa Añadir jugador y toca el campo.
- Arrastra los marcadores para corregir posiciones.
- Pulsa Colocar balón y toca el campo para ubicarlo.
- Añade la URL /overlay/?view=obs como Browser Source en OBS.
- El estado manual se comparte por WebSocket mientras el servidor está ejecutándose; no es todavía persistencia en disco.

El radar manual usa coordenadas normalizadas de cancha. No se deben mezclar con los centros YOLO, que son coordenadas normalizadas de imagen. La transformación automática imagen-a-cancha requiere detección de líneas/puntos y homografía en etapas posteriores.

## Pruebas

    python -m unittest discover -s tests -v

## Seguridad del servidor

Por defecto el servidor escucha solo en localhost. No lo expongas a Internet sin autenticación, TLS, CORS restringido, protección de endpoints y validación del origen WebSocket. No compartas el archivo .env ni publiques tokens, cookies o URLs firmadas.
