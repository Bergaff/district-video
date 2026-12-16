@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "PYTHONUTF8=1"
call "%~dp0_env.bat"
if errorlevel 1 exit /b 1
"%PY%" %PYARGS% scripts\02_fetch_geometry.py --category micros
set "RC=%errorlevel%"
"%PY%" %PYARGS% scripts\03_validate_geometry.py --category micros
if errorlevel 1 set "RC=1"
pause
exit /b %RC%
