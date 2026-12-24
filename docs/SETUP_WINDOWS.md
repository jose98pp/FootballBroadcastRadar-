# Instalación en Windows + NVIDIA

## Requisitos
- Windows 10/11 de 64 bits.
- Driver NVIDIA actualizado.
- Python 3.11.
- FFmpeg reciente compilado con soporte CUDA/NVDEC para la GPU instalada.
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

Edita .env y coloca la URL HLS en HLS_URL. No compartas el archivo ni subas tokens al repositorio.

## PyTorch con CUDA

Instala PyTorch con el comando vigente para tu versión de CUDA desde:
https://pytorch.org/get-started/locally/

Verifica:

    python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"

## Ejecutar

    uvicorn server.main:app --host 127.0.0.1 --port 8765

Abre http://127.0.0.1:8765/overlay/ y consulta http://127.0.0.1:8765/api/status.

Por defecto el servidor escucha sólo en localhost. No lo expongas a Internet sin autenticación, TLS y protección de credenciales. Mantén las URL HLS privadas en .env.


## Perfil recomendado para GTX 1050

La GTX 1050 pertenece a la arquitectura Pascal (compute capability 6.1) y no tiene Tensor Cores. Empieza con un perfil conservador:

    CAPTURE_WIDTH=960
    CAPTURE_HEIGHT=540
    CAPTURE_FPS=12
    YOLO_IMG_SIZE=512
    YOLO_INFERENCE_FPS=3
    YOLO_HALF=false

El motor captura a su ritmo configurado, pero limita las inferencias YOLO a 3 por segundo para no saturar la GPU. No actives FP16 por defecto en esta tarjeta; primero valida estabilidad y memoria. La decodificación NVDEC depende del códec/perfil de la señal y de la compilación de FFmpeg; si falla, desactiva USE_NVDEC y usa decodificación por software.

Comprueba la GPU y CUDA:

    nvidia-smi
    python -c "import torch; print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU')"

Si PyTorch indica que CUDA no está disponible o que la arquitectura sm_61 no está incluida en el paquete, instala una versión de PyTorch/CUDA compatible con Pascal. No asumas que cualquier rueda CUDA reciente admite GTX 1050.

## Operador y overlay

- Abre /overlay/ para el panel de operador.
- Selecciona Local o Visitante y un dorsal; pulsa Añadir jugador y toca el campo.
- Arrastra los marcadores para corregir posiciones.
- Pulsa Colocar balón y toca el campo para ubicarlo.
- Añade la URL /overlay/?view=obs como Browser Source en OBS.
- El estado manual se comparte por WebSocket mientras el servidor está ejecutándose; no es todavía persistencia en disco.

El radar manual usa coordenadas normalizadas de cancha. No se deben mezclar con los centros YOLO, que son coordenadas normalizadas de imagen. La transformación automática imagen-a-cancha requiere una etapa posterior de detección de líneas/puntos y homografía.
