"""
AI Frame Processor using Real-ESRGAN NCNN Vulkan (directory batch mode)
with automatic GPU OOM tile-halving retry, CPU Lanczos fallback,
AI enhancement strength blending, and optional noise reduction / sharpening.
"""

import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import List, Tuple, Optional, Callable
import cv2
import numpy as np

from backend.config import APP_DIR, ENGINE_PATH, MODELS_DIR


def _apply_pre_filters(
    frame_rgb: np.ndarray,
    noise_reduction: float = 0.0,
) -> np.ndarray:
    """Applies optional gentle noise reduction before AI upscaling."""
    if noise_reduction <= 0.0:
        return frame_rgb
    # Map 0..100 -> bilateral filter strength
    strength = min(1.0, max(0.0, noise_reduction / 100.0))
    sigma_color = 15.0 + strength * 45.0
    sigma_space = 5.0 + strength * 10.0
    bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
    filtered = cv2.bilateralFilter(bgr, d=5, sigmaColor=sigma_color, sigmaSpace=sigma_space)
    return cv2.cvtColor(filtered, cv2.COLOR_BGR2RGB)


def _apply_post_filters(
    frame_rgb: np.ndarray,
    sharpening: float = 0.0,
) -> np.ndarray:
    """Applies optional unsharp-mask sharpening after upscaling."""
    if sharpening <= 0.0:
        return frame_rgb
    amount = min(1.5, max(0.0, (sharpening / 100.0) * 1.2))
    blurred = cv2.GaussianBlur(frame_rgb, (0, 0), sigmaX=1.2)
    sharpened = cv2.addWeighted(frame_rgb, 1.0 + amount, blurred, -amount, 0)
    return np.clip(sharpened, 0, 255).astype(np.uint8)


def _resize_rgb(frame_rgb: np.ndarray, target_w: int, target_h: int) -> np.ndarray:
    h, w = frame_rgb.shape[:2]
    if w == target_w and h == target_h:
        return frame_rgb
    interp = cv2.INTER_AREA if (target_w < w or target_h < h) else cv2.INTER_LANCZOS4
    return cv2.resize(frame_rgb, (target_w, target_h), interpolation=interp)


def _resolve_model_for_scale(model: str, scale: int) -> Tuple[str, int]:
    """
    Resolves the actual model file prefix and native scale.
    For realesr-animevideov3, maps to -x2 / -x3 / -x4 if present.
    """
    if model == "realesr-animevideov3":
        candidate = f"realesr-animevideov3-x{4 if scale >= 4 else 2}"
        if (MODELS_DIR / f"{candidate}.bin").exists():
            return candidate, (4 if scale >= 4 else 2)
    return model, 4


