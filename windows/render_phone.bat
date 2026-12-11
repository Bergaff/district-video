@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: горизонтальный ролик
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Горизонтальный ролик 1920x1080 ===
echo.
echo Телефон выезжает из-за левого края, внутри карта Москвы,
echo справа - название, категории, отзыв и кнопка.
echo.
echo Район по умолчанию: Тверской. Другой: render_phone.bat "Хамовники"
echo.

set "TARGET=%~1"
if "%TARGET%"=="" set "TARGET=Тверской"

"%PY%" %PYARGS% scripts\render_one.py --id "%TARGET%" --format phone
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo [!] Рендер не удался, код %RC%.
  echo     Полный лог лежит в папке logs\ - пришлите последний файл.
  goto end
)
echo [+] Готово. Видео в папке output\:
dir /b output\*_phone_*.mp4 2>nul
echo.
echo Запустить: откройте файл в плеере или в папке output\.
goto end

:no_python
echo [!] Python не найден.
echo     Сначала запустите windows\setup.bat
set "RC=1"

:end
echo.
pause
endlocal & exit /b %RC%
