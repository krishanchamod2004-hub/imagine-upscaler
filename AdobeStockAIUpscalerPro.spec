# -*- mode: python ; coding: utf-8 -*-

import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

BASE_DIR = Path(os.path.abspath('.'))

added_files = [
    (str(BASE_DIR / 'models'), 'models'),
    (str(BASE_DIR / 'flutter_build'), 'flutter_build'),
    (str(BASE_DIR / 'desktop_host' / 'icon.ico'), 'desktop_host'),
    (str(BASE_DIR / 'realesrgan-ncnn-vulkan.exe'), '.'),
    (str(BASE_DIR / 'ffmpeg.exe'), '.'),
    (str(BASE_DIR / 'vcomp140.dll'), '.'),
    (str(BASE_DIR / 'vcomp140d.dll'), '.'),
    (str(BASE_DIR / 'desktop_host' / 'qt.conf'), '.'),
    (str(BASE_DIR / 'desktop_host' / 'qt.conf'), '_internal'),
]

hidden_imports = [
    'PySide6.QtWebEngineWidgets',
    'PySide6.QtWebEngineCore',
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtNetwork',
    'backend',
    'backend.config',
    'backend.hardware',
    'backend.image_utils',
    'backend.storage',
    'backend.engine',
    'backend.server',
    'backend.dialog_bridge',
    'backend.resource_manager',
    'video_engine',
    'video_engine.ffmpeg_manager',
    'video_engine.video_inspector',
    'video_engine.frame_extractor',
    'video_engine.ai_frame_processor',
    'video_engine.audio_handler',
    'video_engine.video_encoder',
    'video_engine.video_validator',
    'video_engine.video_job_manager',
    'cv2',
    'numpy',
    'PIL',
    'PIL.Image',
    'PIL.ImageCms',
    'PIL.JpegImagePlugin',
    'PIL.PngImagePlugin',
]

a = Analysis(
    ['desktop_host/app.py'],
    pathex=[str(BASE_DIR)],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'scipy'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='IMAGINE',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(BASE_DIR / 'desktop_host' / 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='IMAGINE',
)