def process_frame_batch(
    batch: List[Tuple[int, np.ndarray]],
    temp_dir: Path,
    target_w: int,
    target_h: int,
    options: dict,
    cancel_event: Optional[threading.Event] = None,
    process_cb: Optional[Callable[[Optional[subprocess.Popen]], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> List[Tuple[int, np.ndarray]]:
    """
    Processes a batch of (frame_idx, rgb_ndarray) frames through Real-ESRGAN NCNN Vulkan
    or CPU Lanczos fallback, returning upscaled (frame_idx, rgb_ndarray) at (target_w, target_h).
    """
    mode = options.get("mode", "hybrid")
    model = options.get("model", "realesrgan-x4plus")
    scale = int(options.get("scale", 2))
    tile = int(options.get("tile", 128))
    gpu_id = int(options.get("gpu_id", 0))
    ai_strength = float(options.get("ai_strength", 100.0))  # 0 - 100%
    noise_reduction = float(options.get("noise_reduction", 0.0))  # 0 - 100
    sharpening = float(options.get("sharpening", 0.0))  # 0 - 100
    frame_quality = options.get("frame_quality", "balanced")  # fast, balanced, high
    vulkan_threads = str(options.get("vulkan_threads") or ("1:2:2" if frame_quality == "fast" else "1:1:1"))
    low_priority = bool(options.get("low_priority", False))

    resolved_model, model_scale = _resolve_model_for_scale(model, scale)

    # Check if AI GPU engine and model are available
    use_ai = (
        mode == "hybrid"
        and ai_strength > 0
        and ENGINE_PATH.exists()
        and (MODELS_DIR / f"{resolved_model}.param").exists()
        and (MODELS_DIR / f"{resolved_model}.bin").exists()
    )

    if mode == "hybrid" and not use_ai and log_cb:
        log_cb(f"AI engine or model '{resolved_model}' unavailable; using CPU Lanczos fallback.")

    batch_in_dir = temp_dir / "batch_in"
    batch_out_dir = temp_dir / "batch_out"
    shutil.rmtree(batch_in_dir, ignore_errors=True)
    shutil.rmtree(batch_out_dir, ignore_errors=True)
    batch_in_dir.mkdir(parents=True, exist_ok=True)
    batch_out_dir.mkdir(parents=True, exist_ok=True)

    preprocessed: List[Tuple[int, np.ndarray]] = []
    for idx, frame in batch:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled during frame preprocessing.")
        clean_frame = _apply_pre_filters(frame, noise_reduction)
        preprocessed.append((idx, clean_frame))
        if use_ai:
            bgr = cv2.cvtColor(clean_frame, cv2.COLOR_RGB2BGR)
            cv2.imwrite(str(batch_in_dir / f"f_{idx:08d}.png"), bgr)

    ai_success = False
    if use_ai:
        active_tile = tile if tile > 0 else 128
        for attempt in range(3):
            if cancel_event and cancel_event.is_set():
                raise InterruptedError("Cancelled before GPU batch inference.")

            cmd = [
                str(ENGINE_PATH),
                "-i", str(batch_in_dir),
                "-o", str(batch_out_dir),
                "-m", str(MODELS_DIR),
                "-n", resolved_model,
                "-s", str(model_scale),
                "-t", str(active_tile),
                "-g", str(gpu_id),
                "-j", vulkan_threads,
                "-f", "png",
            ]
            if frame_quality == "high":
                cmd.append("-x")  # TTA mode for highest frame quality

            creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            if os.name == "nt" and low_priority:
                creation_flags |= subprocess.BELOW_NORMAL_PRIORITY_CLASS
            proc = subprocess.Popen(
                cmd,
                cwd=str(APP_DIR),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creation_flags,
            )
            if process_cb:
                process_cb(proc)

            out_lines = []
            try:
                if proc.stdout:
                    for line in proc.stdout:
                        if cancel_event and cancel_event.is_set():
                            proc.terminate()
                            proc.kill()
                            raise InterruptedError("Cancelled during GPU batch inference.")
                        out_lines.append(line.strip())
                ret = proc.wait()
            finally:
                if process_cb:
                    process_cb(None)
                try:
                    if proc.poll() is None:
                        proc.kill()
                except Exception:
                    pass

            if ret == 0 and len(list(batch_out_dir.glob("*.png"))) == len(preprocessed):
                ai_success = True
                break

            combined_out = "\n".join(out_lines).lower()
            is_oom = any(k in combined_out for k in ["vkallocatememory", "out of memory", "memory", "failed"])
            if is_oom and active_tile > 32:
                next_tile = max(32, active_tile // 2)
                if log_cb:
                    log_cb(f"GPU memory pressure detected (tile {active_tile}). Retrying batch with tile {next_tile}...")
                active_tile = next_tile
                shutil.rmtree(batch_out_dir, ignore_errors=True)
                batch_out_dir.mkdir(parents=True, exist_ok=True)
            else:
                if log_cb:
                    log_cb(f"GPU inference returned code {ret}. Falling back to CPU Lanczos for this batch.")
                break

    results: List[Tuple[int, np.ndarray]] = []
    blend_alpha = min(1.0, max(0.0, ai_strength / 100.0))

    for idx, orig_rgb in preprocessed:
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Cancelled during frame postprocessing.")

        lanczos_rgb = _resize_rgb(orig_rgb, target_w, target_h)
        out_frame = lanczos_rgb

        if ai_success:
            ai_path = batch_out_dir / f"f_{idx:08d}.png"
            if ai_path.exists():
                ai_bgr = cv2.imread(str(ai_path), cv2.IMREAD_COLOR)
                if ai_bgr is not None:
                    ai_rgb = cv2.cvtColor(ai_bgr, cv2.COLOR_BGR2RGB)
                    ai_rgb = _resize_rgb(ai_rgb, target_w, target_h)
                    if blend_alpha >= 0.999:
                        out_frame = ai_rgb
                    elif blend_alpha <= 0.001:
                        out_frame = lanczos_rgb
                    else:
                        out_frame = cv2.addWeighted(ai_rgb, blend_alpha, lanczos_rgb, 1.0 - blend_alpha, 0)

        out_frame = _apply_post_filters(out_frame, sharpening)
        results.append((idx, out_frame))

    # Clean up batch temp frames immediately to keep disk usage minimal
    shutil.rmtree(batch_in_dir, ignore_errors=True)
    shutil.rmtree(batch_out_dir, ignore_errors=True)

    return results
