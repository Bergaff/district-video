@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: проверка приёмки
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Проверка приёмки MVP (ТЗ, раздел 8) ===
echo.
"%PY%" %PYARGS% scripts\check_acceptance.py
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo [!] Есть непройденные проверки. Подробности выше.
) else (
  echo [+] Все проверки приёмки пройдены.
)

:end
echo.
pause
endlocal & exit /b %RC%

:no_python
echo [!] Python не найден.
echo     Поставьте Python 3.11 с https://python.org
echo     и включите галочку "Add python.exe to PATH" при установке.
set "RC=1"
goto end
