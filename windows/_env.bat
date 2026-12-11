@echo off
rem Общая настройка для батников. Подключается через: call "%~dp0_env.bat"
rem Не запускать напрямую.
rem
rem Задаёт:
rem   PY      - интерпретатор (.venv\Scripts\python.exe или python или py)
rem   PYARGS  - аргументы лаунчера (-3 для py, пусто в остальных случаях)
rem Возвращает код 1, если Python не найден.

set "PY="
set "PYARGS="

rem 1) Окружение внутри проекта — приоритет: там стоят requests/shapely
if exist "%~dp0..\.venv\Scripts\python.exe" (
  set "PY=.venv\Scripts\python.exe"
  exit /b 0
)

rem 2) Обычный python из PATH
python -c "import sys" >nul 2>nul
if not errorlevel 1 (
  set "PY=python"
  exit /b 0
)

rem 3) Лаунчер py (ставится вместе с Python с python.org)
py -3 -c "import sys" >nul 2>nul
if not errorlevel 1 (
  set "PY=py"
  set "PYARGS=-3"
  exit /b 0
)

exit /b 1
