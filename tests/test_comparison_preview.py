import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.engine import UpscalerEngine
from backend.server import UpscalerAPIHandler


def _fetch_preview_image(file_path: Path):
    enc = quote(str(file_path))
    h = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
    h.path = f"/api/preview?path={enc}"
    h.command = "GET"
    h.requestline = f"GET {h.path} HTTP/1.1"
    h.request_version = "HTTP/1.1"
    h.headers = {}
    h.wfile = io.BytesIO()
    h.rfile = io.BytesIO()
    h._headers_buffer = []
    h.client_address = ("127.0.0.1", 12345)
    h.server = None
    h.do_GET()
    raw = h.wfile.getvalue()
    head, body = raw.split(b"\r\n\r\n", 1)
    img = Image.open(io.BytesIO(body))
    img.load()
    return head.decode("utf-8", errors="replace"), body, img


class TestComparisonPreview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="imagine_cmp_"))
        cls.out_dir = cls.tmp / "out"
        cls.engine = UpscalerEngine()

        cls.sq_1254 = cls.tmp / "sq_1254.png"
        Image.new("RGB", (1254, 1254), (35, 110, 210)).save(cls.sq_1254, "PNG")

        cls.land_1080 = cls.tmp / "land_1920x1080.jpg"
        Image.new("RGB", (1920, 1080), (180, 75, 45)).save(cls.land_1080, "JPEG", quality=92)

        cls.port_1080 = cls.tmp / "port_1080x1920.png"
        Image.new("RGB", (1080, 1920), (50, 170, 120)).save(cls.port_1080, "PNG")

        cls.alpha_png = cls.tmp / "alpha_1000.png"
        rgba = Image.new("RGBA", (1000, 1000), (0, 0, 0, 0))
        for x in range(250, 750):
            for y in range(250, 750):
                rgba.putpixel((x, y), (73, 105, 232, 255))
        rgba.save(cls.alpha_png, "PNG")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_1254_square_ai_upscale_and_preview_alignment(self):
        res = self.engine.process_single_image(
            self.sq_1254,
            options={"output_folder": str(self.out_dir), "mode": "hybrid", "scale": 2, "tile": 128},
        )
        self.assertTrue(res["success"])
        self.assertEqual(res["output_dims"], "2508x2508")
        out_path = Path(res["target_path"])
        self.assertTrue(out_path.exists())

        head_b, bytes_b, img_b = _fetch_preview_image(self.sq_1254)
        head_a, bytes_a, img_a = _fetch_preview_image(out_path)
        self.assertIn("no-cache", head_a.lower())
        self.assertNotEqual(bytes_b, bytes_a)
        # Aspect ratios must match identically for aligned BoxFit.contain rendering
        self.assertAlmostEqual(img_b.width / img_b.height, img_a.width / img_a.height, places=3)

    def test_02_1920x1080_to_4k_preview_alignment(self):
        res = self.engine.process_single_image(
            self.land_1080,
            options={"output_folder": str(self.out_dir), "mode": "cpu_only", "scale": 2},
        )
        self.assertEqual(res["output_dims"], "3840x2160")
        _, _, img_b = _fetch_preview_image(self.land_1080)
        _, _, img_a = _fetch_preview_image(Path(res["target_path"]))
        self.assertAlmostEqual(img_b.width / img_b.height, 16 / 9, places=2)
        self.assertAlmostEqual(img_a.width / img_a.height, 16 / 9, places=2)

    def test_03_portrait_preview_alignment(self):
        res = self.engine.process_single_image(
            self.port_1080,
            options={"output_folder": str(self.out_dir), "mode": "cpu_only", "scale": 2},
        )
        self.assertEqual(res["output_dims"], "2160x3840")
        _, _, img_b = _fetch_preview_image(self.port_1080)
        _, _, img_a = _fetch_preview_image(Path(res["target_path"]))
        self.assertAlmostEqual(img_b.width / img_b.height, 9 / 16, places=2)
        self.assertAlmostEqual(img_a.width / img_a.height, 9 / 16, places=2)

    def test_04_transparent_png_preview_preserves_alpha(self):
        head, _, img_p = _fetch_preview_image(self.alpha_png)
        self.assertIn("image/png", head.lower())
        self.assertEqual(img_p.mode, "RGBA")


if __name__ == "__main__":
    unittest.main(verbosity=2)
