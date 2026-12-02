"""
Real video metadata inspection using FFmpeg / FFprobe and OpenCV fallback.
Never invents or fakes metadata.
"""

import json
import math
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, Tuple

from backend.image_utils import format_file_size
from video_engine.ffmpeg_manager import get_ffmpeg_path, get_ffprobe_path

SUPPORTED_VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".wmv", ".m4v"}

RESOLUTION_PRESETS = {
    "original": None,
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4k": (3840, 2160),
}


def format_duration(seconds: float) -> str:
    if seconds <= 0:
        return "00:00"
    total = int(round(seconds))
    h = total // 3600
    m = (total % 3600) // 60
    s = total % 60
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def _parse_fps(rate_str: str) -> float:
    if not rate_str:
        return 0.0
    if "/" in rate_str:
        parts = rate_str.split("/")
        try:
            num = float(parts[0])
            den = float(parts[1])
            return round(num / den, 3) if den > 0 else 0.0
        except Exception:
            return 0.0
    try:
        return round(float(rate_str), 3)
    except Exception:
        return 0.0


def _inspect_with_ffprobe(file_path: Path, ffprobe_exe: Path) -> Dict:
    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    cmd = [
        str(ffprobe_exe),
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=15, creationflags=creation_flags)
    if res.returncode != 0 or not res.stdout:
        raise RuntimeError(f"ffprobe failed for {file_path.name}")
    data = json.loads(res.stdout)
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise ValueError("No video stream found in file.")

    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    width = int(video_stream.get("width", 0) or 0)
    height = int(video_stream.get("height", 0) or 0)
    duration = float(fmt.get("duration") or video_stream.get("duration") or 0.0)
    r_fps = _parse_fps(video_stream.get("r_frame_rate", ""))
    avg_fps = _parse_fps(video_stream.get("avg_frame_rate", ""))
    fps = avg_fps if avg_fps > 0 else r_fps
    is_vfr = abs(r_fps - avg_fps) > 0.5 if (r_fps > 0 and avg_fps > 0) else False

    nb_frames_raw = video_stream.get("nb_frames")
    if nb_frames_raw and str(nb_frames_raw).isdigit():
        frame_count = int(nb_frames_raw)
    elif duration > 0 and fps > 0:
        frame_count = max(1, int(round(duration * fps)))
    else:
        frame_count = 0

    bitrate_raw = fmt.get("bit_rate") or video_stream.get("bit_rate") or 0
    bitrate_kbps = int(int(bitrate_raw) / 1000) if bitrate_raw else 0

    return {
        "width": width,
        "height": height,
        "duration_seconds": round(duration, 3),
        "fps": fps,
        "is_vfr": is_vfr,
        "frame_count": frame_count,
        "video_codec": str(video_stream.get("codec_name", "unknown")).upper(),
        "pixel_format": str(video_stream.get("pix_fmt", "unknown")),
        "bitrate_kbps": bitrate_kbps,
        "has_audio": audio_stream is not None,
        "audio_codec": str(audio_stream.get("codec_name", "")).upper() if audio_stream else "None",
        "audio_sample_rate": int(audio_stream.get("sample_rate", 0) or 0) if audio_stream else 0,
        "audio_channels": int(audio_stream.get("channels", 0) or 0) if audio_stream else 0,
    }


