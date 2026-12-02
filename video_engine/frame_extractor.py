"""
Streaming FFmpeg frame extractor that yields manageable frame batches
without loading the entire video into RAM.
"""

import os
import subprocess
import threading
from pathlib import Path
from typing import Iterator, List, Tuple, Optional, Callable
import numpy as np

from video_engine.ffmpeg_manager import get_ffmpeg_path


def iter_video_frame_batches(
    input_video: Path,
    width: int,
    height: int,
    target_fps: float,
    batch_size: int = 16,
    ffmpeg_threads: int = 0,
    low_priority: bool = False,
    cancel_event: Optional[threading.Event] = None,
    process_cb: Optional[Callable[[Optional[subprocess.Popen]], None]] = None,
) -> Iterator[List[Tuple[int, np.ndarray]]]:
    """
    Streams decoded RGB24 frames from FFmpeg in batches of `batch_size`.
    Normalizes VFR inputs to constant `target_fps` via `-vf fps=...` to preserve A/V sync.
    """
    ffmpeg_exe = get_ffmpeg_path()
    if not ffmpeg_exe:
        raise RuntimeError("FFmpeg binary not found. Cannot extract video frames.")

    frame_bytes = width * height * 3
    if frame_bytes <= 0:
        raise ValueError(f"Invalid video dimensions: {width}x{height}")

    cmd = [
        str(ffmpeg_exe),
        "-hide_banner",
        "-loglevel", "error",
    ]
    if ffmpeg_threads and ffmpeg_threads > 0:
        cmd.extend(["-threads", str(int(ffmpeg_threads))])
    cmd.extend(["-i", str(input_video)])
    if target_fps > 0:
        cmd.extend(["-vf", f"fps={target_fps:.6f}"])
    cmd.extend([
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-vsync", "cfr" if target_fps > 0 else "passthrough",
        "pipe:1",
    ])

    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    if os.name == "nt" and low_priority:
        creation_flags |= subprocess.BELOW_NORMAL_PRIORITY_CLASS
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=frame_bytes * 2,
        creationflags=creation_flags,
    )
    if process_cb:
        process_cb(proc)

    batch: List[Tuple[int, np.ndarray]] = []
    frame_idx = 0
    try:
        while True:
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Video processing cancelled during frame extraction.")

            raw = proc.stdout.read(frame_bytes) if proc.stdout else b""
            if not raw or len(raw) < frame_bytes:
                break

            frame_arr = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3)).copy()
            batch.append((frame_idx, frame_arr))
            frame_idx += 1

            if len(batch) >= batch_size:
                yield batch
                batch = []

        if batch:
            yield batch

        ret = proc.wait()
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Video processing cancelled.")
        if ret != 0 and frame_idx == 0:
            err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            raise RuntimeError(f"Failed to extract frames from video: {err.strip() or f'exit code {ret}'}")
    finally:
        if process_cb:
            process_cb(None)
        try:
            if proc.stdout:
                proc.stdout.close()
            if proc.stderr:
                proc.stderr.close()
            if proc.poll() is None:
                proc.kill()
        except Exception:
            pass
