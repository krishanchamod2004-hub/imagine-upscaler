"""
Thread-safe Qt File Dialog Bridge for Adobe Stock AI Upscaler Pro.
Ensures QFileDialog is ALWAYS executed on the Qt GUI main thread via Qt Signals and Slots.
Background HTTP server threads emit signals and await results asynchronously without blocking the Qt event loop.
"""

import os
import sys
import queue
import logging
import threading
from typing import Optional, List, Union
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot, Qt, QThread
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

logger = logging.getLogger("AdobeStockUpscaler")

SUPPORTED_IMAGE_FILTER = "Images (*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff);;All Files (*.*)"
SUPPORTED_VIDEO_FILTER = "Videos (*.mp4 *.mov *.mkv *.avi *.webm *.wmv *.m4v);;All Files (*.*)"


class DialogBridge(QObject):
    """
    QObject residing on the Qt GUI main thread.
    Listens for dialog requests emitted across threads, invokes QFileDialog safely,
    and returns selected paths through a thread-safe Queue.
    """
    # Signal emitted from worker thread to GUI main thread
    # Args: (dialog_type, title, directory, filter_str, result_queue)
    show_dialog_signal = Signal(str, str, str, str, object)

    def __init__(self, parent_widget: Optional[QWidget] = None):
        super().__init__()
        self._parent_widget: Optional[QWidget] = parent_widget
        self._is_dialog_active = False
        self._lock = threading.Lock()
        self.receiver_thread = QThread.currentThread()

        # Connect with QueuedConnection so invocation is always placed on the GUI main thread event loop
        self.show_dialog_signal.connect(self._handle_show_dialog, Qt.ConnectionType.QueuedConnection)
        logger.info("DialogBridge initialized on GUI main thread.")

    def set_parent_widget(self, widget: QWidget):
        self._parent_widget = widget

    def reset_active(self):
        with self._lock:
            self._is_dialog_active = False

    def is_active(self) -> bool:
        with self._lock:
            return self._is_dialog_active

    def _execute_dialog(self, dialog_type: str, title: str, directory: str, filter_str: str) -> Union[Optional[str], List[str]]:
        """Direct execution on the main thread."""
        with self._lock:
            if self._is_dialog_active:
                logger.warning("File dialog is already active. Rejecting duplicate dialog request.")
                return [] if dialog_type == 'files' else None
            self._is_dialog_active = True

        try:
            parent = self._parent_widget or (QApplication.activeWindow() if QApplication.instance() else None)
            default_dir = directory or ""
            filt = filter_str or SUPPORTED_IMAGE_FILTER

            if dialog_type == 'file':
                dlg_title = title or "Select Image to Upscale"
                path, _ = QFileDialog.getOpenFileName(parent, dlg_title, default_dir, filt)
                if path and os.path.exists(path):
                    return os.path.abspath(path)
                return None

            elif dialog_type == 'files':
                dlg_title = title or "Select Multiple Images"
                paths, _ = QFileDialog.getOpenFileNames(parent, dlg_title, default_dir, filt)
                if paths:
                    valid_paths = [os.path.abspath(p) for p in paths if p and os.path.exists(p)]
                    return valid_paths
                return []

            elif dialog_type == 'folder':
                dlg_title = title or "Select Folder"
                folder = QFileDialog.getExistingDirectory(parent, dlg_title, default_dir, QFileDialog.Option.ShowDirsOnly)
                if folder and os.path.isdir(folder):
                    return os.path.abspath(folder)
                return None

            else:
                logger.error(f"Unknown dialog type requested: {dialog_type}")
                return None
        except Exception as e:
            logger.error(f"Exception while showing QFileDialog: {e}", exc_info=True)
            return [] if dialog_type == 'files' else None
        finally:
            with self._lock:
                self._is_dialog_active = False

    @Slot(str, str, str, str, object)
    def _handle_show_dialog(self, dialog_type: str, title: str, directory: str, filter_str: str, res_queue: queue.Queue):
        """
        Executed strictly on the Qt GUI main thread via queued signal.
        """
        try:
            result = self._execute_dialog(dialog_type, title, directory, filter_str)
            res_queue.put(result)
        except Exception as e:
            logger.error(f"Error in _handle_show_dialog: {e}", exc_info=True)
            res_queue.put([] if dialog_type == 'files' else None)

    # Synchronous helpers for calls already on the GUI main thread (e.g. QWebEngine chooseFiles)
    def show_file_dialog_sync(self, title: str = "", directory: str = "", filter_str: str = "") -> Optional[str]:
        return self._execute_dialog('file', title, directory, filter_str)

    def show_files_dialog_sync(self, title: str = "", directory: str = "", filter_str: str = "") -> List[str]:
        res = self._execute_dialog('files', title, directory, filter_str)
        return res if isinstance(res, list) else []

    def show_folder_dialog_sync(self, title: str = "", directory: str = "") -> Optional[str]:
        return self._execute_dialog('folder', title, directory, "")


# Global singleton instance
_GLOBAL_DIALOG_BRIDGE: Optional[DialogBridge] = None


def init_dialog_bridge(parent_widget: Optional[QWidget] = None) -> DialogBridge:
    """Initialize the singleton DialogBridge on the Qt GUI main thread."""
    global _GLOBAL_DIALOG_BRIDGE
    if _GLOBAL_DIALOG_BRIDGE is None:
        _GLOBAL_DIALOG_BRIDGE = DialogBridge(parent_widget)
    elif parent_widget:
        _GLOBAL_DIALOG_BRIDGE.set_parent_widget(parent_widget)
    return _GLOBAL_DIALOG_BRIDGE


def get_dialog_bridge() -> Optional[DialogBridge]:
    """Retrieve the global DialogBridge instance."""
    return _GLOBAL_DIALOG_BRIDGE


def request_dialog(
    dialog_type: str,
    title: str = "",
    directory: str = "",
    filter_str: str = "",
    timeout: float = 300.0
) -> Union[Optional[str], List[str]]:
    """
    Request a file dialog safely from any thread (e.g. HTTP worker thread).
    Emits a signal to the GUI main thread and waits for the result without
    blocking the Qt event loop or waiting indefinitely.
    """
    bridge = get_dialog_bridge()
    if bridge is None:
        logger.warning("DialogBridge is not initialized. Attempting fallback.")
        return _fallback_dialog(dialog_type, title, directory, filter_str)

    app = QApplication.instance()
    if app and QThread.currentThread() == app.thread():
        # Already executing on Qt GUI main thread
        return bridge._execute_dialog(dialog_type, title, directory, filter_str)

    # Running on background/worker thread: emit signal to GUI main thread
    res_queue = queue.Queue()
    bridge.show_dialog_signal.emit(dialog_type, title, directory, filter_str, res_queue)

    try:
        result = res_queue.get(timeout=timeout)
        return result
    except queue.Empty:
        logger.warning(f"File dialog request ({dialog_type}) timed out after {timeout}s.")
        bridge.reset_active()
        return [] if dialog_type == 'files' else None
    except Exception as e:
        logger.error(f"Error waiting for dialog result: {e}")
        bridge.reset_active()
        return [] if dialog_type == 'files' else None


def _fallback_dialog(dialog_type: str, title: str, directory: str, filter_str: str):
    """
    Safe headless fallback when Qt application is not running (e.g. CLI or headless test).
    Never crashes the application.
    """
    logger.info("Executing safe fallback dialog (no GUI host).")
    return [] if dialog_type == 'files' else None
