import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from video_engine.ffmpeg_manager import get_ffmpeg_path, get_ffmpeg_capabilities
from video_engine.video_inspector import inspect_video, calculate_target_dimensions
from video_engine.video_job_manager import VideoJobManager
from backend.server import UpscalerAPIHandler
from backend.storage import load_video_history


def _make_test_video(
    out_path: Path,
    width: int,
    height: int,
    duration_sec: float = 0.4,
    fps: int = 10,
    with_audio: bool = True,
    codec: str = "libx264",
):
    ffmpeg_exe = get_ffmpeg_path()
    assert ffmpeg_exe is not None, "FFmpeg binary must be available for tests"
    cmd = [
        str(ffmpeg_exe), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", f"testsrc=duration={duration_sec}:size={width}x{height}:rate={fps}",
    ]
    if with_audio:
        cmd.extend(["-f", "lavfi", "-i", f"sine=frequency=440:duration={duration_sec}"])
    cmd.extend(["-c:v", codec, "-pix_fmt", "yuv420p"])
    if with_audio:
        cmd.extend(["-c:a", "aac", "-shortest"])
    cmd.append(str(out_path))
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, f"Failed creating test video {out_path}: {res.stderr}"


def _create_mock_handler(method: str, path: str, headers: dict = None):
    handler = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
    handler.path = path
    handler.command = method
    handler.requestline = f"{method} {path} HTTP/1.1"
    handler.request_version = "HTTP/1.1"
    handler.headers = headers or {}
    handler.wfile = io.BytesIO()
    handler.rfile = io.BytesIO()
    handler._headers_buffer = []
    handler.client_address = ("127.0.0.1", 12345)
    handler.server = None
    return handler


class TestVideoEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = Path(tempfile.mkdtemp(prefix="imagine_vid_test_"))
        cls.mp4_720p = cls.tmp_dir / "sample_720p.mp4"
        cls.mov_480p = cls.tmp_dir / "sample_480p.mov"
        cls.mkv_480p = cls.tmp_dir / "sample_480p.mkv"
        cls.mp4_1080p = cls.tmp_dir / "sample_1080p.mp4"
        cls.mp4_batch1 = cls.tmp_dir / "batch_1.mp4"
        cls.mp4_batch2 = cls.tmp_dir / "batch_2.mp4"

        _make_test_video(cls.mp4_720p, 1280, 720, duration_sec=0.3, fps=10, with_audio=True)
        _make_test_video(cls.mov_480p, 640, 480, duration_sec=0.3, fps=10, with_audio=True)
        _make_test_video(cls.mkv_480p, 640, 480, duration_sec=0.3, fps=10, with_audio=True)
        _make_test_video(cls.mp4_1080p, 1920, 1080, duration_sec=0.2, fps=10, with_audio=True)
        _make_test_video(cls.mp4_batch1, 320, 240, duration_sec=0.3, fps=10, with_audio=True)
        _make_test_video(cls.mp4_batch2, 320, 240, duration_sec=0.3, fps=10, with_audio=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def test_01_ffmpeg_capabilities(self):
        caps = get_ffmpeg_capabilities()
        self.assertTrue(caps["ffmpeg_available"])
        self.assertTrue(caps["encoders"]["libx264"])

    def test_02_import_mp4_mov_mkv_and_metadata(self):
        m_mp4 = inspect_video(self.mp4_720p)
        self.assertEqual(m_mp4["width"], 1280)
        self.assertEqual(m_mp4["height"], 720)
        self.assertTrue(m_mp4["has_audio"])
        self.assertGreater(m_mp4["duration_seconds"], 0.1)
        self.assertGreater(m_mp4["fps"], 0)

        m_mov = inspect_video(self.mov_480p)
        self.assertEqual(m_mov["format"], "MOV")
        self.assertEqual(m_mov["width"], 640)

        m_mkv = inspect_video(self.mkv_480p)
        self.assertEqual(m_mkv["format"], "MKV")
        self.assertEqual(m_mkv["width"], 640)

        demo = ROOT / "onepiece_demo.mp4"
        if demo.exists():
            m_demo = inspect_video(demo)
            self.assertEqual(m_demo["width"], 640)
            self.assertEqual(m_demo["height"], 480)
            self.assertTrue(m_demo["has_audio"])

    def test_03_dimension_calculation(self):
        self.assertEqual(calculate_target_dimensions(1280, 720, 2, "1080p"), (1920, 1080))
        self.assertEqual(calculate_target_dimensions(1920, 1080, 2, "4k"), (3840, 2160))
        self.assertEqual(calculate_target_dimensions(640, 480, 2, "original"), (1280, 960))

    def test_04_video_preview_range_and_frame_seek(self):
        from urllib.parse import quote
        enc = quote(str(self.mp4_720p))
        h = _create_mock_handler("GET", f"/api/video-preview?path={enc}", headers={"Range": "bytes=0-1023"})
        h.do_GET()
        raw = h.wfile.getvalue()
        self.assertIn(b"206 Partial Content", raw)
        self.assertIn(b"Accept-Ranges: bytes", raw)

        h2 = _create_mock_handler("GET", f"/api/video-frame?path={enc}&time=0.1")
        h2.do_GET()
        raw2 = h2.wfile.getvalue()
        self.assertIn(b"200 OK", raw2)
        self.assertIn(b"image/jpeg", raw2)

    def test_05_ai_upscale_720p_to_1080p_with_gpu_and_audio_sync(self):
        mgr = VideoJobManager()
        out_dir = self.tmp_dir / "out_720_1080"
        res = mgr.process_single_video(
            self.mp4_720p,
            options={
                "output_folder": str(out_dir),
                "mode": "hybrid",
                "model": "realesr-animevideov3",
                "scale": 2,
                "target_resolution": "1080p",
                "tile": 128,
                "audio_mode": "copy",
                "codec": "h264",
                "output_format": "mp4",
                "batch_size": 2,
            },
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["output_dims"], "1920x1080")
        out_meta = inspect_video(res["output_path"])
        self.assertEqual(out_meta["width"], 1920)
        self.assertEqual(out_meta["height"], 1080)
        self.assertTrue(out_meta["has_audio"])
        self.assertAlmostEqual(out_meta["duration_seconds"], 0.3, delta=0.25)

    def test_06_ai_upscale_1080p_to_4k(self):
        mgr = VideoJobManager()
        out_dir = self.tmp_dir / "out_1080_4k"
        res = mgr.process_single_video(
            self.mp4_1080p,
            options={
                "output_folder": str(out_dir),
                "mode": "hybrid",
                "model": "realesr-animevideov3",
                "scale": 2,
                "target_resolution": "4k",
                "tile": 128,
                "audio_mode": "aac",
                "codec": "h264",
                "output_format": "mp4",
                "batch_size": 2,
            },
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["output_dims"], "3840x2160")
        out_meta = inspect_video(res["output_path"])
        self.assertEqual(out_meta["width"], 3840)
        self.assertEqual(out_meta["height"], 2160)
        self.assertTrue(out_meta["has_audio"])

    def test_07_cpu_fallback_and_filters(self):
        mgr = VideoJobManager()
        out_dir = self.tmp_dir / "out_cpu"
        res = mgr.process_single_video(
            self.mov_480p,
            options={
                "output_folder": str(out_dir),
                "mode": "cpu_only",
                "scale": 2,
                "target_resolution": "original",
                "noise_reduction": 25,
                "sharpening": 30,
                "deblocking": True,
                "audio_mode": "copy",
                "output_format": "mkv",
            },
        )
        self.assertEqual(res["status"], "success")
        self.assertEqual(res["output_dims"], "1280x960")
        self.assertTrue(Path(res["output_path"]).exists())

    def test_08_cancellation(self):
        mgr = VideoJobManager()
        out_dir = self.tmp_dir / "out_cancel"
        long_vid = self.tmp_dir / "long_cancel.mp4"
        _make_test_video(long_vid, 640, 480, duration_sec=3.0, fps=10, with_audio=False)

        def _cancel_soon():
            time.sleep(0.35)
            mgr.cancel()

        t = threading.Thread(target=_cancel_soon, daemon=True)
        t.start()
        with self.assertRaises(InterruptedError):
            mgr.process_single_video(
                long_vid,
                options={"output_folder": str(out_dir), "mode": "cpu_only", "scale": 2, "batch_size": 2},
            )
        t.join(timeout=2)
        if out_dir.exists():
            self.assertEqual(len(list(out_dir.glob("*.mp4"))), 0)

    def test_09_batch_video_processing_and_history(self):
        mgr = VideoJobManager()
        out_dir = self.tmp_dir / "out_batch"
        res = mgr.process_batch_videos(
            [str(self.mp4_batch1), str(self.mp4_batch2)],
            options={
                "output_folder": str(out_dir),
                "mode": "cpu_only",
                "scale": 2,
                "target_resolution": "original",
                "batch_size": 2,
            },
        )
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["success"], 2)
        self.assertEqual(res["failed"], 0)
        hist = load_video_history()
        self.assertGreaterEqual(len(hist), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
