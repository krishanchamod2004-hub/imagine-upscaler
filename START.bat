@echo off
cd /d "%~dp0"
py upscaler.py
if errorlevel 1 pause
