"""
Video Job Manager: Orchestrates single and sequential batch AI video upscaling,
prevents duplicate execution, calculates safe batch sizes from hardware resources,
reports real frame-level progress/FPS/ETA, handles cancellation & cleanup,
and records Video History.
"""

import os
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional

from backend.config import OUTPUT_DIR
from backend.hardware import get_engine_status, get_memory_info
from backend.image_utils import format_file_size
from backend.resource_manager import resource_manager
from backend.storage import add_video_history_record, load_settings
from video_engine.ai_frame_processor import process_frame_batch
from video_engine.audio_handler import extract_audio_stream
from video_engine.ffmpeg_manager import check_disk_space, get_ffmpeg_path
from video_engine.frame_extractor import iter_video_frame_batches
from video_engine.video_encoder import StreamingVideoEncoder
from video_engine.video_inspector import calculate_target_dimensions, inspect_video
from video_engine.video_validator import validate_output_video

MP4_COPY_SAFE_AUDIO = {"AAC", "MP3", "AC3", "EAC3", "ALAC"}


def _safe_batch_size() -> int:
    """Chooses safe frame batch size based on available system RAM and GPU VRAM."""
    try:
        mem = get_memory_info()
        avail_gb = float(mem.get("avail_gb", 4.0))
        status = get_engine_status()
        vram_gb = 0.0
        for d in status.get("vulkan_devices", []):
            vram_gb = max(vram_gb, float(d.get("vram_gb", 0.0)))
        if avail_gb >= 12.0 and vram_gb >= 6.0:
            return 24
        if avail_gb >= 6.0 and vram_gb >= 3.0:
            return 16
        return 8
    except Exception:
        return 8


def _resolve_unique_output_path(out_dir: Path, stem: str, container: str, custom_name: str = "") -> Path:
    ext = ".mkv" if container == "mkv" else ".mp4"
    base_name = Path(custom_name).stem.strip() if custom_name and custom_name.strip() else stem
    candidate = out_dir / f"{base_name}{ext}"
    counter = 1
    while candidate.exists():
        candidate = out_dir / f"{base_name}_{counter}{ext}"
        counter += 1
    return candidate


