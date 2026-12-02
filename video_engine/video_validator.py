"""
Post-encoding output video validator.
Verifies output file exists, is non-empty, has expected resolution, and preserves audio when requested.
"""

from pathlib import Path
from typing import Dict
from video_engine.video_inspector import inspect_video


def validate_output_video(
    output_path: Path,
    expected_w: int,
    expected_h: int,
    expect_audio: bool = False,
) -> Dict:
    p = Path(output_path)
    if not p.exists() or not p.is_file():
        raise RuntimeError(f"Output video was not created: {p}")
    if p.stat().st_size == 0:
        raise RuntimeError("Output video file is empty (0 bytes).")

    meta = inspect_video(p)
    if meta["width"] != expected_w or meta["height"] != expected_h:
        raise RuntimeError(
            f"Output dimensions mismatch: expected {expected_w}x{expected_h}, "
            f"got {meta['width']}x{meta['height']}."
        )

    if expect_audio and not meta.get("has_audio", False):
        raise RuntimeError("Expected audio stream in output video, but none was found.")

    return meta
