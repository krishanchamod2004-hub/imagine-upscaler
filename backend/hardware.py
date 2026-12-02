"""
Universal Windows Hardware Detection and Intelligent GPU Configuration.
Supports:
- NVIDIA GPUs (GeForce, RTX, GTX, Quadro)
- AMD GPUs (Radeon, RX, Vega)
- Intel GPUs (Arc, Iris Xe, HD/UHD Graphics)
- CPU-only systems and fallback mode
Detects CPU model, logical cores, system RAM, VRAM, and Vulkan acceleration capability.
Calculates safe, adaptive tile sizes based on detected VRAM to prevent GPU Out-Of-Memory (OOM) crashes.
"""

import os
import sys
import ctypes
import winreg
import platform
import subprocess
import re
from pathlib import Path
from backend.config import ENGINE_PATH, MODELS_DIR


def get_cpu_info():
    """Detects CPU model name, logical cores, and architecture."""
    name = platform.processor() or "Universal x86_64 Processor"
    try:
        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        )
        reg_name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        if reg_name and reg_name.strip():
            name = reg_name.strip()
    except Exception:
        pass

    cores = os.cpu_count() or 4
    return {
        'name': name,
        'cores': cores,
        'arch': platform.machine() or "x64"
    }


def get_memory_info():
    """Detects total physical RAM and currently available RAM via Win32 API."""
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ('dwLength', ctypes.c_ulong),
            ('dwMemoryLoad', ctypes.c_ulong),
            ('ullTotalPhys', ctypes.c_ulonglong),
            ('ullAvailPhys', ctypes.c_ulonglong),
            ('ullTotalPageFile', ctypes.c_ulonglong),
            ('ullAvailPageFile', ctypes.c_ulonglong),
            ('ullTotalVirtual', ctypes.c_ulonglong),
            ('ullAvailVirtual', ctypes.c_ulonglong),
            ('sullAvailExtendedVirtual', ctypes.c_ulonglong),
        ]

    try:
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        total_gb = round(stat.ullTotalPhys / (1024 ** 3), 2)
        avail_gb = round(stat.ullAvailPhys / (1024 ** 3), 2)
        return {
            'total_bytes': stat.ullTotalPhys,
            'avail_bytes': stat.ullAvailPhys,
            'total_gb': total_gb,
            'avail_gb': avail_gb,
            'total_formatted': f"{total_gb:.1f} GB",
            'avail_formatted': f"{avail_gb:.1f} GB"
        }
    except Exception:
        return {
            'total_bytes': 8 * (1024 ** 3),
            'avail_bytes': 4 * (1024 ** 3),
            'total_gb': 8.0,
            'avail_gb': 4.0,
            'total_formatted': "8.0 GB",
            'avail_formatted': "4.0 GB"
        }


def get_system_gpus():
    """Enumerates all video controllers from the Windows Registry."""
    gpus = []
    try:
        key_video = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        )
        num_subkeys, _, _ = winreg.QueryInfoKey(key_video)
        for i in range(num_subkeys):
            try:
                sub = winreg.EnumKey(key_video, i)
                if sub.isdigit():
                    sub_key = winreg.OpenKey(key_video, sub)
                    drv_desc, _ = winreg.QueryValueEx(sub_key, "DriverDesc")
                    
                    vram_bytes = 0
                    for vname in ["HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"]:
                        try:
                            v, _ = winreg.QueryValueEx(sub_key, vname)
                            if v > vram_bytes:
                                vram_bytes = v
                        except Exception:
                            pass

                    drv_ver = ""
                    try:
                        drv_ver, _ = winreg.QueryValueEx(sub_key, "DriverVersion")
                    except Exception:
                        pass

                    name_upper = drv_desc.upper()
                    if any(k in name_upper for k in ["NVIDIA", "GEFORCE", "QUADRO", "RTX", "GTX", "TESLA"]):
                        mfr = "NVIDIA"
                        gpu_type = "Discrete GPU"
                        is_discrete = True
                    elif any(k in name_upper for k in ["AMD", "RADEON", "FIREPRO"]):
                        mfr = "AMD"
                        is_discrete = "RX" in name_upper or "PRO" in name_upper or "XT" in name_upper
                        gpu_type = "Discrete GPU" if is_discrete else "Integrated GPU"
                    elif "INTEL" in name_upper:
                        mfr = "Intel"
                        is_discrete = "ARC" in name_upper
                        gpu_type = "Discrete GPU" if is_discrete else "Integrated GPU"
                    else:
                        mfr = "Standard"
                        gpu_type = "GPU"
                        is_discrete = False

                    vram_gb = round(vram_bytes / (1024 ** 3), 2) if vram_bytes > 0 else 0.0

                    gpus.append({
                        'name': drv_desc,
                        'manufacturer': mfr,
                        'type': gpu_type,
                        'is_discrete': is_discrete,
                        'vram_bytes': vram_bytes,
                        'vram_gb': vram_gb,
                        'vram_formatted': f"{vram_gb:.1f} GB" if vram_gb > 0 else "Shared / Dynamic",
                        'driver_version': drv_ver
                    })
            except Exception:
                pass
    except Exception:
        pass
    return gpus


