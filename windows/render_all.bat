@echo off
chcp 65001 >nul 2>&1
setlocal EnableExtensions
cd /d "%~dp0.."
title moscow-map-videos: пакетный рендер
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

call "%~dp0_env.bat"
if errorlevel 1 goto no_python

echo === Пакетный рендер районов ===
echo.
echo Без аргументов - доделать всё, что ещё не отрендерено.
echo Остановить: Ctrl+C (прогресс сохранится, при следующем запуске продолжит).
echo Формат по умолчанию - вертикальный 1080x1920.
echo.
echo Примеры:
echo   windows\render_all.bat --dry-run             показать план
echo   windows\render_all.bat --limit 5             первые 5 районов
echo   windows\render_all.bat --okrug Центральный   только один округ
echo   windows\render_all.bat --skip-fetch          без интернета (из data\geo)
echo   windows\render_all.bat --format phone        горизонтальные 1920x1080
echo   windows\render_all.bat --format both         оба формата подряд
echo.

"%PY%" %PYARGS% scripts\render_all.py %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo [!] Были ошибки или рендер прерван - смотрите logs\
  echo     Запустите ещё раз: уже готовые районы пропустятся.
) else (
  echo [+] Готово. Сводка: logs\render_all_report.txt
)
echo.
pause
endlocal & exit /b %RC%

:no_python
echo [!] Python не найден.
echo     Поставьте Python 3.11 с https://python.org
echo     и включите галочку "Add python.exe to PATH" при установке.
set "RC=1"
echo.
pause
endlocal & exit /b %RC%
