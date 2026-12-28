import asyncio
import unittest

from engine.capture.browser_source import inspect_page_dynamic
from engine.capture.web_source import SourceInspectionError


class BrowserSourceInspectorTests(unittest.TestCase):
    def test_direct_hls_does_not_require_playwright(self):
        result = asyncio.run(inspect_page_dynamic("https://8.8.8.8/live/index.m3u8"))
        self.assertEqual(result["candidates"][0]["kind"], "hls")

    def test_direct_mp4_does_not_require_playwright(self):
        result = asyncio.run(inspect_page_dynamic("https://8.8.8.8/video.mp4"))
        self.assertEqual(result["candidates"][0]["kind"], "video")

    def test_rejects_private_page_before_launching_browser(self):
        with self.assertRaises(SourceInspectionError):
            asyncio.run(inspect_page_dynamic("http://127.0.0.1/stream"))


if __name__ == "__main__":
    unittest.main()
