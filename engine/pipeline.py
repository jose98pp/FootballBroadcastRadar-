"""Frame processing loop with bounded health metrics and persistent lightweight tracks."""
from __future__ import annotations

import logging
import threading
import time

from config.settings import Settings
from engine.capture.hls_capture import HLSCapture
from engine.capture.health import CaptureHealth
from engine.detection.yolo_detector import YOLODetector
from engine.tracking.iou_tracker import IoUTracker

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
        self.health = CaptureHealth()
        self.tracker = IoUTracker(iou_threshold=0.25, max_missed=8)

    def start(self, source_url: str | None = None):
        if self.running:
            return
        chosen = (source_url or self.settings.hls_url or "").strip()
        if not chosen:
            self.error = "Selecciona una fuente multimedia compatible o configura HLS_URL en .env."
            return
        with self._lock:
            self.source_url = chosen
        self._stop.clear()
        self.running = True
        self.error = None
        self.health = CaptureHealth()
        self.tracker.reset()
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
        tracks = []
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
                self.health.frame()
                if detector.enabled and now - last_inference >= inference_interval:
                    detections = detector.predict(frame)
                    tracks = self.tracker.update(detections, timestamp=now)
                    last_inference = now
                    self.inference_frames += 1
                message = (
                    "YOLO y tracking IoU activos; IDs temporales, no reidentificación biométrica."
                    if detector.enabled else
                    "Captura activa. Añade pesos YOLO locales para activar detección y tracking."
                )
                self.publish({
                    "type": "analysis_status", "running": True,
                    "frames": self.frames, "inference_frames": self.inference_frames,
                    "width": int(frame.shape[1]), "height": int(frame.shape[0]),
                    "decoder": self.capture.backend, "timestamp": now,
                    "detections": detections, "tracks": tracks,
                    "players": [], "ball": None, "confidence": 0.0,
                    "detector": self.detector_state,
                    "inference_fps_limit": self.settings.yolo_inference_fps,
                    "capture_health": self.health.snapshot(),
                    "shot": "unclassified", "message": message,
                })
        except Exception as exc:
            self.error = str(exc)
            self.health.reconnect(self.error)
            log.exception("Pipeline stopped")
            self.publish({
                "type": "analysis_status", "running": False, "error": self.error,
                "detector": self.detector_state, "capture_health": self.health.snapshot(),
                "message": self.error, "detections": [], "tracks": [],
            })
        finally:
            self.running = False
            self.publish({"type": "analysis_status", "running": False,
                          "capture_health": self.health.snapshot(),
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
            "capture_health": self.health.snapshot(),
            "source_configured": bool(self.source_url or self.settings.hls_url),
        }
