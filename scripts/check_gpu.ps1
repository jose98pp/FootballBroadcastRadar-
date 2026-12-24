Write-Host "=== NVIDIA GPU ==="
try { nvidia-smi } catch { Write-Warning "No se encontró nvidia-smi. Instala o actualiza el driver NVIDIA." }
Write-Host "`n=== FFmpeg hardware acceleration ==="
try { ffmpeg -hide_banner -hwaccels } catch { Write-Warning "FFmpeg no está en PATH." }
Write-Host "`n=== Python / PyTorch CUDA ==="
python -c "import torch; print('PyTorch:',torch.__version__); print('CUDA disponible:',torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'Sin GPU CUDA disponible')" 2>$null
