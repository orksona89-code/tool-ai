@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg is not available in PATH. Reinstall or add FFmpeg to PATH.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
set CORS_ORIGINS=https://ai-subtitle-studio-dxx.pages.dev,http://localhost:5500,http://127.0.0.1:5500
set MAX_UPLOAD_BYTES=524288000
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
