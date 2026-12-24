"""Frame processing loop: HLS capture plus optional YOLO proposals."""
from __future__ import annotations
import logging, threading, time
from config.settings import Settings
from engine.capture.hls_capture import HLSCapture
from engine.detection.yolo_detector import YOLODetector

log = logging.getLogger(__name__)

class AnalysisPipeline:
    def __init__(self, settings: Settings, publish):
        self.settings, self.publish = settings, publish
        self.capture = None
        self.thread = None
        self.running = False
        self.frames = 0
        self.last_frame_time = None
        self.error = None
        self.detector_state = "not_loaded"
        self._stop = threading.Event()

    def start(self):
        if self.running: return
        if not self.settings.hls_url.strip():
            self.error = "Falta HLS_URL en .env"
            return
        self._stop.clear()
        self.running = True
        self.error = None
        self.thread = threading.Thread(target=self._run, name="fbr-analysis", daemon=True)
        self.thread.start()

    def _run(self):
        detector = YOLODetector(self.settings.yolo_model,
                                self.settings.yolo_confidence,
                                self.settings.prefer_gpu_inference)
        self.detector_state = "active" if detector.enabled else "disabled"
        self.capture = HLSCapture(
            self.settings.hls_url, self.settings.ffmpeg_path,
            self.settings.capture_width, self.settings.capture_height,
            self.settings.capture_fps, self.settings.use_nvdec,
            self.settings.hls_transport,
        )
        try:
            for frame in self.capture.frames():
                if self._stop.is_set(): break
                self.frames += 1
                self.last_frame_time = time.time()
                detections = detector.predict(frame) if detector.enabled else []
                message = ("Captura y detección YOLO activas. Las cajas están en coordenadas de imagen."
                           if detector.enabled else
                           "Captura activa. Configura YOLO_MODEL con pesos locales para habilitar detecciones.")
                self.publish({
                    "type": "analysis_status", "running": True,
                    "frames": self.frames, "width": int(frame.shape[1]),
                    "height": int(frame.shape[0]), "decoder": self.capture.backend,
                    "timestamp": self.last_frame_time, "detections": detections,
                    "players": [], "ball": None, "confidence": 0.0,
                    "detector": self.detector_state, "shot": "unclassified",
                    "message": message,
                })
        except Exception as exc:
            self.error = str(exc)
            log.exception("Pipeline stopped")
            self.publish({"type": "analysis_status", "running": False,
                          "error": self.error, "detector": self.detector_state,
                          "message": self.error, "detections": []})
        finally:
            self.running = False

    def stop(self):
        self._stop.set()
        if self.capture: self.capture.stop()
        if self.thread and self.thread.is_alive(): self.thread.join(timeout=3)
        self.running = False

    def status(self):
        return {"running": self.running, "frames": self.frames,
                "decoder": self.capture.backend if self.capture else "stopped",
                "last_frame_at": self.last_frame_time, "error": self.error,
                "detector": self.detector_state}
