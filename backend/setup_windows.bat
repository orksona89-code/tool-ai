@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo AI Subtitle Studio - Windows Setup
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found. Install Python 3.11 x64 from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
py -3.11 --version
if errorlevel 1 (
  echo Python 3.11 was not found. Install Python 3.11 x64 and enable the Python Launcher.
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg is missing. Trying to install it with winget...
  where winget >nul 2>nul
  if errorlevel 1 (
    echo Install FFmpeg manually and add ffmpeg.exe to PATH: https://ffmpeg.org/download.html
    pause
    exit /b 1
  )
  winget install --id Gyan.FFmpeg.Shared -e --accept-package-agreements --accept-source-agreements
  echo.
  echo If FFmpeg was installed, close this window and run setup_windows.bat again.
  pause
  exit /b 0
)
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed. Review the error above.
  pause
  exit /b 1
)
echo.
echo Setup complete. Run start_windows.bat to start the API.
pause
