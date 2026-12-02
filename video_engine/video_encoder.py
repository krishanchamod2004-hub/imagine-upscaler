"""
Streaming FFmpeg video encoder that accepts upscaled RGB24 frames via stdin pipe,
applies optional FFmpeg deblocking, merges preserved/AAC audio, and writes final MP4/MKV.
"""

import os
import subprocess
import threading
from pathlib import Path
from typing import Optional

from video_engine.ffmpeg_manager import get_ffmpeg_path, get_ffmpeg_capabilities


class StreamingVideoEncoder:
    """
    Writes upscaled RGB24 frames incrementally to FFmpeg stdin to avoid storing
    thousands of large PNGs or holding the entire video in RAM.
    """

    def __init__(
        self,
        output_path: Path,
        width: int,
        height: int,
        fps: float,
        codec: str = "h264",
        container: str = "mp4",
        quality_preset: str = "high",
        speed_preset: str = "medium",
        custom_bitrate_kbps: int = 0,
        deblocking: bool = False,
        audio_path: Optional[Path] = None,
        audio_mode: str = "copy",
        ffmpeg_threads: int = 0,
        low_priority: bool = False,
    ):
        self.output_path = Path(output_path)
        self.width = width
        self.height = height
        self.fps = fps if fps > 0 else 30.0
        self.codec = (codec or "h264").lower()
        self.container = (container or "mp4").lower()
        self.quality_preset = (quality_preset or "high").lower()
        self.speed_preset = (speed_preset or "medium").lower()
        self.custom_bitrate_kbps = int(custom_bitrate_kbps or 0)
        self.deblocking = bool(deblocking)
        self.audio_path = Path(audio_path) if audio_path else None
        self.audio_mode = (audio_mode or "copy").lower()
        self.ffmpeg_threads = int(ffmpeg_threads or 0)
        self.low_priority = bool(low_priority)
        self.proc: Optional[subprocess.Popen] = None
        self._stderr_output = ""
        self._stderr_thread: Optional[threading.Thread] = None

    def _resolve_video_codec(self) -> str:
        caps = get_ffmpeg_capabilities()
        encs = caps.get("encoders", {})
        if self.codec in ("h265", "hevc") and encs.get("libx265"):
            return "libx265"
        return "libx264"

    def _resolve_crf(self) -> str:
        crf_map = {
            "lossless": "14",
            "high": "18",
            "balanced": "21",
            "compact": "25",
        }
        return crf_map.get(self.quality_preset, "18")

    def open(self):
        ffmpeg_exe = get_ffmpeg_path()
        if not ffmpeg_exe:
            raise RuntimeError("FFmpeg binary not found. Cannot encode output video.")

        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        vcodec = self._resolve_video_codec()

        cmd = [
            str(ffmpeg_exe),
            "-y",
            "-hide_banner",
            "-loglevel", "warning",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.width}x{self.height}",
            "-r", f"{self.fps:.6f}",
            "-i", "pipe:0",
        ]

        has_audio_file = self.audio_path is not None and self.audio_path.exists() and self.audio_mode != "none"
        if has_audio_file:
            cmd.extend(["-i", str(self.audio_path)])

        if self.deblocking:
            cmd.extend(["-vf", "deblock=filter=weak:block=4"])

        cmd.extend(["-c:v", vcodec])

        allowed_presets = {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower"}
        preset = self.speed_preset if self.speed_preset in allowed_presets else "medium"
        cmd.extend(["-preset", preset])

        if self.custom_bitrate_kbps > 0:
            cmd.extend([
                "-b:v", f"{self.custom_bitrate_kbps}k",
                "-maxrate", f"{int(self.custom_bitrate_kbps * 1.5)}k",
                "-bufsize", f"{int(self.custom_bitrate_kbps * 2)}k",
            ])
        else:
            cmd.extend(["-crf", self._resolve_crf()])

        cmd.extend(["-pix_fmt", "yuv420p"])
        if vcodec == "libx265" and self.container == "mp4":
            cmd.extend(["-tag:v", "hvc1"])

        if has_audio_file:
            if self.audio_mode == "aac":
                cmd.extend(["-c:a", "aac", "-b:a", "192k"])
            else:
                # If container is MP4 and audio was extracted as .mka with non-mp4 codec, ffmpeg may need aac
                if self.container == "mp4" and self.audio_path.suffix.lower() == ".mka":
                    cmd.extend(["-c:a", "copy"])
                else:
                    cmd.extend(["-c:a", "copy"])
            cmd.extend(["-shortest"])

        if self.ffmpeg_threads > 0:
            cmd.extend(["-threads", str(self.ffmpeg_threads)])

        if self.container == "mp4":
            cmd.extend(["-movflags", "+faststart"])

        cmd.append(str(self.output_path))

        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        if os.name == "nt" and self.low_priority:
            creation_flags |= subprocess.BELOW_NORMAL_PRIORITY_CLASS
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=creation_flags,
        )

        def _drain_stderr():
            try:
                if self.proc and self.proc.stderr:
                    self._stderr_output = self.proc.stderr.read().decode("utf-8", errors="replace")
            except Exception:
                pass

        self._stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
        self._stderr_thread.start()

    def write_frame(self, frame_rgb) -> None:
        if not self.proc or not self.proc.stdin:
            raise RuntimeError("Video encoder is not open.")
        if self.proc.poll() is not None:
            raise RuntimeError(f"Video encoder exited unexpectedly: {self._stderr_output.strip()}")
        self.proc.stdin.write(frame_rgb.tobytes())

    def close(self) -> None:
        if not self.proc:
            return
        try:
            if self.proc.stdin:
                self.proc.stdin.flush()
                self.proc.stdin.close()
        except Exception:
            pass
        ret = self.proc.wait()
        if self._stderr_thread:
            self._stderr_thread.join(timeout=3)
        if ret != 0:
            raise RuntimeError(f"FFmpeg encoding failed (exit {ret}): {self._stderr_output.strip()}")

    def abort(self) -> None:
        if not self.proc:
            return
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        try:
            if self.proc.poll() is None:
                self.proc.terminate()
                self.proc.kill()
            self.proc.wait(timeout=3)
        except Exception:
            pass
