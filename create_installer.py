"""
Professional Windows Setup Script & Installer Generator
Creates a distributable standalone package with:
- Installation directory setup (%LOCALAPPDATA%\\AdobeStockAIUpscalerPro)
- Desktop shortcut
- Start Menu shortcut
- Clean uninstaller script
"""

import hashlib
import json
import os
import sys
import time
import shutil
import zipfile
from pathlib import Path

INSTALLER_SCRIPT = r"""@echo off
setlocal enabledelayedexpansion
title Adobe Stock AI Upscaler Pro Setup

echo =========================================================
echo    Adobe Stock AI Upscaler Pro - Windows Installer
echo =========================================================
echo.

set "TARGET_DIR=%LOCALAPPDATA%\IMAGINE"
set "SOURCE_DIR=%~dp0IMAGINE"

echo Installing to: %TARGET_DIR%
if not exist "%TARGET_DIR%" mkdir "%TARGET_DIR%"

echo Copying application files...
xcopy "%SOURCE_DIR%\*" "%TARGET_DIR%\" /E /I /Y /Q >nul

if errorlevel 1 (
    echo [ERROR] Failed to copy files.
    pause
    exit /b 1
)

:: Ensure python DLL is accessible if running from TARGET_DIR
if exist "%TARGET_DIR%\_internal\python312.dll" (
    copy /y "%TARGET_DIR%\_internal\python312.dll" "%TARGET_DIR%\" >nul
)

echo.
echo Creating Desktop and Start Menu Shortcuts...

set "DESKTOP_DIR=%USERPROFILE%\Desktop"
set "START_MENU_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Adobe Stock AI Upscaler Pro"
if not exist "%START_MENU_DIR%" mkdir "%START_MENU_DIR%"

set "VBS_SCRIPT=%TEMP%\create_shortcuts.vbs"
echo Set oWS = WScript.CreateObject("WScript.Shell") > "%VBS_SCRIPT%"
echo sLinkFile = "%DESKTOP_DIR%\IMAGINE.lnk" >> "%VBS_SCRIPT%"
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> "%VBS_SCRIPT%"
echo oLink.TargetPath = "%TARGET_DIR%\IMAGINE.exe" >> "%VBS_SCRIPT%"
echo oLink.WorkingDirectory = "%TARGET_DIR%" >> "%VBS_SCRIPT%"
echo oLink.IconLocation = "%TARGET_DIR%\desktop_host\icon.ico" >> "%VBS_SCRIPT%"
echo oLink.Description = "IMAGINE — AI Image & Video Upscaler" >> "%VBS_SCRIPT%"
echo oLink.Save >> "%VBS_SCRIPT%"

echo sLinkFile2 = "%START_MENU_DIR%\IMAGINE.lnk" >> "%VBS_SCRIPT%"
echo Set oLink2 = oWS.CreateShortcut(sLinkFile2) >> "%VBS_SCRIPT%"
echo oLink2.TargetPath = "%TARGET_DIR%\IMAGINE.exe" >> "%VBS_SCRIPT%"
echo oLink2.WorkingDirectory = "%TARGET_DIR%" >> "%VBS_SCRIPT%"
echo oLink2.IconLocation = "%TARGET_DIR%\desktop_host\icon.ico" >> "%VBS_SCRIPT%"
echo oLink2.Description = "Adobe Stock AI Upscaler Pro" >> "%VBS_SCRIPT%"
echo oLink2.Save >> "%VBS_SCRIPT%"

cscript /nologo "%VBS_SCRIPT%"
del "%VBS_SCRIPT%"

echo.
echo Creating Uninstaller...
set "UNINSTALLER_BAT=%TARGET_DIR%\Uninstall.bat"
(
echo @echo off
echo echo Removing Adobe Stock AI Upscaler Pro shortcuts...
echo del "%USERPROFILE%\Desktop\Adobe Stock AI Upscaler Pro.lnk" 2^>nul
echo rmdir /S /Q "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Adobe Stock AI Upscaler Pro" 2^>nul
echo echo Removing application files...
echo rd /s /q "%TARGET_DIR%" 2^>nul
echo echo Uninstallation complete.
echo pause
) > "%UNINSTALLER_BAT%"

echo.
echo =========================================================
echo  Installation completed successfully!
echo  Launch shortcut created on your Desktop and Start Menu.
echo =========================================================
echo.
pause
"""

