import os
import sys
import time
import uuid
import shutil
import tempfile
import threading
import subprocess
from pathlib import Path
from PIL import Image

from backend.config import (
    APP_DIR, ENGINE_PATH, MODELS_DIR, OUTPUT_DIR,
    SUPPORTED_EXTENSIONS, SUPPORTED_MODELS, MIN_MEGAPIXELS, MAX_MEGAPIXELS
)
from backend.image_utils import (
    safe_source, safe_stock_exif, srgb_image, srgb_profile_bytes, validate_jpg, format_file_size
)
from backend.storage import add_history_record, load_settings
from backend.resource_manager import resource_manager

class UpscalerEngine:
    def __init__(self):
        self.is_processing = False
        self.cancel_event = threading.Event()
        self.active_process = None
        self._lock = threading.Lock()
        
    def cancel(self):
        """Signals active job to cancel and terminates active subprocess immediately."""
        self.cancel_event.set()
        with self._lock:
            if self.active_process:
                try:
                    self.active_process.terminate()
                    self.active_process.kill()
                except Exception:
                    pass

    def process_single_image(self, input_path, options, progress_callback=None, log_callback=None):
        """
        Processes a single image file.
        options dict:
            - output_folder: Path or str
            - mode: 'hybrid' or 'cpu_only'
            - model: 'realesrgan-x4plus', etc.
            - scale: 2 or 4
            - tile: 64, 128, 256
            - gpu_id: 0
            - quality: 70 - 100
            - safe_metadata: True / False
        """
        input_path = Path(input_path).resolve()
        if not input_path.exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")
            
        out_dir = Path(options.get('output_folder') or OUTPUT_DIR).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        
        mode = options.get('mode', 'hybrid')
        model = options.get('model', 'realesrgan-x4plus')
        scale = int(options.get('scale', 2))
        requested_tile = int(options.get('tile', 0))
        gpu_id = int(options.get('gpu_id', 0))
        quality = int(options.get('quality', 95))
        safe_meta = bool(options.get('safe_metadata', True))

        merged_settings = load_settings()
        for k in ('resource_profile', 'low_resource_mode', 'cpu_preference'):
            if k in options:
                merged_settings[k] = options[k]
        res_cfg = resource_manager.get_effective_config(merged_settings)
        if requested_tile <= 0 or res_cfg['low_resource_mode']:
            tile = min(requested_tile, res_cfg['effective_tile']) if requested_tile > 0 else res_cfg['effective_tile']
        else:
            tile = requested_tile
        vulkan_threads = res_cfg['vulkan_threads']
        low_priority = res_cfg['low_priority']

        if not resource_manager.acquire_heavy_job("image"):
            raise RuntimeError("Another heavy AI processing job is currently active. Please wait or cancel it first.")

        try:
            return self._process_single_image_impl(
                input_path, out_dir, mode, model, scale, tile, gpu_id, quality, safe_meta,
                vulkan_threads, low_priority, res_cfg['label'], progress_callback, log_callback
            )
        finally:
            resource_manager.release_heavy_job()

    def _process_single_image_impl(
        self, input_path, out_dir, mode, model, scale, tile, gpu_id, quality, safe_meta,
        vulkan_threads, low_priority, profile_label, progress_callback=None, log_callback=None
    ):
        
        start_time = time.time()
        record_id = str(uuid.uuid4())
        
        def log(msg):
            if log_callback:
                log_callback(msg)
                
        def set_progress(pct, status_text=""):
            if progress_callback:
                progress_callback(pct, status_text)

        log(f"Starting processing for: {input_path.name} (Profile: {profile_label}, Tile: {tile})")
        set_progress(5, "Checking resources and loading metadata...")
        mem_ok, avail_mb, rss_mb = resource_manager.check_memory_pressure(min_avail_mb=250.0)
        if not mem_ok:
            raise RuntimeError(f"System memory critically low ({avail_mb:.0f} MB free). Close background apps and retry.")
        
        # 1. Load source safely and extract metadata
        source_img, original_exif, icc_data = safe_source(input_path)
        safe_exif_bytes = safe_stock_exif(input_path) if safe_meta else None
        orig_w, orig_h = source_img.size
        orig_dims = f"{orig_w}x{orig_h}"
        
        expected_size = (orig_w * scale, orig_h * scale)
        expected_mp = (expected_size[0] * expected_size[1])
        output_dims = f"{expected_size[0]}x{expected_size[1]}"
        
        # Validate MP bounds before running heavy GPU inference
        if expected_mp < MIN_MEGAPIXELS:
            raise ValueError(
                f"Resulting image resolution ({expected_mp/1_000_000:.2f} MP) is below Adobe Stock minimum of 4 Megapixels. "
                f"Choose 4x scaling or a higher resolution input."
            )
        if expected_mp > MAX_MEGAPIXELS:
            raise ValueError(
                f"Resulting image resolution ({expected_mp/1_000_000:.2f} MP) exceeds maximum limit of 100 Megapixels. "
                f"Choose a smaller scale."
            )
            
        with tempfile.TemporaryDirectory(prefix='adobestock_upscale_') as temp_dir_str:
            temp_dir = Path(temp_dir_str)
            temp_input_png = temp_dir / 'input.png'
            source_img.save(temp_input_png, 'PNG')
            
            if mode == 'hybrid':
                if not ENGINE_PATH.exists():
                    log("Real-ESRGAN engine executable not found. Engaging CPU Lanczos fallback...")
                    mode = 'cpu_only'
                else:
                    model_param = MODELS_DIR / f"{model}.param"
                    model_bin = MODELS_DIR / f"{model}.bin"
                    if not (model_param.exists() and model_bin.exists()):
                        log(f"AI model '{model}' missing from {MODELS_DIR}. Engaging CPU Lanczos fallback...")
                        mode = 'cpu_only'

            if mode == 'hybrid':
                try:
                    source_img.close()
                except Exception:
                    pass
                temp_ai_out = temp_dir / 'ai_4x.png'
                active_tile = tile
                success_gpu = False

                creation_flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                if os.name == 'nt' and low_priority:
                    creation_flags |= subprocess.BELOW_NORMAL_PRIORITY_CLASS

                for attempt in range(3):
                    cmd = [
                        str(ENGINE_PATH),
                        '-i', str(temp_input_png),
                        '-o', str(temp_ai_out),
                        '-m', str(MODELS_DIR),
                        '-n', model,
                        '-s', '4',
                        '-t', str(active_tile),
                        '-g', str(gpu_id),
                        '-j', str(vulkan_threads),
                        '-f', 'png',
                        '-v'
                    ]
                    log(f"Running Real-ESRGAN NCNN Vulkan GPU (Tile: {active_tile}, Threads: {vulkan_threads}, Device: {gpu_id})...")
                    set_progress(15, f"AI GPU inference (Tile: {active_tile})...")
                    
                    # Run subprocess with real-time progress parsing
                    with self._lock:
                        self.active_process = subprocess.Popen(
                            cmd,
                            cwd=str(APP_DIR),
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                            creationflags=creation_flags
                        )
                    
                    output_lines = []
                    while True:
                        if self.cancel_event.is_set():
                            with self._lock:
                                if self.active_process:
                                    self.active_process.kill()
                            raise RuntimeError("Processing was cancelled by user.")
                            
                        line = self.active_process.stdout.readline()
                        if not line and self.active_process.poll() is not None:
                            break
                        if line:
                            line_str = line.strip()
                            output_lines.append(line_str)
                            if '%' in line_str:
                                try:
                                    pct_val = float(line_str.replace('%', '').strip())
                                    # Map 0..100% of GPU pass to 15..80% overall
                                    scaled_pct = 15 + int(pct_val * 0.65)
                                    set_progress(scaled_pct, f"AI Upscaling: {pct_val:.0f}%")
                                except Exception:
                                    pass
                                    
                    ret_code = self.active_process.poll()
                    with self._lock:
                        self.active_process = None
                        
                    if self.cancel_event.is_set():
                        raise RuntimeError("Processing was cancelled by user.")
                        
                    if ret_code == 0 and temp_ai_out.exists():
                        success_gpu = True
                        break
                    else:
                        err_snippet = "\n".join(output_lines[-6:])
                        if active_tile > 32 and attempt < 2:
                            active_tile = max(32, active_tile // 2)
                            log(f"GPU memory allocation error detected: {err_snippet}")
                            log(f"Automatically retrying with reduced safe tile size: {active_tile}...")
                            time.sleep(0.5)
                            continue
                        else:
                            log(f"GPU execution failed or memory exhausted: {err_snippet}")
                            log("Automatically engaging CPU Lanczos fallback for guaranteed output...")
                            mode = 'cpu_only'
                            source_img, _, _ = safe_source(input_path)
                            break

                if success_gpu and temp_ai_out.exists():
                    set_progress(82, "Loading AI output for finishing...")
                    ai_img = Image.open(temp_ai_out)
                    ai_img.load()
                    if ai_img.size != (orig_w * 4, orig_h * 4):
                        ai_img.close()
                        raise RuntimeError(f"AI output dimensions {ai_img.size} mismatch expected 4x {(orig_w*4, orig_h*4)}")
                    if scale == 2:
                        log(f"Resampling 4x AI result to target 2x resolution ({expected_size[0]}x{expected_size[1]}) using Lanczos...")
                        set_progress(88, "Resampling to 2x (Lanczos)...")
                        processed_img = ai_img.resize(expected_size, Image.Resampling.LANCZOS)
                        ai_img.close()
                    else:
                        processed_img = ai_img

            if mode == 'cpu_only':
                # CPU-only fallback: Lanczos resampling
                log("CPU-only mode: applying high-precision Lanczos resampling...")
                set_progress(50, "Resampling via CPU Lanczos...")
                if self.cancel_event.is_set():
                    raise RuntimeError("Processing was cancelled by user.")
                processed_img = source_img.resize(expected_size, Image.Resampling.LANCZOS)
                try:
                    source_img.close()
                except Exception:
                    pass
                
            # 2. sRGB color space conversion
            log("Applying sRGB color conversion and flattening transparent channels...")
            set_progress(90, "Applying sRGB color space conversion...")
            processed_img = srgb_image(processed_img, icc_data)
            
            # 3. Unique output filename generation
            stem = f"{input_path.stem}_stock_{mode}_{scale}x"
            target_path = out_dir / f"{stem}.jpg"
            collision_num = 2
            while target_path.exists():
                target_path = out_dir / f"{stem}_{collision_num}.jpg"
                collision_num += 1
                
            # 4. Save options: Subsampling=0 (4:4:4 high quality), Optimize=True, Quality, Embedded sRGB ICC
            save_opts = {
                'format': 'JPEG',
                'quality': quality,
                'subsampling': 0,
                'optimize': True
            }
            srgb_bytes = srgb_profile_bytes()
            if srgb_bytes:
                save_opts['icc_profile'] = srgb_bytes
                
            # Apply chosen EXIF: safe whitelist or cleaned original
            chosen_exif = safe_exif_bytes if safe_meta else original_exif
            if chosen_exif:
                save_opts['exif'] = chosen_exif
                
            # 5. Staging and validation
            staging_file = temp_dir / 'staging_export.jpg'
            set_progress(95, "Validating output against Adobe Stock requirements...")
            processed_img.save(staging_file, **save_opts)
            validate_jpg(staging_file, expected_size)
            
            # 6. Atomic export to final destination
            shutil.move(str(staging_file), str(target_path))
            duration = round(time.time() - start_time, 2)
            final_bytes = target_path.stat().st_size
            
            log(f"SUCCESS: Exported {target_path.name} ({output_dims}, {format_file_size(final_bytes)}, {duration}s)")
            set_progress(100, "Done")
            
            # Add successful record to history
            add_history_record({
                'id': record_id,
                'original_name': input_path.name,
                'output_name': target_path.name,
                'original_path': str(input_path),
                'output_path': str(target_path),
                'original_dims': orig_dims,
                'output_dims': output_dims,
                'model': model if mode == 'hybrid' else 'Lanczos (CPU)',
                'scale': f"{scale}x",
                'mode': mode,
                'status': 'success',
                'error_message': '',
                'duration_seconds': duration,
                'output_size_bytes': final_bytes,
                'output_size_formatted': format_file_size(final_bytes),
                'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
            })
            
            return {
                'id': record_id,
                'success': True,
                'target_path': str(target_path),
                'output_filename': target_path.name,
                'output_dims': output_dims,
                'file_size_bytes': final_bytes,
                'file_size_formatted': format_file_size(final_bytes),
                'duration_seconds': duration
            }

    def process_batch(self, file_paths, options, item_callback=None, overall_callback=None, log_callback=None):
        """
        Processes a list of files sequentially.
        """
        self.is_processing = True
        self.cancel_event.clear()
        
        total = len(file_paths)
        success_count = 0
        failed_count = 0
        results = []
        
        if log_callback:
            log_callback(f"Starting batch processing of {total} images...")
            
        for idx, file_path in enumerate(file_paths, 1):
            if self.cancel_event.is_set():
                if log_callback:
                    log_callback("Batch processing was cancelled by user.")
                break
                
            path = Path(file_path)
            if log_callback:
                log_callback(f"[{idx}/{total}] Processing {path.name}...")
                
            if overall_callback:
                overall_pct = int(((idx - 1) / total) * 100)
                overall_callback(overall_pct, idx, total, success_count, failed_count, path.name)
                
            def single_progress(pct, text):
                if item_callback:
                    item_callback(path.name, pct, text)
                    
            try:
                res = self.process_single_image(path, options, progress_callback=single_progress, log_callback=log_callback)
                success_count += 1
                results.append(res)
            except Exception as e:
                failed_count += 1
                err_msg = str(e)
                if log_callback:
                    log_callback(f"  FAILED: {path.name} - {err_msg}")
                    
                # Add failure record to history
                add_history_record({
                    'id': str(uuid.uuid4()),
                    'original_name': path.name,
                    'output_name': '',
                    'original_path': str(path),
                    'output_path': '',
                    'original_dims': '',
                    'output_dims': '',
                    'model': options.get('model', 'realesrgan-x4plus'),
                    'scale': f"{options.get('scale', 2)}x",
                    'mode': options.get('mode', 'hybrid'),
                    'status': 'cancelled' if self.cancel_event.is_set() else 'failed',
                    'error_message': err_msg,
                    'duration_seconds': 0,
                    'output_size_bytes': 0,
                    'output_size_formatted': '0 B',
                    'timestamp': time.strftime('%Y-%m-%d %H:%M:%S')
                })
                results.append({
                    'success': False,
                    'filename': path.name,
                    'error': err_msg
                })
                
        self.is_processing = False
        if overall_callback:
            overall_callback(100, total, total, success_count, failed_count, "Batch Finished")
            
        return {
            'total': total,
            'success_count': success_count,
            'failed_count': failed_count,
            'results': results
        }
