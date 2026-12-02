import os
import sys
import io
import json
import time
import queue
import shutil
import mimetypes
import threading
import subprocess
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from PIL import Image, ImageOps

from backend.config import (
    APP_DIR, OUTPUT_DIR, SUPPORTED_EXTENSIONS, SUPPORTED_VIDEO_EXTENSIONS, SUPPORTED_MODELS
)
from backend.hardware import get_engine_status, detect_vulkan_devices
from backend.storage import (
    load_settings, save_settings, reset_settings,
    load_history, delete_history_record, clear_history, get_statistics,
    load_video_history, delete_video_history_record, clear_video_history
)
from backend.image_utils import get_image_info
from backend.engine import UpscalerEngine
from backend.resource_manager import resource_manager
from video_engine import (
    VideoJobManager, inspect_video, get_ffmpeg_capabilities, get_ffmpeg_path
)

engine = UpscalerEngine()
video_manager = VideoJobManager()
STATIC_DIR = APP_DIR / 'flutter_build'
WEBSITE_DIR = APP_DIR / 'website'

class UpscalerAPIHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        log_file = APP_DIR / "logs" / "server.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"{self.log_date_time_string()} - {format % args}\n")
        except Exception:
            pass

    def end_headers(self):
        # Enable CORS for local cross-origin development / WebView requests
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, DELETE')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, Range')
        self.send_header('Access-Control-Expose-Headers', 'Content-Range, Accept-Ranges, Content-Length')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == '/api/status':
            status = get_engine_status()
            status['resources'] = resource_manager.get_live_telemetry(load_settings())
            self._send_json(status)
        elif path == '/api/resources':
            self._send_json(resource_manager.get_live_telemetry(load_settings()))
        elif path == '/api/stats':
            stats = get_statistics()
            self._send_json(stats)
        elif path == '/api/history':
            history = load_history()
            self._send_json(history)
        elif path == '/api/settings':
            settings = load_settings()
            self._send_json(settings)
        elif path == '/api/models':
            status = get_engine_status()
            models_info = []
            for m in SUPPORTED_MODELS:
                m_info = dict(m)
                m_info['installed'] = m['id'] in status['available_models']
                models_info.append(m_info)
            self._send_json({
                'engine_installed': status['engine_installed'],
                'engine_path': status['engine_path'],
                'models_dir': status['models_dir'],
                'vulkan_ready': status['vulkan_ready'],
                'models': models_info
            })
        elif path == '/api/image-info':
            file_path = query.get('path', [''])[0]
            if not file_path:
                self._send_error(400, "Missing 'path' parameter")
                return
            try:
                info = get_image_info(file_path)
                self._send_json(info)
            except Exception as e:
                self._send_error(400, str(e))
        elif path == '/api/preview':
            self._handle_preview(query)
        elif path == '/api/video-info':
            file_path = unquote(query.get('path', [''])[0])
            if not file_path:
                self._send_error(400, "Missing 'path' parameter")
                return
            try:
                info = inspect_video(file_path)
                self._send_json(info)
            except Exception as e:
                self._send_error(400, str(e))
        elif path == '/api/video-preview':
            self._handle_video_preview(query)
        elif path == '/api/video-frame':
            self._handle_video_frame(query)
        elif path == '/api/video/encoders':
            self._send_json(get_ffmpeg_capabilities())
        elif path == '/api/video/history':
            self._send_json(load_video_history())
        elif path == '/api/website/release':
            self._handle_website_release()
        elif path == '/api/website/download':
            self._handle_website_download()
        elif path == '/website' or path.startswith('/website/'):
            self._handle_website_static(path)
        else:
            # Fallback to serving Flutter Web Static Files
            if STATIC_DIR.exists():
                req_path = path.lstrip('/')
                target = STATIC_DIR / req_path
                if not req_path or not target.exists() or target.is_dir():
                    target = STATIC_DIR / 'index.html'
                if target.exists() and target.is_file():
                    mime, _ = mimetypes.guess_type(str(target))
                    mime = mime or 'application/octet-stream'
                    with open(target, 'rb') as f:
                        content = f.read()
                    self.send_response(200)
                    self.send_header('Content-Type', mime)
                    self.send_header('Content-Length', str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                    return
            self._send_error(404, "Endpoint not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_body()

        if path == '/api/settings':
            save_settings(body)
            self._send_json({'success': True, 'settings': load_settings()})
        elif path == '/api/settings/reset':
            defaults = reset_settings()
            self._send_json({'success': True, 'settings': defaults})
        elif path == '/api/history/delete':
            rec_id = body.get('id')
            if rec_id:
                delete_history_record(rec_id)
            self._send_json({'success': True})
        elif path == '/api/history/clear':
            clear_history()
            self._send_json({'success': True})
        elif path == '/api/upscale/cancel':
            engine.cancel()
            self._send_json({'success': True, 'message': 'Cancellation requested'})
        elif path == '/api/video/upscale/cancel':
            video_manager.cancel()
            self._send_json({'success': True, 'message': 'Video cancellation requested'})
        elif path == '/api/video/history/delete':
            rec_id = body.get('id')
            if rec_id:
                delete_video_history_record(rec_id)
            self._send_json({'success': True})
        elif path == '/api/video/history/clear':
            clear_video_history()
            self._send_json({'success': True})
        elif path == '/api/dialog/file':
            selected = self._pick_file()
            self._send_json({'file': selected})
        elif path == '/api/dialog/files':
            selected = self._pick_files()
            self._send_json({'files': selected})
        elif path == '/api/dialog/video':
            selected = self._pick_video()
            self._send_json({'file': selected})
        elif path == '/api/dialog/videos':
            selected = self._pick_videos()
            self._send_json({'files': selected})
        elif path == '/api/dialog/folder':
            selected = self._pick_folder()
            self._send_json({'folder': selected})
        elif path == '/api/system/open-path':
            target_path = body.get('path')
            is_folder = body.get('is_folder', False)
            if target_path and Path(target_path).exists():
                p = Path(target_path)
                if is_folder or p.is_dir():
                    os.startfile(str(p))
                else:
                    # Select file in Explorer
                    subprocess.run(['explorer.exe', f'/select,{str(p)}'], check=False)
                self._send_json({'success': True})
            else:
                self._send_error(404, "Path not found")
        elif path == '/api/upscale/single':
            self._handle_single_upscale_sse(body)
        elif path == '/api/upscale/batch':
            self._handle_batch_upscale_sse(body)
        elif path == '/api/video/upscale/single':
            self._handle_single_video_upscale_sse(body)
        elif path == '/api/video/upscale/batch':
            self._handle_batch_video_upscale_sse(body)
        else:
            self._send_error(404, "Unknown endpoint")

    def _handle_single_upscale_sse(self, body):
        input_path = body.get('input_path')
        options = body.get('options', {})
        if not input_path or not Path(input_path).exists():
            self._send_error(400, "Invalid input image path")
            return

        # Use Server-Sent Events (SSE) for real-time progress
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()

        def send_sse(event_type, data):
            msg = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
            try:
                self.wfile.write(msg.encode('utf-8'))
                self.wfile.flush()
            except Exception:
                pass

        def on_progress(pct, text):
            send_sse('progress', {'percentage': pct, 'status_text': text})

        def on_log(msg):
            send_sse('log', {'message': msg})

        engine.cancel_event.clear()
        try:
            res = engine.process_single_image(input_path, options, progress_callback=on_progress, log_callback=on_log)
            send_sse('complete', res)
        except Exception as e:
            send_sse('error', {'message': str(e)})

    def _handle_batch_upscale_sse(self, body):
        file_paths = body.get('file_paths', [])
        folder_path = body.get('folder_path')
        options = body.get('options', {})

        if folder_path and Path(folder_path).is_dir():
            folder = Path(folder_path)
            file_paths = sorted(str(p) for p in folder.iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS)

        if not file_paths:
            self._send_error(400, "No supported image files provided")
            return

        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()

        def send_sse(event_type, data):
            msg = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
            try:
                self.wfile.write(msg.encode('utf-8'))
                self.wfile.flush()
            except Exception:
                pass

        def on_item(filename, pct, text):
            send_sse('item_progress', {'filename': filename, 'percentage': pct, 'status_text': text})

        def on_overall(pct, current_idx, total, success, failed, current_file):
            send_sse('batch_progress', {
                'percentage': pct,
                'current_index': current_idx,
                'total_files': total,
                'success_count': success,
                'failed_count': failed,
                'current_filename': current_file
            })

        def on_log(msg):
            send_sse('log', {'message': msg})

        try:
            res = engine.process_batch(
                file_paths,
                options,
                item_callback=on_item,
                overall_callback=on_overall,
                log_callback=on_log
            )
            send_sse('complete', res)
        except Exception as e:
            send_sse('error', {'message': str(e)})

    def _handle_preview(self, query):
        raw_path = query.get('path', [''])[0]
        file_path = unquote(raw_path)
        if not file_path or not Path(file_path).exists():
            self._send_error(404, "File not found")
            return

        try:
            p = Path(file_path)
            max_dim = int(query.get('max_dim', ['1600'])[0])
            if max_dim <= 0:
                max_dim = 1600

            with Image.open(p) as img:
                # Transpose according to EXIF orientation
                try:
                    img = ImageOps.exif_transpose(img)
                except Exception:
                    pass

                # Scale thumbnail down smoothly if larger than max_dim
                if img.width > max_dim or img.height > max_dim:
                    img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

                buf = io.BytesIO()
                # If image has an alpha channel, preserve as PNG; otherwise output clean sRGB JPEG
                if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
                    content_type = 'image/png'
                    img.save(buf, format='PNG', optimize=True)
                else:
                    content_type = 'image/jpeg'
                    if img.mode != 'RGB':
                        img = img.convert('RGB')
                    img.save(buf, format='JPEG', quality=88, optimize=True)

                data = buf.getvalue()

            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.end_headers()
            self.wfile.write(data)

        except Exception as e:
            self._send_error(500, f"Error generating preview: {e}")

    def _pick_file(self):
        try:
            from backend.dialog_bridge import request_dialog
            return request_dialog('file', title="Select Image to Upscale")
        except Exception:
            return None

    def _pick_files(self):
        try:
            from backend.dialog_bridge import request_dialog
            res = request_dialog('files', title="Select Multiple Images")
            return res if isinstance(res, list) else []
        except Exception:
            return []

    def _pick_folder(self):
        try:
            from backend.dialog_bridge import request_dialog
            return request_dialog('folder', title="Select Folder")
        except Exception:
            return None

    def _pick_video(self):
        try:
            from backend.dialog_bridge import request_dialog, SUPPORTED_VIDEO_FILTER
            return request_dialog('file', title="Select Video to Upscale", filter_str=SUPPORTED_VIDEO_FILTER)
        except Exception:
            return None

    def _pick_videos(self):
        try:
            from backend.dialog_bridge import request_dialog, SUPPORTED_VIDEO_FILTER
            res = request_dialog('files', title="Select Multiple Videos", filter_str=SUPPORTED_VIDEO_FILTER)
            return res if isinstance(res, list) else []
        except Exception:
            return []

    def _handle_video_preview(self, query):
        """Serves video files with HTTP Range support for smooth HTML5 <video> playback and seeking."""
        raw_path = query.get('path', [''])[0]
        file_path = unquote(raw_path)
        p = Path(file_path)
        if not file_path or not p.exists() or not p.is_file():
            self._send_error(404, "Video file not found")
            return

        ext = p.suffix.lower()
        mime_map = {
            '.mp4': 'video/mp4',
            '.m4v': 'video/mp4',
            '.webm': 'video/webm',
            '.mov': 'video/quicktime',
            '.mkv': 'video/x-matroska',
            '.avi': 'video/x-msvideo',
            '.wmv': 'video/x-ms-wmv',
        }
        mime = mime_map.get(ext, 'application/octet-stream')
        file_size = p.stat().st_size

        range_header = self.headers.get('Range')
        start = 0
        end = file_size - 1
        status = 200

        if range_header and range_header.startswith('bytes='):
            try:
                byte_range = range_header.replace('bytes=', '').split('-')[0:2]
                if byte_range[0]:
                    start = int(byte_range[0])
                if len(byte_range) > 1 and byte_range[1]:
                    end = min(int(byte_range[1]), file_size - 1)
                else:
                    # Stream in 2MB chunks for smooth seeking without buffering whole large files
                    end = min(start + 2 * 1024 * 1024 - 1, file_size - 1)
                if start >= file_size:
                    self.send_response(416)
                    self.send_header('Content-Range', f'bytes */{file_size}')
                    self.end_headers()
                    return
                status = 206
            except Exception:
                start = 0
                end = file_size - 1
                status = 200

        length = end - start + 1
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        if status == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{file_size}')
        self.end_headers()

        try:
            with open(p, 'rb') as f:
                f.seek(start)
                remaining = length
                chunk_size = 256 * 1024
                while remaining > 0:
                    data = f.read(min(chunk_size, remaining))
                    if not data:
                        break
                    self.wfile.write(data)
                    remaining -= len(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _handle_video_frame(self, query):
        """Extracts a single video frame at timestamp `time` (seconds) as JPEG for frame-by-frame / comparison preview."""
        raw_path = query.get('path', [''])[0]
        file_path = unquote(raw_path)
        p = Path(file_path)
        if not file_path or not p.exists() or not p.is_file():
            self._send_error(404, "Video file not found")
            return

        try:
            t_sec = max(0.0, float(query.get('time', ['0'])[0]))
            max_dim = int(query.get('max_dim', ['1280'])[0])
            ffmpeg_exe = get_ffmpeg_path()
            if not ffmpeg_exe:
                self._send_error(500, "FFmpeg not available")
                return

            vf = f"scale='min({max_dim},iw)':-2" if max_dim > 0 else "null"
            cmd = [
                str(ffmpeg_exe),
                "-hide_banner", "-loglevel", "error",
                "-ss", f"{t_sec:.3f}",
                "-i", str(p),
                "-frames:v", "1",
                "-vf", vf,
                "-f", "image2pipe",
                "-vcodec", "mjpeg",
                "-q:v", "3",
                "pipe:1",
            ]
            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            res = subprocess.run(cmd, capture_output=True, timeout=10, creationflags=creation_flags)
            if res.returncode != 0 or not res.stdout:
                self._send_error(500, "Could not extract video frame")
                return

            data = res.stdout
            self.send_response(200)
            self.send_header('Content-Type', 'image/jpeg')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        except Exception as e:
            self._send_error(500, f"Error extracting video frame: {e}")

    def _handle_single_video_upscale_sse(self, body):
        input_path = body.get('input_path')
        options = body.get('options', {})
        if not input_path or not Path(input_path).exists():
            self._send_error(400, "Invalid input video path")
            return

        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()

        def send_sse(event_type, data):
            msg = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
            try:
                self.wfile.write(msg.encode('utf-8'))
                self.wfile.flush()
            except Exception:
                pass

        def on_progress(info):
            send_sse('progress', info)

        def on_log(msg):
            send_sse('log', {'message': msg})

        try:
            res = video_manager.process_single_video(
                input_path, options, progress_cb=on_progress, log_cb=on_log
            )
            send_sse('complete', res)
        except Exception as e:
            send_sse('error', {'message': str(e)})

    def _handle_batch_video_upscale_sse(self, body):
        file_paths = body.get('file_paths', [])
        folder_path = body.get('folder_path')
        options = body.get('options', {})

        if folder_path and Path(folder_path).is_dir():
            folder = Path(folder_path)
            file_paths = sorted(
                str(p) for p in folder.iterdir()
                if p.suffix.lower() in SUPPORTED_VIDEO_EXTENSIONS
            )

        if not file_paths:
            self._send_error(400, "No supported video files provided")
            return

        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()

        def send_sse(event_type, data):
            msg = f"event: {event_type}\ndata: {json.dumps(data)}\n\n"
            try:
                self.wfile.write(msg.encode('utf-8'))
                self.wfile.flush()
            except Exception:
                pass

        def on_item(filename, info):
            send_sse('item_progress', {'filename': filename, **info})

        def on_overall(info):
            send_sse('batch_progress', info)

        def on_log(msg):
            send_sse('log', {'message': msg})

        try:
            res = video_manager.process_batch_videos(
                file_paths, options,
                item_progress_cb=on_item,
                overall_cb=on_overall,
                log_cb=on_log,
            )
            send_sse('complete', res)
        except Exception as e:
            send_sse('error', {'message': str(e)})

    def _get_installer_zip_path(self) -> Path:
        return APP_DIR / 'dist' / 'installer' / 'IMAGINE-Windows-x64-Setup.zip'

    def _handle_website_release(self):
        rel_file = WEBSITE_DIR / 'release.json'
        if not rel_file.exists():
            self._send_json({'available': False, 'product': 'IMAGINE', 'version': ''})
            return
        try:
            with open(rel_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            zip_path = self._get_installer_zip_path()
            if not zip_path.exists() or not zip_path.is_file():
                data['available'] = False
                data['download_url'] = ''
            else:
                data['available'] = True
                data['download_url'] = '/api/website/download'
            self._send_json(data)
        except Exception as e:
            self._send_error(500, f"Failed reading release metadata: {e}")

    def _handle_website_download(self):
        zip_path = self._get_installer_zip_path()
        if not zip_path.exists() or not zip_path.is_file():
            self._send_error(404, "Windows installer package not found")
            return
        file_size = zip_path.stat().st_size
        self.send_response(200)
        self.send_header('Content-Type', 'application/zip')
        self.send_header('Content-Length', str(file_size))
        self.send_header('Content-Disposition', f'attachment; filename="{zip_path.name}"')
        self.end_headers()
        try:
            with open(zip_path, 'rb') as f:
                while True:
                    chunk = f.read(1024 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _handle_website_static(self, path: str):
        if not WEBSITE_DIR.exists():
            self._send_error(404, "Website directory not found")
            return
        rel = path[len('/website'):].lstrip('/')
        if not rel:
            rel = 'index.html'
        target = (WEBSITE_DIR / rel).resolve()
        if not str(target).startswith(str(WEBSITE_DIR.resolve())) or not target.exists() or target.is_dir():
            target = WEBSITE_DIR / 'index.html'
        if not target.exists() or not target.is_file():
            self._send_error(404, "Website asset not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        mime = mime or 'application/octet-stream'
        with open(target, 'rb') as f:
            content = f.read()
        self.send_response(200)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _read_body(self):
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > 0:
            raw = self.rfile.read(content_length).decode('utf-8')
            try:
                return json.loads(raw)
            except Exception:
                return {}
        return {}

    def _send_json(self, data):
        payload = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_error(self, code, message):
        payload = json.dumps({'error': message}).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

def start_api_server(port=58285, host='127.0.0.1'):
    server = ThreadingHTTPServer((host, port), UpscalerAPIHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    print(f"Adobe Stock AI Upscaler Pro backend server started at http://{host}:{port}")
    return server

def run_server(port=5173, host='127.0.0.1', static_dir=None):
    global STATIC_DIR
    if static_dir:
        STATIC_DIR = Path(static_dir)
    server = ThreadingHTTPServer((host, port), UpscalerAPIHandler)
    print(f"Adobe Stock AI Upscaler Pro backend server running on http://{host}:{port}")
    server.serve_forever()
