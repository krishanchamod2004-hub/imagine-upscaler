import hashlib
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.server import UpscalerAPIHandler


def _mock_get(path: str):
    h = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
    h.path = path
    h.command = "GET"
    h.requestline = f"GET {path} HTTP/1.1"
    h.request_version = "HTTP/1.1"
    h.headers = {}
    h.wfile = io.BytesIO()
    h.rfile = io.BytesIO()
    h._headers_buffer = []
    h.client_address = ("127.0.0.1", 12345)
    h.server = None
    h.do_GET()
    return h.wfile.getvalue()


class TestImagineWebsite(unittest.TestCase):
    def test_01_website_files_and_required_content(self):
        web_dir = ROOT / "website"
        for rel in ["index.html", "styles.css", "app.js", "release.json", "assets/demo-before.jpg", "assets/demo-after.jpg"]:
            self.assertTrue((web_dir / rel).exists(), f"Missing website file: {rel}")

        html = (web_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("AI-Powered <span>Image &amp; Video</span> Upscaling.", html)
        self.assertIn("Transform Every Pixel. Elevate Every Frame.", html)
        self.assertIn("Bring Every Image Into Focus.", html)
        self.assertIn("Every Frame. Sharper Than Ever.", html)
        self.assertIn("Get IMAGINE for Windows", html)
        self.assertIn("DOWNLOAD FOR WINDOWS", html)
        self.assertIn("Demonstration Example", html)
        self.assertIn("sui-header", html)
        self.assertIn("studio-frame", html)
        self.assertNotIn("GTX 970", html)

        css = (web_dir / "styles.css").read_text(encoding="utf-8")
        for desktop_hex in ["#F4F7FC", "#192957", "#4969E8", "#8278E9", "#00AD83", "#E2E8F0", "#FFFFFF"]:
            self.assertIn(desktop_hex, css, f"Missing desktop theme color {desktop_hex} in styles.css")
        for off_brand_hex in ["#00e5ff", "#040712", "#7c4dff"]:
            self.assertNotIn(off_brand_hex, css.lower(), f"Found off-brand color {off_brand_hex} in styles.css")

    def test_02_website_static_routes(self):
        raw_html = _mock_get("/website/")
        self.assertIn(b"200 OK", raw_html)
        self.assertIn(b"text/html", raw_html)
        self.assertIn(b"IMAGINE", raw_html)

        raw_css = _mock_get("/website/styles.css")
        self.assertIn(b"200 OK", raw_css)
        self.assertIn(b"text/css", raw_css)

        raw_js = _mock_get("/website/app.js")
        self.assertIn(b"200 OK", raw_js)

        raw_img = _mock_get("/website/assets/demo-after.jpg")
        self.assertIn(b"200 OK", raw_img)
        self.assertIn(b"image/jpeg", raw_img)

    def test_03_release_metadata_and_checksum(self):
        raw = _mock_get("/api/website/release")
        self.assertIn(b"200 OK", raw)
        body = raw.split(b"\r\n\r\n", 1)[1]
        data = json.loads(body.decode("utf-8"))
        self.assertTrue(data["available"])
        self.assertEqual(data["product"], "IMAGINE")
        self.assertEqual(data["version"], "2.0.0")
        self.assertEqual(data["download_url"], "/api/website/download")
        self.assertEqual(len(data["sha256"]), 64)

        zip_path = ROOT / "dist" / "installer" / "IMAGINE-Windows-x64-Setup.zip"
        self.assertTrue(zip_path.exists())
        self.assertEqual(data["file_size_bytes"], zip_path.stat().st_size)

    def test_04_real_installer_download_headers(self):
        zip_path = ROOT / "dist" / "installer" / "IMAGINE-Windows-x64-Setup.zip"
        # Verify download handler headers and initial ZIP signature without buffering 400MB twice
        h = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
        h.path = "/api/website/download"
        h.command = "GET"
        h.requestline = "GET /api/website/download HTTP/1.1"
        h.request_version = "HTTP/1.1"
        h.headers = {}

        class _HeadCapture(io.BytesIO):
            def write(self, b):
                if self.tell() < 4096:
                    return super().write(b[:4096])
                raise BrokenPipeError("Stop after header/magic verification")

        h.wfile = _HeadCapture()
        h.rfile = io.BytesIO()
        h._headers_buffer = []
        h.client_address = ("127.0.0.1", 12345)
        h.server = None
        h.do_GET()

        out = h.wfile.getvalue()
        self.assertIn(b"200 OK", out)
        self.assertIn(b"application/zip", out)
        self.assertIn(f"Content-Length: {zip_path.stat().st_size}".encode(), out)
        self.assertIn(b"PK\x03\x04", out)  # Valid ZIP magic bytes

    def test_05_desktop_root_preserved(self):
        raw = _mock_get("/")
        self.assertIn(b"200 OK", raw)
        self.assertIn(b"flutter_bootstrap.js", raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)
