@echo off
title Launching Adobe Stock AI Upscaler Pro...
cd /d "%~dp0"
if exist "dist\AdobeStockAIUpscalerPro\AdobeStockAIUpscalerPro.exe" (
    start "" "dist\AdobeStockAIUpscalerPro\AdobeStockAIUpscalerPro.exe"
) else (
    echo [ERROR] Could not find dist\AdobeStockAIUpscalerPro\AdobeStockAIUpscalerPro.exe
    pause
)
