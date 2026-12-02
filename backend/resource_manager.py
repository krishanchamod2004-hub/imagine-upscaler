"""
Centralized Hardware-Aware ResourceManager for IMAGINE.
Detects RAM, CPU, GPU/VRAM, Vulkan, disk space, and current process memory.
Selects safe processing profiles (Ultra Low Resource, Low Resource, Balanced, Performance)
to ensure stability on low-end Windows PCs without exhausting system resources.
"""

import os
import shutil
import threading
from pathlib import Path
from typing import Dict, Optional, Tuple
import psutil

from backend.config import OUTPUT_DIR
from backend.hardware import (
    get_cpu_info,
    get_memory_info,
    detect_vulkan_devices,
    calculate_recommended_tile,
)

PROFILE_NAMES = ("ultra_low", "low", "balanced", "performance")


class ResourceManager:
    def __init__(self):
        self._job_lock = threading.Lock()
        self._active_job: Optional[str] = None
        self._proc = psutil.Process(os.getpid())
        # Prime cpu_percent so subsequent non-blocking calls return meaningful deltas
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

    def acquire_heavy_job(self, job_name: str) -> bool:
        """Ensures only one heavy AI processing job runs at a time."""
        acquired = self._job_lock.acquire(blocking=False)
        if acquired:
            self._active_job = job_name
        return acquired

    def release_heavy_job(self) -> None:
        self._active_job = None
        if self._job_lock.locked():
            try:
                self._job_lock.release()
            except RuntimeError:
                pass

    def get_active_job(self) -> Optional[str]:
        return self._active_job

    def select_auto_profile(self, hw_snapshot: Optional[Dict] = None) -> str:
        """
        Automatically chooses a safe processing profile from hardware capabilities.
        Accepts optional hw_snapshot for deterministic testing of low-resource configs.
        """
        if hw_snapshot is None:
            cpu = get_cpu_info()
            mem = get_memory_info()
            devs = detect_vulkan_devices()
            total_gb = float(mem.get("total_gb", 8.0))
            avail_gb = float(mem.get("avail_gb", 4.0))
            cores = int(cpu.get("cores", 4))
            vulkan_ready = len(devs) > 0
            vram_gb = float(devs[0].get("vram_gb", 0.0)) if devs else 0.0
            is_discrete = devs[0].get("type", "") == "Discrete GPU" if devs else False
        else:
            total_gb = float(hw_snapshot.get("total_gb", 8.0))
            avail_gb = float(hw_snapshot.get("avail_gb", 4.0))
            cores = int(hw_snapshot.get("cores", 4))
            vulkan_ready = bool(hw_snapshot.get("vulkan_ready", False))
            vram_gb = float(hw_snapshot.get("vram_gb", 0.0))
            is_discrete = bool(hw_snapshot.get("is_discrete", False))

        if total_gb <= 4.5 or avail_gb < 1.5:
            return "ultra_low"
        if (
            total_gb <= 8.5
            or avail_gb < 3.0
            or not vulkan_ready
            or not is_discrete
            or (0.0 < vram_gb <= 2.5)
        ):
            return "low"
        if total_gb >= 15.0 and vram_gb >= 6.0 and cores >= 6:
            return "performance"
        return "balanced"

    def build_profile_config(
        self,
        profile_name: str,
        cores: int,
        vram_gb: float = 0.0,
        is_discrete: bool = True,
        cpu_preference: str = "balanced",
    ) -> Dict:
        """Builds concrete tile, batch, thread, and priority limits for a profile."""
        p = profile_name if profile_name in PROFILE_NAMES else "low"
        cores = max(1, int(cores))

        if p == "ultra_low":
            cfg = {
                "profile": "ultra_low",
                "label": "Ultra Low Resource",
                "max_tile": 64,
                "video_batch_size": 2,
                "cpu_threads": 1,
                "ffmpeg_threads": 1,
                "vulkan_threads": "1:1:1",
                "vram_headroom_pct": 35,
                "low_priority": True,
                "disable_live_preview": True,
                "max_concurrent_jobs": 1,
            }
        elif p == "low":
            cfg = {
                "profile": "low",
                "label": "Low Resource",
                "max_tile": 100,
                "video_batch_size": 4,
                "cpu_threads": max(1, min(2, cores // 2)),
                "ffmpeg_threads": max(1, min(2, cores // 2)),
                "vulkan_threads": "1:1:1",
                "vram_headroom_pct": 25,
                "low_priority": True,
                "disable_live_preview": True,
                "max_concurrent_jobs": 1,
            }
        elif p == "performance":
            cfg = {
                "profile": "performance",
                "label": "Performance",
                "max_tile": 400,
                "video_batch_size": 16,
                "cpu_threads": cores,
                "ffmpeg_threads": 0,  # FFmpeg auto
                "vulkan_threads": "2:2:2",
                "vram_headroom_pct": 10,
                "low_priority": False,
                "disable_live_preview": False,
                "max_concurrent_jobs": 1,
            }
        else:  # balanced
            cfg = {
                "profile": "balanced",
                "label": "Balanced",
                "max_tile": 200,
                "video_batch_size": 8,
                "cpu_threads": max(1, min(cores - 1, int(cores * 0.75)) if cores > 1 else 1),
                "ffmpeg_threads": max(1, cores - 1) if cores > 1 else 1,
                "vulkan_threads": "1:2:2",
                "vram_headroom_pct": 15,
                "low_priority": False,
                "disable_live_preview": False,
                "max_concurrent_jobs": 1,
            }

        # Apply user CPU preference override
        cp = (cpu_preference or "balanced").lower()
        if cp == "low":
            cfg["cpu_threads"] = 1
            cfg["ffmpeg_threads"] = 1
            cfg["low_priority"] = True
        elif cp == "high" and p not in ("ultra_low",):
            cfg["cpu_threads"] = cores
            cfg["ffmpeg_threads"] = max(2, cores)

        # Cap tile safely against detected GPU VRAM
        if vram_gb > 0:
            vram_cap = calculate_recommended_tile(vram_gb, is_discrete)
            cfg["effective_tile"] = min(cfg["max_tile"], vram_cap)
        elif not is_discrete:
            cfg["effective_tile"] = min(cfg["max_tile"], 64)
        else:
            cfg["effective_tile"] = cfg["max_tile"]

        return cfg

    def get_effective_config(self, settings: Optional[Dict] = None, hw_snapshot: Optional[Dict] = None) -> Dict:
        settings = settings or {}
        requested_profile = (settings.get("resource_profile") or "auto").lower()
        low_res_mode = bool(settings.get("low_resource_mode", False))
        cpu_pref = (settings.get("cpu_preference") or "balanced").lower()

        if hw_snapshot is None:
            cpu = get_cpu_info()
            devs = detect_vulkan_devices()
            cores = int(cpu.get("cores", 4))
            vram_gb = float(devs[0].get("vram_gb", 0.0)) if devs else 0.0
            is_discrete = devs[0].get("type", "") == "Discrete GPU" if devs else False
        else:
            cores = int(hw_snapshot.get("cores", 4))
            vram_gb = float(hw_snapshot.get("vram_gb", 0.0))
            is_discrete = bool(hw_snapshot.get("is_discrete", False))

        if low_res_mode and requested_profile in ("auto", "balanced", "performance"):
            resolved = "low"
        elif requested_profile in PROFILE_NAMES:
            resolved = requested_profile
        else:
            resolved = self.select_auto_profile(hw_snapshot)

        cfg = self.build_profile_config(
            resolved, cores=cores, vram_gb=vram_gb, is_discrete=is_discrete, cpu_preference=cpu_pref
        )
        cfg["requested_profile"] = requested_profile
        cfg["low_resource_mode"] = low_res_mode or resolved in ("ultra_low", "low")
        return cfg

    def check_memory_pressure(self, min_avail_mb: float = 350.0) -> Tuple[bool, float, float]:
        """
        Checks system available RAM and IMAGINE process RSS.
        Returns (is_ok, system_avail_mb, app_rss_mb).
        """
        try:
            vm = psutil.virtual_memory()
            avail_mb = vm.available / (1024 * 1024)
            rss_mb = self._proc.memory_info().rss / (1024 * 1024)
            return (avail_mb >= min_avail_mb), round(avail_mb, 1), round(rss_mb, 1)
        except Exception:
            return True, 2048.0, 64.0

    def get_disk_free_gb(self, target_dir: Optional[Path] = None) -> float:
        try:
            p = Path(target_dir or OUTPUT_DIR)
            while not p.exists() and p.parent != p:
                p = p.parent
            usage = shutil.disk_usage(str(p))
            return round(usage.free / (1024 ** 3), 2)
        except Exception:
            return 0.0

    def get_live_telemetry(self, settings: Optional[Dict] = None) -> Dict:
        """Lightweight snapshot for the UI Resource Monitor."""
        cfg = self.get_effective_config(settings)
        vm = psutil.virtual_memory()
        try:
            rss_mb = round(self._proc.memory_info().rss / (1024 * 1024), 1)
        except Exception:
            rss_mb = 0.0
        try:
            cpu_pct = round(psutil.cpu_percent(interval=None), 1)
        except Exception:
            cpu_pct = 0.0

        devs = detect_vulkan_devices()
        primary_gpu = devs[0] if devs else {}

        return {
            "app_ram_mb": rss_mb,
            "system_ram_used_pct": round(vm.percent, 1),
            "system_ram_avail_gb": round(vm.available / (1024 ** 3), 2),
            "system_ram_total_gb": round(vm.total / (1024 ** 3), 2),
            "cpu_percent": cpu_pct,
            "gpu_name": primary_gpu.get("name", "CPU Fallback"),
            "vram_formatted": primary_gpu.get("vram_formatted", "N/A"),
            "vulkan_ready": len(devs) > 0,
            "disk_free_gb": self.get_disk_free_gb(),
            "active_profile": cfg["profile"],
            "active_profile_label": cfg["label"],
            "low_resource_mode": cfg["low_resource_mode"],
            "effective_tile": cfg["effective_tile"],
            "effective_batch_size": cfg["video_batch_size"],
            "cpu_threads": cfg["cpu_threads"],
            "active_job": self._active_job,
        }


resource_manager = ResourceManager()
