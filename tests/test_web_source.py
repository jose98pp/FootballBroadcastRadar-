import unittest
from unittest.mock import patch

from engine.capture.web_source import SourceInspectionError, _public_http_url, inspect_page


class WebSourceValidationTests(unittest.TestCase):
    def test_rejects_non_http_schemes(self):
        with self.assertRaises(SourceInspectionError):
            _public_http_url("file:///etc/passwd")

    def test_rejects_loopback_and_private_ip(self):
        for url in ("http://127.0.0.1/video.m3u8", "http://10.0.0.8/live", "http://localhost/"):
            with self.subTest(url=url), self.assertRaises(SourceInspectionError):
                _public_http_url(url)

    def test_accepts_public_ip_hls(self):
        self.assertEqual(_public_http_url("https://8.8.8.8/live.m3u8"), "https://8.8.8.8/live.m3u8")

    def test_direct_hls_is_detected_without_fetch(self):
        result = inspect_page("https://8.8.8.8/channel/live.m3u8?token=temporary")
        self.assertEqual(result["candidates"][0]["kind"], "hls")
        self.assertTrue(result["candidates"][0]["analyzable"])

    def test_rejects_credentials_in_url(self):
        with self.assertRaises(SourceInspectionError):
            _public_http_url("https://user:pass@8.8.8.8/live.m3u8")


if __name__ == "__main__":
    unittest.main()
