"""Frame processing loop: selected HLS source plus throttled optional YOLO proposals."""
from __future__ import annotations

import logging
import threading
import time

from config.settings import Settings
from engine.capture.hls_capture import HLSCapture
from engine.detection.yolo_detector import YOLODetector

log = logging.getLogger(__name__)


class AnalysisPipeline:
    def __init__(self, settings: Settings, publish):
        self.settings = settings
        self.publish = publish
        self.capture = None
        self.thread = None
        self.running = False
        self.frames = 0
        self.inference_frames = 0
        self.last_frame_time = None
        self.error = None
        self.detector_state = "not_loaded"
        self.source_url = ""
        self._stop = threading.Event()
        self._lock = threading.Lock()

    def start(self, source_url: str | None = None):
        if self.running:
            return
        chosen = (source_url or self.settings.hls_url or "").strip()
        if not chosen:
            self.error = "Selecciona una fuente HLS compatible o configura HLS_URL en .env."
            return
        with self._lock:
            self.source_url = chosen
        self._stop.clear()
        self.running = True
        self.error = None
        self.thread = threading.Thread(target=self._run, name="fbr-analysis", daemon=True)
        self.thread.start()

    def _run(self):
        detector = YOLODetector(
            self.settings.yolo_model,
            self.settings.yolo_confidence,
            self.settings.prefer_gpu_inference,
            self.settings.yolo_img_size,
            self.settings.yolo_half,
        )
        self.detector_state = "active" if detector.enabled else "disabled"
        inference_interval = 1.0 / max(0.2, self.settings.yolo_inference_fps) if detector.enabled else 0.0
        last_inference = 0.0
        detections = []
        with self._lock:
            source_url = self.source_url

        try:
            self.capture = HLSCapture(
                source_url, self.settings.ffmpeg_path, self.settings.capture_width,
                self.settings.capture_height, self.settings.capture_fps,
                self.settings.use_nvdec, self.settings.hls_transport,
            )
            for frame in self.capture.frames():
                if self._stop.is_set():
                    break
                now = time.time()
                self.frames += 1
                self.last_frame_time = now
                if detector.enabled and now - last_inference >= inference_interval:
                    detections = detector.predict(frame)
                    last_inference = now
                    self.inference_frames += 1
                message = (
                    "YOLO activo: detecciones en coordenadas de imagen, no del campo."
                    if detector.enabled else
                    "Captura activa. Añade pesos YOLO locales para activar detecciones."
                )
                self.publish({
                    "type": "analysis_status", "running": True,
                    "frames": self.frames, "inference_frames": self.inference_frames,
                    "width": int(frame.shape[1]), "height": int(frame.shape[0]),
                    "decoder": self.capture.backend, "timestamp": now,
                    "detections": detections, "players": [], "ball": None,
                    "confidence": 0.0, "detector": self.detector_state,
                    "inference_fps_limit": self.settings.yolo_inference_fps,
                    "shot": "unclassified", "message": message,
                })
        except Exception as exc:
            self.error = str(exc)
            log.exception("Pipeline stopped")
            self.publish({
                "type": "analysis_status", "running": False, "error": self.error,
                "detector": self.detector_state, "message": self.error, "detections": [],
            })
        finally:
            self.running = False
            self.publish({"type": "analysis_status", "running": False,
                          "message": "Captura detenida.", "detector": self.detector_state})

    def stop(self):
        self._stop.set()
        if self.capture:
            self.capture.stop()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=3)
        self.running = False

    def status(self):
        return {
            "running": self.running, "frames": self.frames,
            "inference_frames": self.inference_frames,
            "decoder": self.capture.backend if self.capture else "stopped",
            "last_frame_at": self.last_frame_time, "error": self.error,
            "detector": self.detector_state,
            "source_configured": bool(self.source_url or self.settings.hls_url),
        }
