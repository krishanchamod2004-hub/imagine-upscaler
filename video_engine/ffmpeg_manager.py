"""
FFmpeg & FFprobe discovery, capability detection, disk-space checks, and safe subprocess execution.
"""

import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Dict, List, Optional, Callable

from backend.config import APP_DIR, INTERNAL_DIR

_CAPABILITIES_CACHE: Optional[Dict] = None
_CACHE_LOCK = threading.Lock()


def get_ffmpeg_path() -> Optional[Path]:
    """Locates ffmpeg.exe from bundled app directory, _internal, imageio_ffmpeg, or PATH."""
    candidates = [
        APP_DIR / "ffmpeg.exe",
        INTERNAL_DIR / "ffmpeg.exe",
        APP_DIR / "bin" / "ffmpeg.exe",
        INTERNAL_DIR / "bin" / "ffmpeg.exe",
    ]
    for c in candidates:
        if c.exists() and c.is_file():
            return c

    which_ff = shutil.which("ffmpeg")
    if which_ff:
        return Path(which_ff)

    try:
        import imageio_ffmpeg
        exe = Path(imageio_ffmpeg.get_ffmpeg_exe())
        if exe.exists():
            return exe
    except Exception:
        pass

    return None


def get_ffprobe_path() -> Optional[Path]:
    """Locates ffprobe.exe if bundled or installed on PATH."""
    candidates = [
        APP_DIR / "ffprobe.exe",
        INTERNAL_DIR / "ffprobe.exe",
        APP_DIR / "bin" / "ffprobe.exe",
        INTERNAL_DIR / "bin" / "ffprobe.exe",
    ]
    for c in candidates:
        if c.exists() and c.is_file():
            return c

    which_fp = shutil.which("ffprobe")
    if which_fp:
        return Path(which_fp)

    return None


def get_ffmpeg_capabilities() -> Dict:
    """Detects available FFmpeg binary, version, and supported video/audio encoders."""
    global _CAPABILITIES_CACHE
    with _CACHE_LOCK:
        if _CAPABILITIES_CACHE is not None:
            return dict(_CAPABILITIES_CACHE)

    ffmpeg_exe = get_ffmpeg_path()
    ffprobe_exe = get_ffprobe_path()

    caps = {
        "ffmpeg_available": ffmpeg_exe is not None,
        "ffmpeg_path": str(ffmpeg_exe) if ffmpeg_exe else "",
        "ffprobe_available": ffprobe_exe is not None,
        "ffprobe_path": str(ffprobe_exe) if ffprobe_exe else "",
        "version": "",
        "encoders": {
            "libx264": False,
            "libx265": False,
            "h264_nvenc": False,
            "hevc_nvenc": False,
            "h264_amf": False,
            "h264_qsv": False,
            "aac": False,
        },
        "supported_formats": ["mp4_h264"],
    }

    if not ffmpeg_exe:
        return caps

    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        ver = subprocess.run(
            [str(ffmpeg_exe), "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=creation_flags,
        )
        if ver.stdout:
            caps["version"] = ver.stdout.splitlines()[0].strip()
    except Exception:
        pass

    try:
        enc = subprocess.run(
            [str(ffmpeg_exe), "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=creation_flags,
        )
        out = enc.stdout or ""
        for name in list(caps["encoders"].keys()):
            if f" {name} " in out or f" {name}\n" in out:
                caps["encoders"][name] = True
    except Exception:
        pass

    formats = []
    if caps["encoders"]["libx264"] or caps["encoders"]["h264_nvenc"]:
        formats.append("mp4_h264")
    if caps["encoders"]["libx265"] or caps["encoders"]["hevc_nvenc"]:
        formats.append("mp4_h265")
    formats.append("mkv")
    caps["supported_formats"] = formats

    with _CACHE_LOCK:
        _CAPABILITIES_CACHE = dict(caps)

    return caps


def check_disk_space(target_dir: Path, required_bytes: int = 500 * 1024 * 1024) -> None:
    """Raises RuntimeError if free disk space on target_dir drive is below required_bytes."""
    target_dir = Path(target_dir)
    check_path = target_dir if target_dir.exists() else target_dir.parent
    while not check_path.exists() and check_path.parent != check_path:
        check_path = check_path.parent
    try:
        usage = shutil.disk_usage(str(check_path))
        if usage.free < required_bytes:
            free_mb = usage.free / (1024 * 1024)
            req_mb = required_bytes / (1024 * 1024)
            raise RuntimeError(
                f"Insufficient disk space on {check_path}: {free_mb:.1f} MB free, "
                f"at least {req_mb:.1f} MB required."
            )
    except RuntimeError:
        raise
    except Exception:
        pass


def run_ffmpeg_command(
    cmd: List[str],
    cancel_event: Optional[threading.Event] = None,
    stderr_line_cb: Optional[Callable[[str], None]] = None,
    process_cb: Optional[Callable[[Optional[subprocess.Popen]], None]] = None,
) -> int:
    """
    Runs an FFmpeg command cleanly without console windows, supporting cooperative cancellation.
    Returns process exit code.
    """
    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creation_flags,
    )
    if process_cb:
        process_cb(proc)

    try:
        if proc.stdout:
            for line in proc.stdout:
                if cancel_event and cancel_event.is_set():
                    try:
                        proc.terminate()
                        proc.kill()
                    except Exception:
                        pass
                    raise InterruptedError("Video processing cancelled by user.")
                if stderr_line_cb:
                    stderr_line_cb(line.strip())
        ret = proc.wait()
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Video processing cancelled by user.")
        return ret
    finally:
        if process_cb:
            process_cb(None)
        try:
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass
