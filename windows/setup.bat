@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: установка
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Установка в папку проекта: %CD% ===
echo.
echo   Python-пакеты   -^>  .venv\
echo   Node-пакеты     -^>  remotion\node_modules\
echo   Chromium        -^>  remotion\node_modules\.remotion\
echo   Кэши npm/pip    -^>  .npm-cache\, .cache\pip\
echo   Логи            -^>  logs\
echo.
echo Может занять несколько минут (Chromium ~150 МБ качается один раз).
echo.

"%PY%" %PYARGS% scripts\setup_local.py --step all
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo [!] Установка завершилась с ошибкой, код %RC%.
  echo     Подробности выше и в папке logs\
) else (
  echo [+] Готово. Дальше: windows\build_catalog.bat и windows\render_one.bat
)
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
