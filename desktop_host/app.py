"""
Adobe Stock AI Upscaler Pro - Desktop Application Host
Integrates Python backend server with PySide6 QtWebEngine desktop window.
Handles window chrome, native drag & drop, icon, system tray, logging, and clean shutdown.
"""

import os
import sys
import time
import socket
import logging
import threading
from pathlib import Path

# Base dir resolution for development vs PyInstaller bundle
if getattr(sys, 'frozen', False):
    exe_dir = Path(sys.executable).resolve().parent
    internal_dir = Path(sys._MEIPASS).resolve()
    base_dir = exe_dir
    log_dir = exe_dir / "logs"
    static_dir = internal_dir / "flutter_build"
    if not static_dir.exists():
        static_dir = exe_dir / "flutter_build"
else:
    base_dir = Path(__file__).resolve().parent.parent
    internal_dir = base_dir
    log_dir = base_dir / "logs"
    static_dir = base_dir / "flutter_build"
    if not static_dir.exists():
        static_dir = base_dir / "flutter_app" / "build" / "web"

log_dir.mkdir(parents=True, exist_ok=True)

# Configure comprehensive logging
app_log_path = log_dir / "application.log"
startup_log_path = log_dir / "startup.log"
webengine_log_path = log_dir / "webengine.log"
server_log_path = log_dir / "server.log"

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] [%(threadName)s] %(message)s',
    handlers=[
        logging.FileHandler(str(app_log_path), encoding='utf-8', mode='a'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("AdobeStockUpscaler")

def log_startup(msg):
    with open(startup_log_path, 'a', encoding='utf-8') as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    logger.info(f"[STARTUP] {msg}")

def log_webengine(msg):
    with open(webengine_log_path, 'a', encoding='utf-8') as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    logger.info(f"[WEBENGINE] {msg}")

log_startup(f"Application initializing. Frozen: {getattr(sys, 'frozen', False)}")
log_startup(f"Base Directory: {base_dir}")
log_startup(f"Static Directory: {static_dir} (exists: {static_dir.exists()})")

# Chromium / QtWebEngine environment variables
# 1. Bypass sandbox for local desktop embedding
os.environ["QTWEBENGINE_DISABLE_SANDBOX"] = "1"
# 2. Tell Chromium explicitly not to use proxy for localhost/127.0.0.1
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
os.environ["no_proxy"] = "127.0.0.1,localhost"
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = "--no-proxy-server"

# Add root directory to sys.path so 'backend' is directly importable
if str(base_dir) not in sys.path:
    sys.path.insert(0, str(base_dir))
if str(internal_dir) not in sys.path:
    sys.path.insert(0, str(internal_dir))

# Ensure backend modules are imported and recognized by PyInstaller
import backend
import backend.config
import backend.hardware
import backend.storage
import backend.image_utils
import backend.engine
import backend.resource_manager
import backend.server
import video_engine
import video_engine.ffmpeg_manager
import video_engine.video_inspector
import video_engine.frame_extractor
import video_engine.ai_frame_processor
import video_engine.audio_handler
import video_engine.video_encoder
import video_engine.video_validator
import video_engine.video_job_manager
from backend.server import run_server, UpscalerAPIHandler, engine, video_manager

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings, QWebEnginePage
from PySide6.QtNetwork import QNetworkProxy

from http.server import ThreadingHTTPServer


def create_and_bind_server(static_dir):
    global STATIC_DIR
    from backend.server import UpscalerAPIHandler, STATIC_DIR as S_DIR
    import backend.server as srv_mod
    
    if static_dir:
        srv_mod.STATIC_DIR = Path(static_dir)

    safe_ports = [8088, 8099, 8888, 8899, 9090, 9191, 18080, 18088]
    for p in safe_ports:
        try:
            # Set allow_reuse_address = False on Windows to avoid binding to SO_REUSEADDR in TIME_WAIT
            ThreadingHTTPServer.allow_reuse_address = False
            server = ThreadingHTTPServer(('127.0.0.1', p), UpscalerAPIHandler)
            log_startup(f"Successfully bound ThreadingHTTPServer to 127.0.0.1:{p}")
            return server, p
        except Exception as e:
            log_startup(f"Could not bind to port {p}: {e}")
            continue

    # Fallback to ephemeral port
    ThreadingHTTPServer.allow_reuse_address = False
    server = ThreadingHTTPServer(('127.0.0.1', 0), UpscalerAPIHandler)
    p = server.server_port
    log_startup(f"Successfully bound ThreadingHTTPServer to ephemeral port 127.0.0.1:{p}")
    return server, p


class CustomWebPage(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID):
        log_webengine(f"JS Console [L{lineNumber}] ({sourceID}): {message}")

    def chooseFiles(self, mode, oldFiles, acceptedMimeTypes):
        log_webengine(f"chooseFiles triggered with mode={mode}")
        try:
            from backend.dialog_bridge import get_dialog_bridge
            bridge = get_dialog_bridge()
            if bridge:
                if mode == QWebEnginePage.FileSelectionMode.FileSelectOpenMultiple:
                    return bridge.show_files_dialog_sync()
                elif mode == QWebEnginePage.FileSelectionMode.FileSelectUploadFolder:
                    res = bridge.show_folder_dialog_sync()
                    return [res] if res else []
                else:
                    res = bridge.show_file_dialog_sync()
                    return [res] if res else []
        except Exception as e:
            log_webengine(f"Error in chooseFiles: {e}")
        return []


class MainWindow(QMainWindow):
    def __init__(self, port, static_dir):
        super().__init__()
        self.port = port
        self.static_dir = Path(static_dir)

        try:
            self.setWindowTitle("IMAGINE — AI Image & Video Upscaler")
            self.resize(1366, 880)
            self.setMinimumSize(1024, 680)

            icon_path = internal_dir / "desktop_host" / "icon.ico"
            if not icon_path.exists():
                icon_path = base_dir / "desktop_host" / "icon.ico"
            if icon_path.exists():
                self.setWindowIcon(QIcon(str(icon_path)))

            self.browser = QWebEngineView(self)
            self.page = CustomWebPage(self.browser)
            self.browser.setPage(self.page)
            self.setCentralWidget(self.browser)

            settings = self.browser.settings()
            settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
            settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)

            # Connect diagnostics signals
            self.browser.loadStarted.connect(self._on_load_started)
            self.browser.loadProgress.connect(self._on_load_progress)
            self.browser.loadFinished.connect(self._on_load_finished)
            self.browser.renderProcessTerminated.connect(self._on_render_process_terminated)

            # Allow drag-and-drop
            self.setAcceptDrops(True)

            url = f"http://127.0.0.1:{self.port}/"
            log_startup(f"Navigating QWebEngine to: {url}")
            self.browser.setUrl(QUrl(url))
        except Exception as e:
            import traceback
            log_startup(f"CRITICAL in MainWindow.__init__: {traceback.format_exc()}")
            raise

    def _on_load_started(self):
        log_webengine("Page load started...")

    def _on_load_progress(self, progress):
        log_webengine(f"Page load progress: {progress}%")

    def _on_load_finished(self, ok):
        log_webengine(f"Page load finished: success={ok}")
        if not ok:
            log_webengine("Page failed to load. Displaying diagnostic screen.")
            self._show_fallback_html("ERR_EMPTY_RESPONSE: Local HTTP server did not respond or connection was interrupted.")

    def _on_render_process_terminated(self, status, exitCode):
        log_webengine(f"CRITICAL: WebEngine Render Process Terminated! Status: {status}, ExitCode: {exitCode}")
        self._show_fallback_html(f"Render process terminated unexpectedly (Exit code: {exitCode}). Please check logs/webengine.log.")

    def _show_fallback_html(self, reason):
        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Adobe Stock AI Upscaler Pro - Connection Error</title>
    <style>
        body {{
            background-color: #F4F7FC;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
            color: #192957;
        }}
        .card {{
            background: #FFFFFF;
            padding: 40px;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(25, 41, 87, 0.08);
            max-width: 600px;
            text-align: center;
            border: 1px solid #E2E8F0;
        }}
        h1 {{ font-size: 24px; color: #E53E3E; margin-bottom: 12px; }}
        p {{ color: #64748B; font-size: 14px; line-height: 1.6; }}
        .btn {{
            display: inline-block;
            background: linear-gradient(135deg, #4969E8, #8278E9);
            color: #FFFFFF;
            padding: 12px 28px;
            border-radius: 8px;
            text-decoration: none;
            font-weight: 600;
            cursor: pointer;
            border: none;
            margin-top: 20px;
        }}
    </style>
</head>
<body>
    <div class="card">
        <h1>Application Interface Not Loaded</h1>
        <p>The local desktop interface encountered an issue starting its internal service.</p>
        <p><strong>Diagnostic Reason:</strong> {reason}</p>
        <p>Check the generated diagnostic logs at: <code>logs/startup.log</code> and <code>logs/application.log</code></p>
        <button class="btn" onclick="location.reload()">Retry Connection</button>
    </div>
</body>
</html>"""
        self.browser.setHtml(html)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        files = [u.toLocalFile() for u in urls if u.isLocalFile()]
        if files:
            pass
        event.acceptProposedAction()


    def closeEvent(self, event):
        log_startup("MainWindow closeEvent received. Cleaning up and shutting down.")
        try:
            engine.cancel()
            video_manager.cancel()
        except Exception:
            pass
        try:
            if hasattr(self, 'server') and self.server:
                self.server.shutdown()
        except Exception:
            pass
        event.accept()
        QApplication.quit()


def main():
    try:
        log_startup("Entering main()")

        def global_excepthook(exctype, value, tb):
            import traceback
            err = "".join(traceback.format_exception(exctype, value, tb))
            logger.critical(f"GLOBAL UNCAUGHT EXCEPTION: {err}")
            log_startup(f"GLOBAL UNCAUGHT EXCEPTION: {err}")
            sys.__excepthook__(exctype, value, tb)

        sys.excepthook = global_excepthook

        app = QApplication(sys.argv)
        app.setApplicationName("AdobeStockAIUpscalerPro")
        app.setOrganizationName("AdobeStockPro")

        # CRITICAL: Prevent Qt from quitting when modal dialogs close or are cancelled
        app.setQuitOnLastWindowClosed(False)
        log_startup("Configured setQuitOnLastWindowClosed(False) to guarantee dialog lifecycle safety.")

        # Initialize the Qt GUI DialogBridge on the main thread
        from backend.dialog_bridge import init_dialog_bridge
        dialog_bridge = init_dialog_bridge()

        # CRITICAL: Disable all application proxies in Qt so QWebEngine requests
        # to 127.0.0.1 never get redirected into system proxy / VPN / Charles / Fiddler
        QNetworkProxy.setApplicationProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        log_startup("QNetworkProxy configured to NoProxy for 127.0.0.1 direct communication")

        # Create and bind server on main thread before starting daemon thread
        server, port = create_and_bind_server(static_dir)

        server_thread = threading.Thread(
            target=server.serve_forever,
            name="BackendServerThread",
            daemon=True
        )
        server_thread.start()
        log_startup(f"BackendServerThread started and actively serving on 127.0.0.1:{port}")

        window = MainWindow(port, static_dir)
        window.server = server
        dialog_bridge.set_parent_widget(window)
        window.show()
        log_startup("MainWindow displayed. Executing event loop.")

        sys.exit(app.exec())
    except Exception as e:
        import traceback
        err_msg = traceback.format_exc()
        log_startup(f"FATAL EXCEPTION in main(): {err_msg}")
        try:
            QMessageBox.critical(None, "Fatal Error", f"Adobe Stock AI Upscaler Pro failed to start:\n\n{err_msg}")
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
