import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from PIL import Image
import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.resource_manager import ResourceManager, resource_manager
from backend.engine import UpscalerEngine
from backend.server import UpscalerAPIHandler
from video_engine.ffmpeg_manager import get_ffmpeg_path, check_disk_space
from video_engine.video_job_manager import VideoJobManager


def _make_video(out_path: Path, w: int, h: int, dur: float = 0.4, fps: int = 10):
    ff = get_ffmpeg_path()
    cmd = [
        str(ff), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=duration={dur}:size={w}x{h}:rate={fps}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    assert res.returncode == 0, res.stderr


class TestResourceManager(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="imagine_lowres_"))
        cls.large_img = cls.tmp / "large_4k_src.jpg"
        Image.new("RGB", (2400, 1800), (40, 120, 200)).save(cls.large_img, "JPEG", quality=90)
        cls.vid_src = cls.tmp / "test_vid.mp4"
        _make_video(cls.vid_src, 640, 360, dur=0.4, fps=10)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_01_simulated_hardware_profiles(self):
        rm = ResourceManager()
        # 4GB RAM -> ultra_low
        p4 = rm.select_auto_profile({"total_gb": 4.0, "avail_gb": 1.2, "cores": 2, "vulkan_ready": False, "vram_gb": 0.0, "is_discrete": False})
        self.assertEqual(p4, "ultra_low")
        c4 = rm.get_effective_config({"resource_profile": "auto"}, {"total_gb": 4.0, "avail_gb": 1.2, "cores": 2, "vulkan_ready": False, "vram_gb": 0.0, "is_discrete": False})
        self.assertEqual(c4["effective_tile"], 64)
        self.assertEqual(c4["video_batch_size"], 2)
        self.assertEqual(c4["cpu_threads"], 1)

        # 8GB RAM + 2GB VRAM GPU -> low
        p8_2g = rm.select_auto_profile({"total_gb": 8.0, "avail_gb": 4.0, "cores": 4, "vulkan_ready": True, "vram_gb": 2.0, "is_discrete": True})
        self.assertEqual(p8_2g, "low")
        c8_2g = rm.get_effective_config({"resource_profile": "auto"}, {"total_gb": 8.0, "avail_gb": 4.0, "cores": 4, "vulkan_ready": True, "vram_gb": 2.0, "is_discrete": True})
        self.assertLessEqual(c8_2g["effective_tile"], 100)
        self.assertEqual(c8_2g["video_batch_size"], 4)

        # Integrated GPU -> low, tile capped at 64
        c_igpu = rm.get_effective_config({"resource_profile": "auto"}, {"total_gb": 16.0, "avail_gb": 10.0, "cores": 4, "vulkan_ready": True, "vram_gb": 0.0, "is_discrete": False})
        self.assertEqual(c_igpu["profile"], "low")
        self.assertEqual(c_igpu["effective_tile"], 64)

        # 4GB VRAM GPU + 16GB RAM -> balanced, tile 200
        c_4g = rm.get_effective_config({"resource_profile": "auto"}, {"total_gb": 16.0, "avail_gb": 10.0, "cores": 4, "vulkan_ready": True, "vram_gb": 4.0, "is_discrete": True})
        self.assertEqual(c_4g["profile"], "balanced")
        self.assertEqual(c_4g["effective_tile"], 200)

    def test_02_live_telemetry_and_api_resources(self):
        h = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
        h.path = "/api/resources"
        h.command = "GET"
        h.requestline = "GET /api/resources HTTP/1.1"
        h.request_version = "HTTP/1.1"
        h.headers = {}
        h.wfile = io.BytesIO()
        h.rfile = io.BytesIO()
        h._headers_buffer = []
        h.client_address = ("127.0.0.1", 12345)
        h.server = None
        h.do_GET()
        raw = h.wfile.getvalue()
        self.assertIn(b"200 OK", raw)
        data = json.loads(raw.split(b"\r\n\r\n", 1)[1].decode("utf-8"))
        self.assertGreater(data["app_ram_mb"], 0)
        self.assertIn(data["active_profile"], ("ultra_low", "low", "balanced", "performance"))

    def test_03_heavy_job_exclusivity(self):
        self.assertTrue(resource_manager.acquire_heavy_job("test_img"))
        self.assertFalse(resource_manager.acquire_heavy_job("test_vid"))
        resource_manager.release_heavy_job()
        self.assertTrue(resource_manager.acquire_heavy_job("test_vid"))
        resource_manager.release_heavy_job()

    def test_04_low_disk_space_guard(self):
        with self.assertRaises(RuntimeError):
            check_disk_space(self.tmp, required_bytes=100 * (1024 ** 4))  # 100 TB

    def test_05_memory_pressure_check(self):
        ok, avail_mb, rss_mb = resource_manager.check_memory_pressure(min_avail_mb=50.0)
        self.assertTrue(ok)
        self.assertGreater(avail_mb, 50.0)
        self.assertGreater(rss_mb, 10.0)

        low_ok, _, _ = resource_manager.check_memory_pressure(min_avail_mb=10_000_000.0)
        self.assertFalse(low_ok)

    def test_06_large_image_ultra_low_cpu_and_measurement(self):
        proc = psutil.Process(os.getpid())
        rss_before = proc.memory_info().rss / (1024 * 1024)
        eng = UpscalerEngine()
        t0 = time.time()
        res = eng.process_single_image(
            self.large_img,
            options={
                "output_folder": str(self.tmp / "out_img"),
                "mode": "cpu_only",
                "scale": 2,
                "resource_profile": "ultra_low",
                "low_resource_mode": True,
                "cpu_preference": "low",
            },
        )
        elapsed = time.time() - t0
        rss_after = proc.memory_info().rss / (1024 * 1024)
        self.assertTrue(res["success"])
        self.assertEqual(res["output_dims"], "4800x3600")
        print(f"\n[MEASURE] Image 2400x1800->4800x3600 (ultra_low): {elapsed:.2f}s, RSS {rss_before:.1f}->{rss_after:.1f} MB")

    def test_07_video_ultra_low_profile_measurement(self):
        proc = psutil.Process(os.getpid())
        rss_before = proc.memory_info().rss / (1024 * 1024)
        mgr = VideoJobManager()
        t0 = time.time()
        res = mgr.process_single_video(
            self.vid_src,
            options={
                "output_folder": str(self.tmp / "out_vid"),
                "mode": "cpu_only",
                "scale": 2,
                "target_resolution": "720p",
                "resource_profile": "ultra_low",
                "low_resource_mode": True,
                "cpu_preference": "low",
            },
        )
        elapsed = time.time() - t0
        rss_after = proc.memory_info().rss / (1024 * 1024)
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["output_dims"], "1280x720")
        print(f"\n[MEASURE] Video 640x360->1280x720 (ultra_low, batch=2): {elapsed:.2f}s, RSS {rss_before:.1f}->{rss_after:.1f} MB")


if __name__ == "__main__":
    unittest.main(verbosity=2)
