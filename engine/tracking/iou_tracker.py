"""Lightweight IoU tracker. IDs are temporary and do not claim biometric re-identification."""
from __future__ import annotations
import math
import time

def _iou(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    x1, y1, x2, y2 = max(ax1,bx1), max(ay1,by1), min(ax2,bx2), min(ay2,by2)
    inter = max(0.0,x2-x1) * max(0.0,y2-y1)
    aa = max(0.0,ax2-ax1) * max(0.0,ay2-ay1)
    ba = max(0.0,bx2-bx1) * max(0.0,by2-by1)
    union = aa + ba - inter
    return inter / union if union > 0 else 0.0

class IoUTracker:
    def __init__(self, iou_threshold=0.25, max_missed=8):
        self.iou_threshold = float(iou_threshold)
        self.max_missed = int(max_missed)
        self.next_id = 1
        self.tracks = {}

    def update(self, detections, timestamp=None):
        now = timestamp if timestamp is not None else time.time()
        valid = [d for d in detections if isinstance(d, dict) and
                 isinstance(d.get("bbox"), list) and len(d["bbox"]) == 4]
        used_tracks, used_dets = set(), set()
        pairs = []
        for tid, track in self.tracks.items():
            for idx, det in enumerate(valid):
                if track["label"] != det.get("label", "person"):
                    continue
                score = _iou(track["bbox"], det["bbox"])
                if score >= self.iou_threshold:
                    pairs.append((score, tid, idx))
        for score, tid, idx in sorted(pairs, reverse=True):
            if tid in used_tracks or idx in used_dets:
                continue
            det = valid[idx]
            track = self.tracks[tid]
            track.update({"bbox": det["bbox"], "center": det.get("center"),
                          "confidence": det.get("confidence", 0.0),
                          "last_seen": now, "missed": 0, "state": "visible"})
            used_tracks.add(tid); used_dets.add(idx)
        for idx, det in enumerate(valid):
            if idx in used_dets:
                continue
            tid = self.next_id
            self.next_id += 1
            self.tracks[tid] = {
                "track_id": tid, "label": det.get("label", "person"),
                "bbox": det["bbox"], "center": det.get("center"),
                "confidence": det.get("confidence", 0.0),
                "first_seen": now, "last_seen": now, "missed": 0,
                "state": "visible", "source": "ai",
            }
            used_tracks.add(tid)
        for tid, track in list(self.tracks.items()):
            if tid not in used_tracks and track["last_seen"] != now:
                track["missed"] += 1
                track["state"] = "occluded" if track["missed"] <= self.max_missed else "lost"
            if track["missed"] > self.max_missed:
                del self.tracks[tid]
        return [dict(t) for t in self.tracks.values()]

    def reset(self):
        self.tracks.clear()
        self.next_id = 1
