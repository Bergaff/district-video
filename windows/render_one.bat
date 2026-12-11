@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

if "%~1"=="" (
  echo Использование: windows\render_one.bat ^<ID^|slug^|имя^> [--force] [--commit]
  echo Пример:        windows\render_one.bat Тверской
  exit /b 1
)

echo === Рендер района: %* ===
python scripts\render_one.py --id "%~1" %2 %3 %4
if errorlevel 1 (
  echo.
  echo [!] Рендер завершился с ошибкой. Смотрите сообщения выше.
  exit /b 1
)

echo.
echo Готово. Видео лежит в папке output\
dir /b output\*.mp4
endlocal
