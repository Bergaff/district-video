@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: рендер района
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if "%~1"=="" goto usage

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Рендер района: %~1 ===
echo.
"%PY%" %PYARGS% scripts\render_one.py --id "%~1" %2 %3 %4
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo [!] Рендер не удался, код %RC%.
  echo     Полный лог лежит в папке logs\ - пришлите последний файл.
  goto end
)
echo [+] Готово. Видео в папке output\:
dir /b output\*.mp4 2>nul
goto end

:usage
echo Использование: windows\render_one.bat ^<ID^|slug^|имя^> [--force] [--commit] [--format phone]
echo Примеры:       windows\render_one.bat Тверской
echo                 windows\render_one.bat rel_1257786 --force
echo                 windows\render_one.bat Тверской --format phone
echo                 windows\render_one.bat Тверской --format both
set "RC=1"
goto end

:no_python
echo [!] Python не найден.
echo     Поставьте Python 3.11 с https://python.org
echo     и включите галочку "Add python.exe to PATH" при установке.
set "RC=1"

:end
echo.
pause
endlocal & exit /b %RC%
