@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0.."

echo === moscow-map-videos: установка для Windows 10 ===
echo.

where node >nul 2>nul
if errorlevel 1 (
  echo [!] Node.js не найден. Установите Node 20 LTS: https://nodejs.org
  exit /b 1
)
where python >nul 2>nul
if errorlevel 1 (
  echo [!] Python не найден. Установите Python 3.11: https://python.org
  exit /b 1
)

echo [1/3] Python-зависимости...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo [2/3] Node-зависимости (remotion)...
pushd remotion
call npm install --no-audit --no-fund
if errorlevel 1 (
  popd
  exit /b 1
)

echo [3/3] Chromium для Remotion (скачается один раз)...
call npx remotion browser ensure
popd

echo.
echo Готово. Дальше:
echo   windows\build_catalog.bat
echo   windows\render_one.bat Тверской
echo.
endlocal