def calculate_recommended_tile(vram_gb, is_discrete=True):
    """
    Intelligent adaptive GPU tile size estimation.
    Prevents Out-Of-Memory (OOM) failures while maximizing processing speed on powerful cards.
    """
    if not is_discrete:
        return 64  # Conservative tile for integrated GPUs

    if vram_gb >= 12.0:
        return 400  # High-end GPU (RTX 3080/4080/4090, RX 6800+)
    elif vram_gb >= 8.0:
        return 320  # Performance GPU (RTX 3060/3070/4060, RX 6700)
    elif vram_gb >= 6.0:
        return 256  # Mid-range GPU (GTX 1060 6GB, RTX 2060)
    elif vram_gb >= 4.0:
        return 200  # Balanced safe tile for 4GB GPUs (GTX 970, 1050Ti, 1650)
    elif vram_gb >= 2.0:
        return 100  # Entry GPU (2GB-3GB)
    else:
        return 64   # Ultra-safe budget


def detect_vulkan_devices():
    """
    Detect available Vulkan devices using realesrgan-ncnn-vulkan.exe in verbose mode.
    Correlates detected Vulkan device names with Windows Registry hardware data.
    """
    devices = []
    if not ENGINE_PATH.exists():
        return devices

    system_gpus = get_system_gpus()

    try:
        # Probe Vulkan device 0 in verbose mode
        cmd = [str(ENGINE_PATH), '-g', '0', '-v']
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        output = (p.stdout or '') + '\n' + (p.stderr or '')

        # Matches format: [0 NVIDIA GeForce GTX 970] or [0 AMD Radeon RX 6700 XT]
        matches = re.findall(r'\[(\d+)\s+([^\]]+)\]', output)
        seen = set()
        for dev_id_str, dev_name in matches:
            dev_id = int(dev_id_str)
            if dev_id not in seen:
                seen.add(dev_id)
                
                # Find matching GPU in system registry
                matched_sys = None
                for sg in system_gpus:
                    if sg['name'].lower() in dev_name.lower() or dev_name.lower() in sg['name'].lower():
                        matched_sys = sg
                        break

                vram_gb = matched_sys['vram_gb'] if matched_sys else 0.0
                vram_fmt = matched_sys['vram_formatted'] if matched_sys else "Dynamic"
                mfr = matched_sys['manufacturer'] if matched_sys else ("NVIDIA" if "NVIDIA" in dev_name.upper() else "AMD" if "AMD" in dev_name.upper() else "Intel" if "INTEL" in dev_name.upper() else "Vulkan Device")
                is_disc = matched_sys['is_discrete'] if matched_sys else ("GeForce" in dev_name or "Radeon" in dev_name or "RTX" in dev_name or "GTX" in dev_name)
                drv_ver = matched_sys['driver_version'] if matched_sys else "Vulkan Ready"

                rec_tile = calculate_recommended_tile(vram_gb, is_disc)

                devices.append({
                    'id': dev_id,
                    'name': dev_name.strip(),
                    'manufacturer': mfr,
                    'type': 'Discrete GPU' if is_disc else 'Integrated GPU',
                    'vram_gb': vram_gb,
                    'vram_formatted': vram_fmt,
                    'driver_version': drv_ver,
                    'recommended_tile': rec_tile,
                    'vulkan': True
                })
    except Exception as e:
        pass

    # If subprocess didn't list by bracket, verify Vulkan runtime DLL exists before claiming Vulkan support
    if not devices and system_gpus:
        vulkan_dll_ok = False
        try:
            ctypes.WinDLL('vulkan-1.dll')
            vulkan_dll_ok = True
        except Exception:
            vulkan_dll_ok = False

        if vulkan_dll_ok:
            discrete = [g for g in system_gpus if g['is_discrete']]
            target_gpu = discrete[0] if discrete else system_gpus[0]
            rec_tile = calculate_recommended_tile(target_gpu['vram_gb'], target_gpu['is_discrete'])

            devices.append({
                'id': 0,
                'name': target_gpu['name'],
                'manufacturer': target_gpu['manufacturer'],
                'type': target_gpu['type'],
                'vram_gb': target_gpu['vram_gb'],
                'vram_formatted': target_gpu['vram_formatted'],
                'driver_version': target_gpu['driver_version'],
                'recommended_tile': rec_tile,
                'vulkan': True
            })

    return devices