def generate_installer():
    dist_dir = Path("dist")
    installer_dir = dist_dir / "installer"
    installer_dir.mkdir(parents=True, exist_ok=True)

    installer_bat = installer_dir / "Setup.bat"
    with open(installer_bat, "w", encoding="utf-8") as f:
        f.write(INSTALLER_SCRIPT)

    readme_txt = installer_dir / "README.txt"
    with open(readme_txt, "w", encoding="utf-8") as f:
        f.write(
            "IMAGINE - AI Image & Video Upscaler (Version 2.0.0)\n"
            "====================================================\n\n"
            "Quick Start:\n"
            "1. Extract all files from the archive.\n"
            "2. Double-click Setup.bat to install to your local Windows user directory.\n"
            "3. Launch IMAGINE from your Desktop or Start Menu.\n"
            "4. Runs 100% locally with Vulkan GPU acceleration & CPU fallback.\n\n"
            "Requirements:\n"
            "- Windows 10 or Windows 11 (64-bit)\n"
            "- Vulkan-compatible GPU (NVIDIA / AMD / Intel) or CPU fallback\n"
        )
    print(f"Installer files generated in: {installer_dir.resolve()}")

    # Sync app files into installer directory
    app_source = dist_dir / "IMAGINE"
    if not app_source.exists():
        app_source = dist_dir / "AdobeStockAIUpscalerPro"
    app_target = installer_dir / app_source.name
    if app_source.exists():
        print(f"Syncing {app_source} to {app_target}...")
        if app_target.exists():
            shutil.rmtree(app_target, ignore_errors=True)
        shutil.copytree(app_source, app_target)
        print("Application files successfully synced to installer package.")

        # Build downloadable distributable ZIP archive
        zip_path = installer_dir / "IMAGINE-Windows-x64-Setup.zip"
        print(f"Packaging distributable archive: {zip_path}...")
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            zf.write(installer_bat, arcname="Setup.bat")
            zf.write(readme_txt, arcname="README.txt")
            for file_p in app_target.rglob("*"):
                if file_p.is_file():
                    rel = file_p.relative_to(installer_dir)
                    zf.write(file_p, arcname=str(rel))

        size_bytes = zip_path.stat().st_size
        sha256 = hashlib.sha256()
        with open(zip_path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                sha256.update(chunk)
        checksum = sha256.hexdigest()

        website_dir = Path("website")
        website_dir.mkdir(parents=True, exist_ok=True)
        release_meta = {
            "product": "IMAGINE",
            "version": "2.0.0",
            "release_date": time.strftime("%Y-%m-%d"),
            "platform": "Windows 10 / Windows 11 (64-bit)",
            "architecture": "x64",
            "filename": zip_path.name,
            "file_size_bytes": size_bytes,
            "file_size_formatted": f"{size_bytes / (1024 * 1024):.1f} MB",
            "sha256": checksum,
            "download_url": "/api/website/download",
            "available": True,
            "release_notes": [
                "Added full AI Video Upscaling workspace powered by FFmpeg 7.1 and Real-ESRGAN NCNN Vulkan.",
                "Added 720p, 1080p, 1440p, and 4K video output presets with 2x / 4x AI upscaling.",
                "Added audio stream preservation (copy / AAC) and VFR-to-CFR timestamp synchronization.",
                "Added Batch Video Queue and Video Processing History.",
                "Universal Windows GPU detection (NVIDIA, AMD, Intel Vulkan) with automatic tile sizing and CPU fallback.",
                "Thread-safe native Windows file picker and high-resolution image preview."
            ]
        }
        with open(website_dir / "release.json", "w", encoding="utf-8") as f:
            json.dump(release_meta, f, indent=2)
        print(f"Release archive ready: {zip_path.name} ({release_meta['file_size_formatted']}), SHA-256: {checksum}")

if __name__ == "__main__":
    generate_installer()
