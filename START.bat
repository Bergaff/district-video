@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONNOUSERSITE=1"
set "PATH=%CD%\runtime\python;%CD%\runtime\node;%CD%\runtime\ffmpeg\bin;%PATH%"
set "TEMP=%CD%\.cache\temp"
set "TMP=%TEMP%"
set "PIP_CACHE_DIR=%CD%\.cache\pip"
set "npm_config_cache=%CD%\.npm-cache"
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist ".venv\Scripts\python.exe" (
  echo Не найдено окружение .venv. Проверьте папку проекта и windows\setup.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -u studio\app.py
if errorlevel 1 pause
