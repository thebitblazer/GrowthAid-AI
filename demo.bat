@echo off
setlocal
cd /d "%~dp0"
if /I "%GROWTH_MODE%"=="production" exit /b 1
set "GROWTH_MODE=demo"
set "GROWTH_SECRET="
set "GROWTH_HOME=%CD%\private\demo"
set "GROWTH_PORT=5070"
if not exist ".venv\Scripts\python.exe" (
  echo Install the runtime from README.md first.
  exit /b 1
)
".venv\Scripts\python.exe" demo.py || exit /b 1
".venv\Scripts\python.exe" app.py