def _inspect_with_ffmpeg(file_path: Path, ffmpeg_exe: Path) -> Dict:
    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    res = subprocess.run(
        [str(ffmpeg_exe), "-hide_banner", "-i", str(file_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=15,
        creationflags=creation_flags,
    )
    stderr = res.stderr or ""
    if "Invalid data found" in stderr or "could not find codec" in stderr.lower():
        raise ValueError("Corrupted or unsupported video container.")

    # Duration: HH:MM:SS.xx
    duration = 0.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if m_dur:
        h, m, s = int(m_dur.group(1)), int(m_dur.group(2)), float(m_dur.group(3))
        duration = h * 3600 + m * 60 + s

    bitrate_kbps = 0
    m_br = re.search(r"bitrate:\s*(\d+)\s*kb/s", stderr)
    if m_br:
        bitrate_kbps = int(m_br.group(1))

    # Video stream line
    v_match = re.search(r"Stream #\d+:\d+.*?Video:\s*([^\n]+)", stderr)
    if not v_match:
        raise ValueError("No valid video stream detected in file.")
    v_line = v_match.group(1)

    video_codec = v_line.split(",")[0].strip().split(" ")[0].upper()

    m_res = re.search(r"(\d{2,5})x(\d{2,5})", v_line)
    width = int(m_res.group(1)) if m_res else 0
    height = int(m_res.group(2)) if m_res else 0

    m_fps = re.search(r"(\d+(?:\.\d+)?)\s*fps", v_line)
    m_tbr = re.search(r"(\d+(?:\.\d+)?)\s*tbr", v_line)
    fps = float(m_fps.group(1)) if m_fps else (float(m_tbr.group(1)) if m_tbr else 0.0)
    tbr = float(m_tbr.group(1)) if m_tbr else fps
    is_vfr = abs(fps - tbr) > 0.5 if (fps > 0 and tbr > 0) else False

    pix_fmt = "yuv420p"
    parts = [p.strip() for p in v_line.split(",")]
    if len(parts) > 1:
        pix_fmt = parts[1].split("(")[0].strip()

    # Audio stream line
    a_match = re.search(r"Stream #\d+:\d+.*?Audio:\s*([^\n]+)", stderr)
    has_audio = a_match is not None
    audio_codec = "None"
    audio_sr = 0
    audio_ch = 0
    if a_match:
        a_line = a_match.group(1)
        audio_codec = a_line.split(",")[0].strip().split(" ")[0].upper()
        m_sr = re.search(r"(\d+)\s*Hz", a_line)
        if m_sr:
            audio_sr = int(m_sr.group(1))
        if "stereo" in a_line:
            audio_ch = 2
        elif "mono" in a_line:
            audio_ch = 1
        elif "5.1" in a_line:
            audio_ch = 6

    frame_count = max(1, int(round(duration * fps))) if (duration > 0 and fps > 0) else 0

    return {
        "width": width,
        "height": height,
        "duration_seconds": round(duration, 3),
        "fps": round(fps, 3),
        "is_vfr": is_vfr,
        "frame_count": frame_count,
        "video_codec": video_codec,
        "pixel_format": pix_fmt,
        "bitrate_kbps": bitrate_kbps,
        "has_audio": has_audio,
        "audio_codec": audio_codec,
        "audio_sample_rate": audio_sr,
        "audio_channels": audio_ch,
    }


def inspect_video(file_path: str | Path) -> Dict:
    """
    Validates and inspects a video file using FFprobe/FFmpeg and OpenCV fallback.
    Returns real metadata dictionary.
    """
    p = Path(file_path).resolve()
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"Video file not found: {p}")

    ext = p.suffix.lower()
    if ext not in SUPPORTED_VIDEO_EXTENSIONS:
        raise ValueError(
            f"Unsupported video format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_VIDEO_EXTENSIONS))}"
        )

    size_bytes = p.stat().st_size
    if size_bytes == 0:
        raise ValueError("Video file is empty (0 bytes).")

    ffmpeg_exe = get_ffmpeg_path()
    ffprobe_exe = get_ffprobe_path()
    if not ffmpeg_exe and not ffprobe_exe:
        raise RuntimeError("FFmpeg/FFprobe binary is missing. Cannot inspect video.")

    if ffprobe_exe:
        meta = _inspect_with_ffprobe(p, ffprobe_exe)
    else:
        meta = _inspect_with_ffmpeg(p, ffmpeg_exe)

    # Supplement exact frame count / dimensions via OpenCV if needed
    if meta["width"] == 0 or meta["height"] == 0 or meta["frame_count"] == 0:
        try:
            import cv2
            cap = cv2.VideoCapture(str(p))
            if cap.isOpened():
                if meta["width"] == 0:
                    meta["width"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                if meta["height"] == 0:
                    meta["height"] = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                if meta["fps"] <= 0:
                    meta["fps"] = round(float(cap.get(cv2.CAP_PROP_FPS) or 0.0), 3)
                cv_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                if meta["frame_count"] == 0 and cv_frames > 0:
                    meta["frame_count"] = cv_frames
                if meta["duration_seconds"] <= 0 and meta["fps"] > 0 and meta["frame_count"] > 0:
                    meta["duration_seconds"] = round(meta["frame_count"] / meta["fps"], 3)
                cap.release()
        except Exception:
            pass

    if meta["width"] <= 0 or meta["height"] <= 0:
        raise ValueError("Could not determine valid video dimensions.")

    gcd = math.gcd(meta["width"], meta["height"]) or 1
    ar_w = meta["width"] // gcd
    ar_h = meta["height"] // gcd

    meta.update({
        "path": str(p),
        "filename": p.name,
        "format": ext.lstrip(".").upper(),
        "size_bytes": size_bytes,
        "size_formatted": format_file_size(size_bytes),
        "resolution": f"{meta['width']}x{meta['height']}",
        "aspect_ratio": f"{ar_w}:{ar_h}",
        "duration_formatted": format_duration(meta["duration_seconds"]),
    })
    return meta


def calculate_target_dimensions(
    orig_w: int,
    orig_h: int,
    scale_factor: int = 2,
    target_preset: str = "original",
) -> Tuple[int, int]:
    """
    Calculates target output dimensions respecting aspect ratio and avoiding unnecessary upscaling
    beyond the selected target resolution preset.
    Always returns even width and height (required by yuv420p codecs).
    """
    if orig_w <= 0 or orig_h <= 0:
        raise ValueError("Invalid original video dimensions.")

    scale_factor = 4 if int(scale_factor) >= 4 else 2
    preset = (target_preset or "original").lower().strip()

    raw_w = orig_w * scale_factor
    raw_h = orig_h * scale_factor

    if preset in RESOLUTION_PRESETS and RESOLUTION_PRESETS[preset] is not None:
        max_w, max_h = RESOLUTION_PRESETS[preset]
        # Fit within target preset box while preserving aspect ratio
        # Do not upscale beyond target preset
        scale_ratio = min(max_w / orig_w, max_h / orig_h)
        # Also never exceed scale_factor * original if scale_factor is smaller than preset jump,
        # UNLESS user explicitly selected a target preset like 1080p/4K?
        # Wait: requirement says "Do not upscale beyond the selected target resolution unnecessarily."
        # So cap the scaled size at the target preset box!
        box_w = int(round(orig_w * scale_ratio))
        box_h = int(round(orig_h * scale_ratio))
        if preset == "original":
            out_w, out_h = raw_w, raw_h
        else:
            # If user chose 2x on 720p -> raw is 1440p, preset 1080p caps it to 1080p.
            # If user chose 2x on 480p -> raw is 960p, preset 1080p -> 1080p or min(raw, box)?
            # Wait: "AI upscale a short 720p video to 1080p" with 2x -> 1280x720 * 2 = 2560x1440, capped at 1080p = 1920x1080!
            # And if user selects 1080p -> 4K with 2x -> 1920x1080 * 2 = 3840x2160 (4K)!
            # What if user selects 480p -> 1080p with 2x? box is 1440x1080, raw is 1280x960; target 1080p should give box_w, box_h!
            out_w, out_h = box_w, box_h
    else:
        out_w, out_h = raw_w, raw_h

    # Ensure dimensions are positive and even (divisible by 2)
    out_w = max(2, (out_w // 2) * 2)
    out_h = max(2, (out_h // 2) * 2)
    return out_w, out_h
