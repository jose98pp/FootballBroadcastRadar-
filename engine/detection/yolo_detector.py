"""Optional lightweight YOLO detector; coordinates are normalized to the source frame."""
from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger(__name__)


class YOLODetector:
    def __init__(
        self,
        weights: str,
        confidence: float = 0.35,
        prefer_gpu: bool = True,
        image_size: int = 512,
        half: bool = False,
    ):
        self.weights = weights
        self.confidence = confidence
        self.image_size = max(320, min(int(image_size), 1280))
        self.model = None
        self.device = "cpu"
        self.half = False

        if not weights or not Path(weights).is_file():
            log.info("YOLO disabled: set YOLO_MODEL to a local model file.")
            return

        try:
            import torch
            from ultralytics import YOLO

            use_cuda = bool(prefer_gpu and torch.cuda.is_available())
            self.device = 0 if use_cuda else "cpu"
            # FP16 is opt-in: GTX 1050 is Pascal and is not a Tensor Core GPU.
            self.half = bool(half and use_cuda)
            self.model = YOLO(weights)
            log.info(
                "YOLO ready: device=%s, imgsz=%s, half=%s",
                self.device, self.image_size, self.half,
            )
        except Exception:
            log.exception("Could not initialize YOLO detector")
            self.model = None

    @property
    def enabled(self) -> bool:
        return self.model is not None

    def predict(self, frame):
        if self.model is None:
            return []

        results = self.model.predict(
            source=frame,
            conf=self.confidence,
            device=self.device,
            imgsz=self.image_size,
            half=self.half,
            max_det=40,
            verbose=False,
        )
        output = []
        height, width = frame.shape[:2]

        for result in results:
            names = result.names
            if result.boxes is None:
                continue
            for box in result.boxes:
                class_id = int(box.cls.item())
                label = str(names.get(class_id, class_id)).lower()
                if label not in {"person", "sports ball", "ball"}:
                    continue
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                output.append({
                    "label": "ball" if label in {"sports ball", "ball"} else "person",
                    "confidence": round(float(box.conf.item()), 4),
                    "bbox": [
                        round(max(0.0, min(1.0, x1 / width)), 5),
                        round(max(0.0, min(1.0, y1 / height)), 5),
                        round(max(0.0, min(1.0, x2 / width)), 5),
                        round(max(0.0, min(1.0, y2 / height)), 5),
                    ],
                    "center": [
                        round(max(0.0, min(1.0, ((x1 + x2) / 2) / width)), 5),
                        round(max(0.0, min(1.0, ((y1 + y2) / 2) / height)), 5),
                    ],
                })
        return output
