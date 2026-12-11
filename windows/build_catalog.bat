@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

echo === Каталог районов и микрорайонов ===
python scripts\01_build_catalog.py
if errorlevel 1 exit /b 1

echo.
echo === Валидация каталога ===
python scripts\01_build_catalog.py --check
endlocal
