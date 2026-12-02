"""
Audio stream extraction and preservation handler (copy or AAC encode).
Handles silent videos gracefully.
"""

import threading
from pathlib import Path
from typing import Optional, Callable

from video_engine.ffmpeg_manager import get_ffmpeg_path, run_ffmpeg_command


def extract_audio_stream(
    input_video: Path,
    temp_dir: Path,
    audio_mode: str = "copy",
    cancel_event: Optional[threading.Event] = None,
    process_cb: Optional[Callable] = None,
) -> Optional[Path]:
    """
    Extracts audio from input_video into temp_dir.
    audio_mode: 'copy', 'aac', or 'none'
    Returns Path to extracted audio file, or None if no audio / mode == 'none'.
    """
    if audio_mode == "none":
        return None

    ffmpeg_exe = get_ffmpeg_path()
    if not ffmpeg_exe:
        return None

    # Use .mka (Matroska audio) for stream copy so any codec (AAC, Opus, MP3, AC3, PCM) copies losslessly
    if audio_mode == "aac":
        out_audio = temp_dir / "audio.m4a"
        cmd = [
            str(ffmpeg_exe), "-y",
            "-i", str(input_video),
            "-vn",
            "-c:a", "aac",
            "-b:a", "192k",
            str(out_audio),
        ]
    else:
        out_audio = temp_dir / "audio.mka"
        cmd = [
            str(ffmpeg_exe), "-y",
            "-i", str(input_video),
            "-vn",
            "-c:a", "copy",
            str(out_audio),
        ]

    ret = run_ffmpeg_command(cmd, cancel_event=cancel_event, process_cb=process_cb)
    if ret == 0 and out_audio.exists() and out_audio.stat().st_size > 0:
        return out_audio

    # Fallback: if stream copy failed (e.g., incompatible codec), transcode to AAC
    if audio_mode == "copy":
        out_aac = temp_dir / "audio.m4a"
        cmd_aac = [
            str(ffmpeg_exe), "-y",
            "-i", str(input_video),
            "-vn",
            "-c:a", "aac",
            "-b:a", "192k",
            str(out_aac),
        ]
        ret2 = run_ffmpeg_command(cmd_aac, cancel_event=cancel_event, process_cb=process_cb)
        if ret2 == 0 and out_aac.exists() and out_aac.stat().st_size > 0:
            return out_aac

    return None