def get_engine_status():
    """
    Comprehensive hardware and engine diagnostic information.
    Provides complete hardware specs and processing capabilities.
    """
    engine_exists = ENGINE_PATH.exists()
    models_exist = MODELS_DIR.exists()

    available_models = []
    if models_exist:
        for p in MODELS_DIR.glob('*.param'):
            bin_file = p.with_suffix('.bin')
            if bin_file.exists():
                stem = p.stem
                available_models.append(stem)
                if stem.startswith('realesr-animevideov3') and 'realesr-animevideov3' not in available_models:
                    available_models.append('realesr-animevideov3')

    cpu = get_cpu_info()
    memory = get_memory_info()
    devices = detect_vulkan_devices()
    vulkan_ready = len(devices) > 0 and engine_exists

    if vulkan_ready:
        primary = devices[0]
        primary_gpu_str = f"{primary['name']} ({primary['vram_formatted']})"
        accel_status = "Vulkan GPU Acceleration Active"
        recommended_tile = primary['recommended_tile']
    else:
        primary_gpu_str = "No Compatible Vulkan GPU (CPU Fallback)"
        accel_status = "CPU Lanczos Fallback Active"
        recommended_tile = 0

    ffmpeg_caps = {'ffmpeg_available': False, 'version': '', 'encoders': {}, 'supported_formats': []}
    try:
        from video_engine.ffmpeg_manager import get_ffmpeg_capabilities
        ffmpeg_caps = get_ffmpeg_capabilities()
    except Exception:
        pass

    avail_gb = float(memory.get('avail_gb', 4.0))
    vram_gb = max((float(d.get('vram_gb', 0.0)) for d in devices), default=0.0)
    if avail_gb >= 12.0 and vram_gb >= 6.0:
        rec_batch = 24
    elif avail_gb >= 6.0 and vram_gb >= 3.0:
        rec_batch = 16
    else:
        rec_batch = 8

    return {
        'engine_installed': engine_exists,
        'engine_path': str(ENGINE_PATH),
        'models_dir': str(MODELS_DIR),
        'available_models': available_models,
        'vulkan_devices': devices,
        'vulkan_ready': vulkan_ready,
        'primary_gpu': primary_gpu_str,
        'cpu_info': cpu,
        'memory_info': memory,
        'recommended_tile': recommended_tile,
        'recommended_video_batch_size': rec_batch,
        'acceleration_status': accel_status,
        'supported_modes': ['vulkan_gpu', 'cpu_only'] if vulkan_ready else ['cpu_only'],
        'ffmpeg_available': ffmpeg_caps.get('ffmpeg_available', False),
        'ffmpeg_version': ffmpeg_caps.get('version', ''),
        'video_encoders': ffmpeg_caps.get('encoders', {}),
        'supported_video_formats': ffmpeg_caps.get('supported_formats', []),
    }
