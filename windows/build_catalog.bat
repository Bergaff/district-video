@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: каталог районов
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Обновление каталога ===
echo.
"%PY%" %PYARGS% scripts\01_build_catalog.py
if errorlevel 1 goto failed

echo.
echo === Проверка каталога ===
echo.
"%PY%" %PYARGS% scripts\01_build_catalog.py --check
if errorlevel 1 goto failed

echo.
echo [+] Каталоги валидны: data\catalog\districts.json и micros.json
set "RC=0"
goto end

:failed
echo.
echo [!] Ошибка. Смотрите сообщения выше.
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
