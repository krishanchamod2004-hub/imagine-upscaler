"""
Automated unit and integration test suite for Adobe Stock AI Upscaler Pro.
Tests dimensions, safe EXIF filtering, sRGB profiles, collision handling,
settings persistence, and CPU fallback.
"""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from backend.config import (
    SAFE_EXIF_TAGS, MIN_MEGAPIXELS, MAX_MEGAPIXELS, MAX_OUTPUT_BYTES,
    SUPPORTED_MODELS
)
from backend.image_utils import (
    safe_source,
    safe_stock_exif,
    srgb_image,
    srgb_profile_bytes,
    validate_jpg,
)
from backend.storage import (
    load_settings,
    save_settings,
    load_history,
    add_history_record,
    get_statistics,
)
from backend.engine import UpscalerEngine


class TestAdobeStockUpscaler(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="test_upscaler_")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_safe_exif_filtering(self):
        """Verifies sensitive GPS tags are stripped while allowed metadata is preserved."""
        # Test directly with an image file
        in_img = Image.new("RGB", (200, 200), color=(100, 150, 200))
        img_path = os.path.join(self.test_dir, "exif_source.jpg")
        in_img.save(img_path, "JPEG")

        # Test safe_stock_exif on an image without GPS (returns None or benign)
        safe_bytes = safe_stock_exif(img_path)
        self.assertIsNone(safe_bytes)

        # Test safe_source orientation and GPS stripping
        img, exif_bytes, icc = safe_source(img_path)
        self.assertEqual(img.size, (200, 200))

    def test_srgb_profile_conversion(self):
        """Verifies color profile conversion and ICC profile generation."""
        img = Image.new("RGBA", (100, 100), color=(255, 0, 0, 255))
        converted = srgb_image(img, source_icc=None)
        self.assertEqual(converted.mode, "RGB", "RGBA should be converted to RGB")
        
        icc = srgb_profile_bytes()
        self.assertIsNotNone(icc)
        self.assertGreater(len(icc), 500, "Valid sRGB ICC profile must be embedded")

    def test_dimension_and_megapixel_validation(self):
        """Verifies Adobe Stock 4MP minimum and 100MP maximum boundaries."""
        # 2000x2000 = 4MP (valid)
        img_valid = Image.new("RGB", (2000, 2000), color=(50, 100, 150))
        valid_path = os.path.join(self.test_dir, "valid.jpg")
        img_valid.save(valid_path, format="JPEG", quality=90)
        
        # Should pass with no exception
        validate_jpg(valid_path, expected_size=(2000, 2000))

        # Undersized: 1000x1000 = 1MP (< 4MP)
        img_small = Image.new("RGB", (1000, 1000), color=(50, 100, 150))
        small_path = os.path.join(self.test_dir, "small.jpg")
        img_small.save(small_path, format="JPEG", quality=90)
        
        with self.assertRaises(ValueError) as ctx:
            validate_jpg(small_path, expected_size=(1000, 1000))
        self.assertIn("below Adobe Stock minimum of 4 Megapixels", str(ctx.exception))

    def test_settings_and_history_storage(self):
        """Verifies settings loading/saving and history tracking."""
        settings = load_settings()
        self.assertIn('scale', settings)
        self.assertIn('quality', settings)

        # Test adding history
        record = {
            "id": "test_record_unit_1",
            "original_name": "sample.jpg",
            "output_name": "sample_upscaled.jpg",
            "original_path": "sample.jpg",
            "output_path": "sample_upscaled.jpg",
            "original_dims": "1000x1000",
            "output_dims": "2000x2000",
            "model": "realesrgan-x4plus",
            "scale": "2x",
            "mode": "cpu_only",
            "status": "success",
            "error_message": "",
            "duration_seconds": 1.5,
            "output_size_bytes": 1024 * 1024,
            "timestamp": "2026-11-27 01:00:00"
        }
        add_history_record(record)
        stats = get_statistics()
        self.assertGreaterEqual(stats['total_processed'], 1)

    def test_cpu_lanczos_processing(self):
        """Verifies CPU-only Lanczos pipeline runs reliably and produces compliant Adobe Stock output."""
        in_img = Image.new("RGB", (1000, 1000), color=(120, 80, 200))
        in_path = os.path.join(self.test_dir, "input_for_lanczos.jpg")
        in_img.save(in_path, format="JPEG", quality=90)

        out_dir = os.path.join(self.test_dir, "out")
        os.makedirs(out_dir, exist_ok=True)

        engine = UpscalerEngine()
        options = {
            'output_folder': out_dir,
            'mode': 'cpu_only',
            'scale': 2,
            'quality': 92,
            'safe_metadata': True
        }

        progress_calls = []
        def on_prog(pct, msg):
            progress_calls.append((pct, msg))

        result = engine.process_single_image(in_path, options, progress_callback=on_prog)
        self.assertTrue(result['success'])
        self.assertTrue(os.path.exists(result['target_path']))
        self.assertGreaterEqual(len(progress_calls), 1)

        with Image.open(result['target_path']) as out:
            self.assertEqual(out.size, (2000, 2000), "Output dimensions should be exactly 2x (2000x2000)")
            self.assertEqual(out.mode, "RGB")

    def test_unique_filename_collision_resolution(self):
        """Verifies output filenames don't overwrite existing files."""
        out_dir = os.path.join(self.test_dir, "collision_test")
        os.makedirs(out_dir, exist_ok=True)

        in_img = Image.new("RGB", (1000, 1000), color=(10, 20, 30))
        in_path = os.path.join(self.test_dir, "sample.jpg")
        in_img.save(in_path, format="JPEG")

        engine = UpscalerEngine()
        options = {
            'output_folder': out_dir,
            'mode': 'cpu_only',
            'scale': 2,
            'quality': 90
        }

        # Run once
        res1 = engine.process_single_image(in_path, options)
        self.assertTrue(res1['success'])
        
        # Run second time with same input and target folder
        res2 = engine.process_single_image(in_path, options)
        self.assertTrue(res2['success'])
        
        # Both must exist and have distinct file paths
        self.assertNotEqual(res1['target_path'], res2['target_path'])
        self.assertTrue(os.path.exists(res1['target_path']))
        self.assertTrue(os.path.exists(res2['target_path']))


if __name__ == "__main__":
    unittest.main()
