"""
IMAGINE Video Processing Engine.
Modular FFmpeg + Real-ESRGAN NCNN Vulkan frame-based AI video upscaling pipeline.
"""

from video_engine.ffmpeg_manager import (
    get_ffmpeg_path,
    get_ffprobe_path,
    get_ffmpeg_capabilities,
    check_disk_space,
)
from video_engine.video_inspector import (
    SUPPORTED_VIDEO_EXTENSIONS,
    inspect_video,
    calculate_target_dimensions,
)
from video_engine.video_job_manager import VideoJobManager

__all__ = [
    "get_ffmpeg_path",
    "get_ffprobe_path",
    "get_ffmpeg_capabilities",
    "check_disk_space",
    "SUPPORTED_VIDEO_EXTENSIONS",
    "inspect_video",
    "calculate_target_dimensions",
    "VideoJobManager",
]
