"""Bounded capture-health metrics for the live analysis pipeline."""
from __future__ import annotations
from collections import deque
import time

class CaptureHealth:
    def __init__(self, window_seconds: float = 10.0):
        self.window_seconds = max(2.0, float(window_seconds))
        self.frames = deque()
        self.started_at = time.monotonic()
        self.last_frame_at = None
        self.total_frames = 0
        self.reconnects = 0
        self.last_error = None

    def frame(self, timestamp: float | None = None):
        now = timestamp if timestamp is not None else time.monotonic()
        self.frames.append(now)
        self.last_frame_at = now
        self.total_frames += 1
        self.last_error = None
        self._trim(now)

    def reconnect(self, error: str | None = None):
        self.reconnects += 1
        self.last_error = str(error)[:300] if error else "Se perdió la señal; intentando reconectar."

    def _trim(self, now):
        while self.frames and now - self.frames[0] > self.window_seconds:
            self.frames.popleft()

    def snapshot(self):
        now = time.monotonic()
        self._trim(now)
        fps = 0.0
        if len(self.frames) > 1:
            span = max(0.001, self.frames[-1] - self.frames[0])
            fps = (len(self.frames) - 1) / span
        age = None if self.last_frame_at is None else max(0.0, now - self.last_frame_at)
        if age is None:
            state = "waiting"
        elif age > 8:
            state = "disconnected"
        elif age > 3:
            state = "degraded"
        else:
            state = "healthy"
        return {
            "state": state, "capture_fps": round(fps, 2),
            "seconds_since_frame": round(age, 2) if age is not None else None,
            "total_frames": self.total_frames, "reconnects": self.reconnects,
            "last_error": self.last_error,
        }
