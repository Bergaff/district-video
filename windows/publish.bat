@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "PYTHONUTF8=1"
call "%~dp0_env.bat"
if errorlevel 1 exit /b 1
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo Install FFmpeg with ffprobe and add it to PATH.
  exit /b 1
)
"%PY%" %PYARGS% scripts\publish.py %*
set "RC=%errorlevel%"
if "%~1"=="" pause
exit /b %RC%
