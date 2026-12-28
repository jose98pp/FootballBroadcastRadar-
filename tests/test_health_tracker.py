import unittest
import time
from engine.capture.health import CaptureHealth
from engine.tracking.iou_tracker import IoUTracker

class CaptureHealthTests(unittest.TestCase):
    def test_frames_report_healthy_and_count(self):
        h = CaptureHealth()
        base = time.monotonic(); h.frame(base); h.frame(base + 0.5); h.frame(base + 1.0)
        s = h.snapshot()
        self.assertEqual(s["total_frames"], 3)
        self.assertEqual(s["state"], "healthy")
        self.assertGreater(s["capture_fps"], 0)

    def test_reconnect_counter(self):
        h = CaptureHealth(); h.reconnect("test")
        self.assertEqual(h.snapshot()["reconnects"], 1)

class TrackerTests(unittest.TestCase):
    def test_id_persists_for_overlapping_detections(self):
        t = IoUTracker()
        d1 = {"label":"person","bbox":[.1,.1,.2,.3],"center":[.15,.2],"confidence":.9}
        d2 = {"label":"person","bbox":[.11,.1,.21,.3],"center":[.16,.2],"confidence":.9}
        first = t.update([d1], timestamp=10)
        second = t.update([d2], timestamp=11)
        self.assertEqual(first[0]["track_id"], second[0]["track_id"])

    def test_missing_track_is_retained_as_occluded(self):
        t = IoUTracker(max_missed=2)
        d = {"label":"person","bbox":[.1,.1,.2,.3],"center":[.15,.2],"confidence":.9}
        t.update([d], timestamp=10)
        tracks = t.update([], timestamp=11)
        self.assertEqual(tracks[0]["state"], "occluded")

if __name__ == "__main__":
    unittest.main()
