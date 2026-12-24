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
