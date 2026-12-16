@echo off
setlocal EnableExtensions
cd /d "%~dp0.."
set "PYTHONUTF8=1"
call "%~dp0_env.bat"
if errorlevel 1 exit /b 1
for %%D in (rel_1257786 rel_1257484 rel_1255987) do (
  "%PY%" %PYARGS% scripts\render_one.py --id %%D --skip-fetch --restore-missing
  if errorlevel 1 goto failed
)
"%PY%" %PYARGS% scripts\check_acceptance.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Failed. See logs.
pause
exit /b 1
