@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: геометрия из OSM
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Загрузка границ из OSM ===
echo.
echo Качаем порциями, уже скачанное не трогаем.
echo Остановить: Ctrl+C - скачанное сохранится.
echo.
echo Примеры:
echo   windows\fetch_geometry.bat --limit 12           очередные 12 районов
echo   windows\fetch_geometry.bat --okrug Центральный  один округ
echo.

"%PY%" %PYARGS% scripts\02_fetch_geometry.py %*
if errorlevel 1 goto failed
echo.
"%PY%" %PYARGS% scripts\03_validate_geometry.py
if errorlevel 1 goto failed

echo.
echo [+] Геометрия обновлена, статусы в data\catalog\districts.json
set "RC=0"
goto end

:failed
echo.
echo [!] Ошибка - смотрите сообщения выше и папку logs\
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