class VideoJobManager:
    def __init__(self):
        self.is_processing = False
        self.cancel_event = threading.Event()
        self._exec_lock = threading.Lock()
        self._proc_lock = threading.Lock()
        self._active_process = None
        self._active_encoder: Optional[StreamingVideoEncoder] = None

    def _set_active_process(self, proc):
        with self._proc_lock:
            self._active_process = proc

    def cancel(self):
        """Requests cancellation and terminates active subprocesses immediately."""
        self.cancel_event.set()
        with self._proc_lock:
            if self._active_process is not None:
                try:
                    self._active_process.terminate()
                    self._active_process.kill()
                except Exception:
                    pass
            if self._active_encoder is not None:
                try:
                    self._active_encoder.abort()
                except Exception:
                    pass

    def process_single_video(
        self,
        input_path: str | Path,
        options: Optional[Dict] = None,
        progress_cb: Optional[Callable[[Dict], None]] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Dict:
        if not self._exec_lock.acquire(blocking=False):
            raise RuntimeError("Another video processing job is already running.")
        if not resource_manager.acquire_heavy_job("video"):
            self._exec_lock.release()
            raise RuntimeError("Another heavy AI processing job is currently active.")

        self.is_processing = True
        self.cancel_event.clear()
        try:
            return self._run_single_video(input_path, options or {}, progress_cb, log_cb)
        finally:
            self.is_processing = False
            self._active_encoder = None
            self._set_active_process(None)
            resource_manager.release_heavy_job()
            self._exec_lock.release()

    def _run_single_video(
        self,
        input_path: str | Path,
        options: Dict,
        progress_cb: Optional[Callable[[Dict], None]] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Dict:
        def log(msg: str):
            if log_cb:
                log_cb(msg)

        def emit_progress(
            stage: str,
            processed_frames: int,
            total_frames: int,
            percentage: float,
            fps: float = 0.0,
            eta_seconds: Optional[float] = None,
        ):
            if progress_cb:
                progress_cb({
                    "stage": stage,
                    "processed_frames": processed_frames,
                    "total_frames": total_frames,
                    "percentage": round(min(100.0, max(0.0, percentage)), 2),
                    "fps": round(fps, 2),
                    "eta_seconds": round(eta_seconds, 1) if eta_seconds is not None else None,
                })

        if not get_ffmpeg_path():
            raise RuntimeError("FFmpeg binary is missing. Video processing cannot start.")

        src_path = Path(input_path).resolve()
        start_time = time.time()
        record_id = str(uuid.uuid4())

        emit_progress("Inspecting video", 0, 0, 2.0)
        log(f"Inspecting input video: {src_path.name}")
        meta = inspect_video(src_path)

        orig_w = meta["width"]
        orig_h = meta["height"]
        orig_fps = meta["fps"] if meta["fps"] > 0 else 30.0
        total_frames = meta["frame_count"]

        scale = int(options.get("scale", 2))
        target_preset = options.get("target_resolution", "original")
        target_w, target_h = calculate_target_dimensions(orig_w, orig_h, scale, target_preset)

        out_fps_opt = float(options.get("output_fps", 0) or 0)
        target_fps = out_fps_opt if out_fps_opt > 0 else orig_fps
        if out_fps_opt > 0 and meta["duration_seconds"] > 0:
            total_frames = max(1, int(round(meta["duration_seconds"] * target_fps)))

        container = (options.get("output_format", "mp4") or "mp4").lower()
        codec = (options.get("codec", "h264") or "h264").lower()
        if container == "mp4_h265":
            container, codec = "mp4", "h265"
        elif container == "mp4_h264":
            container, codec = "mp4", "h264"

        out_dir = Path(options.get("output_folder") or OUTPUT_DIR).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        check_disk_space(out_dir, required_bytes=max(250 * 1024 * 1024, meta["size_bytes"] * 2))

        default_stem = f"{src_path.stem}_imagine_{target_w}x{target_h}"
        out_path = _resolve_unique_output_path(
            out_dir, default_stem, container, options.get("output_filename", "")
        )

        audio_mode = (options.get("audio_mode", "copy") or "copy").lower()
        if not meta.get("has_audio", False):
            audio_mode = "none"
        elif container == "mp4" and audio_mode == "copy":
            if meta.get("audio_codec", "").upper() not in MP4_COPY_SAFE_AUDIO:
                log(f"Source audio codec ({meta.get('audio_codec')}) is not MP4 copy-safe; transcoding audio to AAC.")
                audio_mode = "aac"

        merged_settings = load_settings()
        for k in ("resource_profile", "low_resource_mode", "cpu_preference"):
            if k in options:
                merged_settings[k] = options[k]
        res_cfg = resource_manager.get_effective_config(merged_settings)

        model = options.get("model", "realesrgan-x4plus")
        mode = options.get("mode", "hybrid")
        req_batch = int(options.get("batch_size", 0) or 0)
        batch_size = min(req_batch, res_cfg["video_batch_size"]) if (req_batch > 0 and res_cfg["low_resource_mode"]) else (req_batch if req_batch > 0 else res_cfg["video_batch_size"])
        req_tile = int(options.get("tile", 0) or 0)
        eff_tile = min(req_tile, res_cfg["effective_tile"]) if (req_tile > 0 and res_cfg["low_resource_mode"]) else (req_tile if req_tile > 0 else res_cfg["effective_tile"])
        options = dict(options)
        options["tile"] = eff_tile
        options["vulkan_threads"] = res_cfg["vulkan_threads"]
        options["low_priority"] = res_cfg["low_priority"]

        log(
            f"Pipeline configured ({res_cfg['label']}): {orig_w}x{orig_h} @ {orig_fps:.2f}fps -> "
            f"{target_w}x{target_h} @ {target_fps:.2f}fps | Model: {model} | Mode: {mode} | "
            f"Tile: {eff_tile} | Batch: {batch_size} | Threads: {res_cfg['ffmpeg_threads']}"
        )

        encoder: Optional[StreamingVideoEncoder] = None
        processed_frames = 0

        try:
            with tempfile.TemporaryDirectory(prefix="imagine_vid_") as tmp_str:
                tmp_dir = Path(tmp_str)

                audio_file = None
                if audio_mode != "none":
                    emit_progress("Extracting audio", 0, total_frames, 5.0)
                    log(f"Extracting audio stream ({audio_mode})...")
                    audio_file = extract_audio_stream(
                        src_path, tmp_dir, audio_mode=audio_mode,
                        cancel_event=self.cancel_event, process_cb=self._set_active_process
                    )

                encoder = StreamingVideoEncoder(
                    output_path=out_path,
                    width=target_w,
                    height=target_h,
                    fps=target_fps,
                    codec=codec,
                    container=container,
                    quality_preset=options.get("quality_preset", "high"),
                    speed_preset=options.get("speed_preset", "medium"),
                    custom_bitrate_kbps=int(options.get("custom_bitrate_kbps", 0) or 0),
                    deblocking=bool(options.get("deblocking", False)),
                    audio_path=audio_file,
                    audio_mode=audio_mode if audio_file else "none",
                    ffmpeg_threads=res_cfg["ffmpeg_threads"],
                    low_priority=res_cfg["low_priority"],
                )
                self._active_encoder = encoder
                encoder.open()

                frame_proc_start = time.time()
                emit_progress("AI Upscaling & Encoding", 0, total_frames, 8.0)

                for batch in iter_video_frame_batches(
                    src_path, orig_w, orig_h, target_fps,
                    batch_size=batch_size,
                    ffmpeg_threads=res_cfg["ffmpeg_threads"],
                    low_priority=res_cfg["low_priority"],
                    cancel_event=self.cancel_event,
                    process_cb=self._set_active_process,
                ):
                    if self.cancel_event.is_set():
                        raise InterruptedError("Video processing cancelled by user.")

                    mem_ok, avail_mb, _ = resource_manager.check_memory_pressure(min_avail_mb=250.0)
                    if not mem_ok:
                        log(f"Low system memory warning ({avail_mb:.0f} MB free). Pausing briefly for OS recovery...")
                        time.sleep(0.5)
                        mem_ok2, avail_mb2, _ = resource_manager.check_memory_pressure(min_avail_mb=200.0)
                        if not mem_ok2:
                            raise RuntimeError(f"System RAM critically low ({avail_mb2:.0f} MB free). Stopped safely to prevent OS freeze.")

                    upscaled_batch = process_frame_batch(
                        batch, tmp_dir, target_w, target_h, options,
                        cancel_event=self.cancel_event,
                        process_cb=self._set_active_process,
                        log_cb=log,
                    )

                    for _, out_frame in upscaled_batch:
                        if self.cancel_event.is_set():
                            raise InterruptedError("Video processing cancelled by user.")
                        encoder.write_frame(out_frame)
                        processed_frames += 1

                    del upscaled_batch
                    del batch

                    elapsed_proc = max(0.001, time.time() - frame_proc_start)
                    cur_fps = processed_frames / elapsed_proc
                    est_total = max(total_frames, processed_frames)
                    pct = 8.0 + (processed_frames / max(1, est_total)) * 86.0
                    eta = ((est_total - processed_frames) / cur_fps) if (cur_fps > 0 and est_total > processed_frames) else None
                    emit_progress(
                        "AI Upscaling & Encoding",
                        processed_frames,
                        est_total,
                        pct,
                        fps=cur_fps,
                        eta_seconds=eta,
                    )

                if processed_frames == 0:
                    raise RuntimeError("No frames were decoded from the input video.")

                emit_progress("Finalizing & muxing", processed_frames, processed_frames, 95.0)
                encoder.close()
                self._active_encoder = None

            emit_progress("Validating output", processed_frames, processed_frames, 98.0)
            out_meta = validate_output_video(
                out_path, target_w, target_h, expect_audio=(audio_file is not None)
            )
            elapsed = round(time.time() - start_time, 2)
            emit_progress("Complete", processed_frames, processed_frames, 100.0)
            log(f"Completed in {elapsed}s -> {out_path.name} ({out_meta['size_formatted']})")

            record = {
                "id": record_id,
                "original_name": src_path.name,
                "output_name": out_path.name,
                "original_path": str(src_path),
                "output_path": str(out_path),
                "original_dims": meta["resolution"],
                "output_dims": f"{target_w}x{target_h}",
                "duration_seconds": meta["duration_seconds"],
                "duration_formatted": meta["duration_formatted"],
                "fps": round(target_fps, 2),
                "model": model,
                "scale": f"{scale}x",
                "codec": codec.upper(),
                "mode": mode,
                "status": "success",
                "error_message": "",
                "processing_duration_seconds": elapsed,
                "output_size_bytes": out_meta["size_bytes"],
                "output_size_formatted": out_meta["size_formatted"],
                "processed_frames": processed_frames,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            add_video_history_record(record)
            return record

        except InterruptedError as ie:
            if encoder:
                encoder.abort()
            if out_path.exists():
                try:
                    out_path.unlink()
                except Exception:
                    pass
            elapsed = round(time.time() - start_time, 2)
            emit_progress("Cancelled", processed_frames, total_frames, 0.0)
            add_video_history_record({
                "id": record_id,
                "original_name": src_path.name,
                "output_name": "",
                "original_path": str(src_path),
                "output_path": "",
                "original_dims": meta.get("resolution", ""),
                "output_dims": f"{target_w}x{target_h}",
                "duration_seconds": meta.get("duration_seconds", 0.0),
                "duration_formatted": meta.get("duration_formatted", "00:00"),
                "fps": round(target_fps, 2),
                "model": model,
                "scale": f"{scale}x",
                "codec": codec.upper(),
                "mode": mode,
                "status": "cancelled",
                "error_message": str(ie),
                "processing_duration_seconds": elapsed,
                "output_size_bytes": 0,
                "output_size_formatted": "0 B",
                "processed_frames": processed_frames,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            raise

        except Exception as e:
            if encoder:
                encoder.abort()
            if out_path.exists():
                try:
                    out_path.unlink()
                except Exception:
                    pass
            elapsed = round(time.time() - start_time, 2)
            emit_progress("Failed", processed_frames, total_frames, 0.0)
            add_video_history_record({
                "id": record_id,
                "original_name": src_path.name,
                "output_name": "",
                "original_path": str(src_path),
                "output_path": "",
                "original_dims": meta.get("resolution", "") if "meta" in locals() else "",
                "output_dims": f"{target_w}x{target_h}" if "target_w" in locals() else "",
                "duration_seconds": meta.get("duration_seconds", 0.0) if "meta" in locals() else 0.0,
                "duration_formatted": meta.get("duration_formatted", "00:00") if "meta" in locals() else "00:00",
                "fps": round(target_fps, 2) if "target_fps" in locals() else 0.0,
                "model": model,
                "scale": f"{scale}x",
                "codec": codec.upper(),
                "mode": mode,
                "status": "failed",
                "error_message": str(e),
                "processing_duration_seconds": elapsed,
                "output_size_bytes": 0,
                "output_size_formatted": "0 B",
                "processed_frames": processed_frames,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
            raise

    def process_batch_videos(
        self,
        file_paths: List[str],
        options: Optional[Dict] = None,
        item_progress_cb: Optional[Callable[[str, Dict], None]] = None,
        overall_cb: Optional[Callable[[Dict], None]] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Dict:
        if not self._exec_lock.acquire(blocking=False):
            raise RuntimeError("Another video processing job is already running.")

        self.is_processing = True
        self.cancel_event.clear()
        total = len(file_paths)
        success_count = 0
        failed_count = 0
        results = []

        try:
            for idx, fpath in enumerate(file_paths):
                if self.cancel_event.is_set():
                    break
                fname = Path(fpath).name
                if overall_cb:
                    overall_cb({
                        "percentage": round((idx / max(1, total)) * 100.0, 2),
                        "current_index": idx + 1,
                        "total_files": total,
                        "success_count": success_count,
                        "failed_count": failed_count,
                        "current_filename": fname,
                    })

                def _on_item(info: Dict):
                    if item_progress_cb:
                        item_progress_cb(fname, info)

                try:
                    res = self._run_single_video(fpath, options or {}, progress_cb=_on_item, log_cb=log_cb)
                    success_count += 1
                    results.append(res)
                except InterruptedError:
                    break
                except Exception as e:
                    failed_count += 1
                    if log_cb:
                        log_cb(f"Failed video '{fname}': {e}")
                    results.append({"original_name": fname, "status": "failed", "error_message": str(e)})

            if overall_cb:
                overall_cb({
                    "percentage": 100.0 if not self.cancel_event.is_set() else round((idx / max(1, total)) * 100.0, 2),
                    "current_index": total,
                    "total_files": total,
                    "success_count": success_count,
                    "failed_count": failed_count,
                    "current_filename": "",
                })
            return {
                "total": total,
                "success": success_count,
                "failed": failed_count,
                "cancelled": self.cancel_event.is_set(),
                "results": results,
            }
        finally:
            self.is_processing = False
            self._active_encoder = None
            self._set_active_process(None)
            self._exec_lock.release()
