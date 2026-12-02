"""
Comprehensive test suite for Qt File Dialog Bridge on the GUI main thread.
Validates:
- Dialog executed strictly on the Qt GUI main thread
- Thread safety when requested from worker threads
- Single image selection (JPG, PNG, WEBP, TIFF)
- Unicode filenames and paths containing spaces
- Cancellation and window close (X) without application termination
- Multiple image selection
- Batch folder selection
- Prevention of duplicate dialog instances
- End-to-end HTTP API integration with Flutter backend endpoints
"""

import os
import sys
import json
import time
import queue
import urllib.request
import urllib.parse
import threading
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
from http.server import ThreadingHTTPServer

from PySide6.QtCore import QCoreApplication, QThread, Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

# Ensure base directory in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.dialog_bridge import DialogBridge, init_dialog_bridge, get_dialog_bridge, request_dialog
from backend.server import UpscalerAPIHandler
import backend.server as server_module

# Ensure QApplication exists on MainThread
app = QApplication.instance()
if app is None:
    app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)


class TestQtDialogBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples_dir = BASE_DIR / "tests" / "test_samples"
        cls.jpg_path = str(cls.samples_dir / "sample.jpg")
        cls.png_path = str(cls.samples_dir / "sample.png")
        cls.webp_path = str(cls.samples_dir / "sample.webp")
        cls.tiff_path = str(cls.samples_dir / "sample.tif")
        cls.unicode_path = str(cls.samples_dir / "画像_日本語_sample.jpg")
        cls.spaces_path = str(cls.samples_dir / "folder with spaces" / "sample spaces.png")
        cls.folder_path = str(cls.samples_dir)

        # Initialize global dialog bridge on Qt main thread
        cls.bridge = init_dialog_bridge()

    def setUp(self):
        self.bridge.reset_active()

    def test_01_dialog_bridge_thread_affinity(self):
        """Verifies DialogBridge is hosted on Qt GUI main thread."""
        self.assertEqual(self.bridge.thread(), app.thread())
        self.assertEqual(QThread.currentThread(), app.thread())

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_02_browse_image_jpg(self, mock_dialog):
        """Test selecting a JPG image on the main thread."""
        mock_dialog.return_value = (self.jpg_path, "Images (*.jpg)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.jpg_path))
        self.assertTrue(os.path.exists(result))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_03_browse_image_png(self, mock_dialog):
        """Test selecting a PNG image on the main thread."""
        mock_dialog.return_value = (self.png_path, "Images (*.png)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.png_path))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_04_browse_image_webp(self, mock_dialog):
        """Test selecting a WEBP image on the main thread."""
        mock_dialog.return_value = (self.webp_path, "Images (*.webp)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.webp_path))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_05_browse_image_tiff(self, mock_dialog):
        """Test selecting a TIFF image on the main thread."""
        mock_dialog.return_value = (self.tiff_path, "Images (*.tif)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.tiff_path))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_06_browse_unicode_filename(self, mock_dialog):
        """Test selecting a file with Unicode Japanese/special characters."""
        mock_dialog.return_value = (self.unicode_path, "Images (*.jpg)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.unicode_path))
        self.assertTrue(os.path.exists(result))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_07_browse_path_with_spaces(self, mock_dialog):
        """Test selecting a file in a folder whose path contains spaces."""
        mock_dialog.return_value = (self.spaces_path, "Images (*.png)")
        result = request_dialog('file')
        self.assertEqual(result, os.path.abspath(self.spaces_path))
        self.assertTrue(os.path.exists(result))

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_08_cancel_single_file(self, mock_dialog):
        """Test cancelling file selection returns None without quitting application."""
        mock_dialog.return_value = ("", "")  # Qt returns empty string on cancel
        result = request_dialog('file')
        self.assertIsNone(result)
        # Verify QApplication is still alive and running
        self.assertIsNotNone(QApplication.instance())
        self.assertFalse(self.bridge.is_active())

    @patch.object(QFileDialog, 'getOpenFileName')
    def test_09_close_x_single_file(self, mock_dialog):
        """Test closing file selection dialog with X button returns None without error."""
        mock_dialog.return_value = ("", "")
        result = request_dialog('file')
        self.assertIsNone(result)
        self.assertFalse(self.bridge.is_active())

    @patch.object(QFileDialog, 'getOpenFileNames')
    def test_10_multiple_image_selection(self, mock_dialog):
        """Test selecting multiple images returns a list of absolute paths."""
        mock_dialog.return_value = ([self.jpg_path, self.png_path, self.webp_path], "Images")
        results = request_dialog('files')
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 3)
        self.assertEqual(results[0], os.path.abspath(self.jpg_path))
        self.assertEqual(results[1], os.path.abspath(self.png_path))
        self.assertEqual(results[2], os.path.abspath(self.webp_path))

    @patch.object(QFileDialog, 'getOpenFileNames')
    def test_11_cancel_multiple_image_selection(self, mock_dialog):
        """Test cancelling multiple image selection returns empty list."""
        mock_dialog.return_value = ([], "")
        results = request_dialog('files')
        self.assertIsInstance(results, list)
        self.assertEqual(len(results), 0)

    @patch.object(QFileDialog, 'getExistingDirectory')
    def test_12_batch_folder_selection(self, mock_dialog):
        """Test selecting a folder for batch processing."""
        mock_dialog.return_value = self.folder_path
        result = request_dialog('folder')
        self.assertEqual(result, os.path.abspath(self.folder_path))
        self.assertTrue(os.path.isdir(result))

    @patch.object(QFileDialog, 'getExistingDirectory')
    def test_13_cancel_batch_folder_selection(self, mock_dialog):
        """Test cancelling folder selection returns None."""
        mock_dialog.return_value = ""
        result = request_dialog('folder')
        self.assertIsNone(result)

    def test_14_prevent_duplicate_dialog_instances(self):
        """Verifies duplicate concurrent dialog requests are safely rejected."""
        self.bridge._is_dialog_active = True
        res_file = self.bridge._execute_dialog('file', '', '', '')
        self.assertIsNone(res_file)
        res_files = self.bridge._execute_dialog('files', '', '', '')
        self.assertEqual(res_files, [])
        self.bridge._is_dialog_active = False

    def test_15_worker_thread_signal_roundtrip(self):
        """
        Verifies that when a worker thread calls request_dialog:
        1. A Qt signal is emitted to the GUI main thread.
        2. The dialog handler executes on the GUI main thread.
        3. The selected path returns asynchronously to the worker thread.
        """
        executed_thread = []

        def fake_execute(dtype, title, directory, filt):
            executed_thread.append(QThread.currentThread())
            return os.path.abspath(self.jpg_path)

        with patch.object(self.bridge, '_execute_dialog', side_effect=fake_execute):
            worker_result = []

            def worker():
                res = request_dialog('file')
                worker_result.append(res)

            t = threading.Thread(target=worker, name="TestWorkerThread")
            t.start()

            # Process Qt event loop on main thread to allow the queued signal to execute
            deadline = time.time() + 3.0
            while not worker_result and time.time() < deadline:
                QCoreApplication.processEvents()
                time.sleep(0.01)

            t.join(timeout=2.0)

            self.assertEqual(len(worker_result), 1)
            self.assertEqual(worker_result[0], os.path.abspath(self.jpg_path))
            # Verify handler executed on the Qt GUI main thread
            self.assertEqual(len(executed_thread), 1)
            self.assertEqual(executed_thread[0], app.thread())

    def test_16_http_api_endpoints_integration(self):
        """
        Verifies Flutter HTTP API calls (/api/dialog/file, /api/dialog/files, /api/dialog/folder):
        Tests the UpscalerAPIHandler methods directly without requiring external network sockets.
        """
        from io import BytesIO

        # Create a mock handler instance
        handler = UpscalerAPIHandler.__new__(UpscalerAPIHandler)
        handler.rfile = BytesIO(b"{}")
        handler.headers = {'Content-Length': '2'}

        # Test 1: Single file
        with patch.object(self.bridge, '_execute_dialog', return_value=os.path.abspath(self.jpg_path)):
            with patch.object(handler, '_send_json') as mock_send_json:
                handler.path = '/api/dialog/file'
                handler.do_POST()
                mock_send_json.assert_called_once_with({'file': os.path.abspath(self.jpg_path)})

        # Test 2: Multiple files
        with patch.object(self.bridge, '_execute_dialog', return_value=[os.path.abspath(self.jpg_path), os.path.abspath(self.png_path)]):
            with patch.object(handler, '_send_json') as mock_send_json:
                handler.path = '/api/dialog/files'
                handler.do_POST()
                mock_send_json.assert_called_once_with({'files': [os.path.abspath(self.jpg_path), os.path.abspath(self.png_path)]})

        # Test 3: Folder
        with patch.object(self.bridge, '_execute_dialog', return_value=os.path.abspath(self.folder_path)):
            with patch.object(handler, '_send_json') as mock_send_json:
                handler.path = '/api/dialog/folder'
                handler.do_POST()
                mock_send_json.assert_called_once_with({'folder': os.path.abspath(self.folder_path)})

    def test_17_preview_and_metadata_for_selected_images(self):
        """Verifies that once an image is selected, get_image_info works on all supported formats."""
        from backend.image_utils import get_image_info

        for path in [self.jpg_path, self.png_path, self.webp_path, self.tiff_path, self.unicode_path, self.spaces_path]:
            info = get_image_info(path)
            self.assertIn('width', info)
            self.assertIn('height', info)
            self.assertIn('megapixels', info)
            self.assertIn('format', info)
            self.assertTrue(os.path.exists(path))


if __name__ == '__main__':
    unittest.main()
