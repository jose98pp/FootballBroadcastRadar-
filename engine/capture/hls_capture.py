"""Low-latency HLS reader using FFmpeg; attempts NVDEC then falls back to software decode."""
from __future__ import annotations
import logging
import shutil
import subprocess
import threading
import time
from typing import Iterator
import numpy as np

log = logging.getLogger(__name__)

class HLSCapture:
    def __init__(self, url: str, ffmpeg: str = "ffmpeg", width: int = 960,
                 height: int = 540, fps: int = 12, use_nvdec: bool = True,
                 transport: str = "tcp"):
        self.url, self.ffmpeg = url, ffmpeg
        self.width, self.height, self.fps = width, height, fps
        self.use_nvdec, self.transport = use_nvdec, transport
        self.process: subprocess.Popen | None = None
        self.backend = "stopped"
        self.last_frame_at: float | None = None
        self.reconnects = 0
        self.last_error: str | None = None
        self._stop = threading.Event()

    def _command(self, nvdec: bool) -> list[str]:
        cmd = [self.ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin"]
        if nvdec:
            cmd += ["-hwaccel", "cuda", "-hwaccel_output_format", "cuda"]
        cmd += ["-fflags", "nobuffer", "-flags", "low_delay",
                "-reconnect", "1", "-reconnect_streamed", "1",
                "-reconnect_delay_max", "3", "-rw_timeout", "15000000",
                "-user_agent", "FootballBroadcastRadar/0.1",
                "-i", self.url, "-an", "-sn", "-dn"]
        if nvdec:
            cmd += ["-vf", f"scale_cuda={self.width}:{self.height},hwdownload,format=nv12,format=bgr24"]
        else:
            cmd += ["-vf", f"scale={self.width}:{self.height}:flags=fast_bilinear,format=bgr24"]
        cmd += ["-r", str(self.fps), "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"]
        return cmd

    def _start(self, nvdec: bool) -> None:
        if not shutil.which(self.ffmpeg) and not (__import__("os").path.isfile(self.ffmpeg)):
            raise RuntimeError(f"No se encuentra FFmpeg: {self.ffmpeg}. Instálalo y añádelo al PATH.")
        self.process = subprocess.Popen(self._command(nvdec), stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=10**7)
        self.backend = "nvdec" if nvdec else "software"

    def frames(self) -> Iterator[np.ndarray]:
        if not self.url.strip():
            raise RuntimeError("Configura HLS_URL en el archivo .env.")
        frame_bytes = self.width * self.height * 3
        retry_delay = 1.0
        while not self._stop.is_set():
            use_gpu = self.use_nvdec
            try:
                self._start(use_gpu)
                assert self.process and self.process.stdout
                while not self._stop.is_set():
                    raw = self.process.stdout.read(frame_bytes)
                    if len(raw) != frame_bytes:
                        raise RuntimeError("La señal HLS se interrumpió o FFmpeg no pudo decodificar un fotograma.")
                    self.last_frame_at = time.time()
                    retry_delay = 1.0
                    yield np.frombuffer(raw, dtype=np.uint8).reshape((self.height, self.width, 3)).copy()
            except (OSError, RuntimeError) as exc:
                self.last_error = str(exc)[:300]
                self.reconnects += 1
                log.warning("Captura %s falló: %s", self.backend, exc)
                if use_gpu and not self._stop.is_set():
                    log.info("Reintentando HLS con decodificación por CPU.")
                    self.use_nvdec = False
                else:
                    self._stop.wait(retry_delay)
                    retry_delay = min(30.0, retry_delay * 2.0)
            finally:
                self._terminate()
            if self._stop.is_set():
                break

    def _terminate(self) -> None:
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=2)
            except Exception:
                try: self.process.kill()
                except Exception: pass
            self.process = None

    def stop(self) -> None:
        self._stop.set()
        self._terminate()
