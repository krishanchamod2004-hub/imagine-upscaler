<p align="center">
  <img src="logo.png" alt="IMAGINE Logo" width="96" />
</p>

<h1 align="center">IMAGINE — AI Image &amp; Video Upscaler</h1>

<p align="center">
  <strong>Transform Every Pixel. Elevate Every Frame.</strong><br/>
  A local, hardware-aware AI Image &amp; Video Upscaling Studio for Windows 10 &amp; Windows 11 (64-bit).
</p>

<p align="center">
  <a href="https://imagine-upscaler.pages.dev">Official Website</a> &bull;
  <a href="https://github.com/krishanchamod2004-hub/imagine-upscaler/releases">Windows Releases</a> &bull;
  <a href="LICENSE">MIT License</a>
</p>

---

## Overview

**IMAGINE** is a desktop creative studio powered by **Real-ESRGAN NCNN Vulkan**, **FFmpeg 7.1**, **PySide6 (Qt WebEngine)**, and **Flutter Web**. It runs 100% locally on Windows desktops—from 4 GB RAM low-end systems with integrated graphics to high-VRAM workstations—with automatic GPU tile tuning and CPU Lanczos fallback.

## Key Features

- **AI Image Upscaler (`backend/engine.py`)**:
  - 2&times; and 4&times; super-resolution using `realesrgan-x4plus`, `realesrgan-x4plus-anime`, and `realesrnet-x4plus`.
  - Supports `JPG`, `JPEG`, `PNG` (including transparent RGBA), `WEBP`, `BMP`, and `TIFF`.
  - EXIF orientation transpose, `sRGB` ICC profile embedding, and **Safe Metadata Mode** (strips sensitive GPS/camera IDs while preserving copyright/artist tags).
  - Zoomable checkerboard preview canvas and pixel-aligned **Before / After** split comparison slider (`flutter_app/lib/widgets/comparison_slider.dart`).
- **AI Video Upscaler (`video_engine/`)**:
  - Frame-by-frame AI enhancement with FFmpeg 7.1 decoding/encoding and Real-ESRGAN NCNN Vulkan batch inference.
  - Target presets: `Original × Scale`, `720p`, `1080p`, `1440p`, and `4K UHD` with aspect-ratio preservation.
  - Audio stream preservation (`copy` or `AAC 192k`) and VFR-to-CFR timestamp synchronization.
  - Export formats: `MP4 (H.264)`, `MP4 (H.265 / HEVC)`, and `MKV`, with CRF quality presets, custom bitrate, noise reduction, sharpening, and deblocking filters.
  - Built-in HTML5 video preview with play/pause, timeline scrubbing, `-1f / +1f` frame stepping, volume control, fullscreen, and before/after frame comparison.
- **Batch Processing & Processing History**:
  - Sequential GPU-safe queues for both Images and Videos with folder import and cancellation.
  - Persistent audit logs (`app_data/history.json` and `app_data/video_history.json`).
- **Hardware-Aware ResourceManager (`backend/resource_manager.py`)**:
  - Automatic or manual profiles: **Ultra Low Resource**, **Low Resource**, **Balanced**, and **Performance**.
  - Adaptive GPU tile sizing (`64`–`400 px`), automatic GPU OOM tile-halving retry down to `32 px`, CPU thread/priority limits, bounded streaming video batches, disk-space checks, and live RAM/CPU/GPU telemetry.
- **Native Windows File Dialog Bridge (`backend/dialog_bridge.py`)**:
  - Thread-safe Qt main-thread `QFileDialog` execution via queued signals for single/multiple images, videos, and folders.

---

## Product Website Preview

![IMAGINE Official Website Preview](docs/website-preview.png)

---

## Windows Installation (Pre-Built Release)

1. Download `IMAGINE-Windows-x64-Setup.zip` from the [GitHub Releases](https://github.com/krishanchamod2004-hub/imagine-upscaler/releases) page.
2. Extract all files from the ZIP archive.
3. Double-click `Setup.bat` to install IMAGINE to `%LOCALAPPDATA%\IMAGINE` and create Desktop and Start Menu shortcuts.
4. Launch **IMAGINE** (no Python, Flutter SDK, or FFmpeg installation required).

---

## System Requirements

| Component | Minimum (Ultra Low / Low Profile) | Recommended (Balanced / Performance) |
| :--- | :--- | :--- |
| **OS** | Windows 10 (64-bit) | Windows 10 / Windows 11 (64-bit) |
| **CPU** | 64-bit x86_64 Dual-Core | 64-bit x86_64 Quad-Core+ |
| **RAM** | 4 GB RAM | 8 GB &ndash; 16 GB+ RAM (for 4K video) |
| **GPU** | Integrated GPU or CPU Fallback | Vulkan-compatible GPU (NVIDIA, AMD, or Intel) |
| **Storage** | 1.5 GB free disk space | 5 GB+ SSD free space |

---

## Project Architecture

```text
├── backend/              # Python HTTP API, Image Engine, Hardware Detection, ResourceManager, DialogBridge
├── video_engine/         # Modular FFmpeg + Real-ESRGAN streaming video pipeline
├── desktop_host/         # PySide6 QtWebEngine desktop shell & Windows icon
├── flutter_app/          # Flutter Web source code (UI, state, theme, widgets)
├── flutter_build/        # Compiled Flutter Web distribution served by the desktop host
├── website/              # Official IMAGINE SaaS UI-inspired product website (Cloudflare Pages)
├── tests/                # Unit & integration test suites (60+ tests)
├── AdobeStockAIUpscalerPro.spec  # PyInstaller release bundle spec
└── create_installer.py   # Windows Setup.bat & release archive builder
```

---

## Developer Setup & Building from Source

### Prerequisites
- Python 3.12 (64-bit)
- Flutter SDK (3.x+) for modifying `flutter_app/`
- `realesrgan-ncnn-vulkan.exe` + model `.param`/`.bin` files in `models/`
- `ffmpeg.exe` (automatically sourced from `imageio-ffmpeg` or placed in project root)

### 1. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### 2. Run Automated Tests
```powershell
python -m unittest discover -s tests
```

### 3. Build Flutter Web UI (Optional if editing `flutter_app/lib/`)
```powershell
cd flutter_app
flutter build web --release
```
Copy `flutter_app/build/web` to `flutter_build/`.

### 4. Run Desktop App in Development
```powershell
python desktop_host/app.py
```

### 5. Build Standalone Windows Executable & Installer
```powershell
python -m PyInstaller --noconfirm --distpath dist_imagine AdobeStockAIUpscalerPro.spec
python create_installer.py
```

---

## License

Licensed under the **MIT License**. See [LICENSE](LICENSE) for full details.
