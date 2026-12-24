"""Optional YOLO detector. It returns image-space boxes, not pitch coordinates."""
from __future__ import annotations
import logging
from pathlib import Path

log = logging.getLogger(__name__)

class YOLODetector:
    def __init__(self, weights: str, confidence: float = 0.35, prefer_gpu: bool = True):
        self.weights = weights
        self.confidence = confidence
        self.model = None
        self.device = "cpu"
        if not weights or not Path(weights).is_file():
            log.info("YOLO disabled: set YOLO_MODEL to a local model file.")
            return
        try:
            import torch
            from ultralytics import YOLO
            self.device = 0 if prefer_gpu and torch.cuda.is_available() else "cpu"
            self.model = YOLO(weights)
            log.info("YOLO loaded on device %s", self.device)
        except Exception:
            log.exception("Could not initialize YOLO detector")
            self.model = None

    @property
    def enabled(self) -> bool:
        return self.model is not None

    def predict(self, frame):
        if not self.model:
            return []
        results = self.model.predict(frame, conf=self.confidence, device=self.device,
                                     verbose=False, imgsz=640)
        output = []
        for result in results:
            names = result.names
            if result.boxes is None:
                continue
            for box in result.boxes:
                cls_id = int(box.cls.item())
                label = str(names.get(cls_id, cls_id)).lower()
                if label not in {"person", "sports ball", "ball"}:
                    continue
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                h, w = frame.shape[:2]
                output.append({
                    "label": "ball" if label in {"sports ball", "ball"} else "person",
                    "confidence": float(box.conf.item()),
                    "bbox": [round(x1/w, 5), round(y1/h, 5), round(x2/w, 5), round(y2/h, 5)],
                    "center": [round(((x1+x2)/2)/w, 5), round(((y1+y2)/2)/h, 5)],
                })
        return output
