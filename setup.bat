@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if errorlevel 1 (
  set "PYEXE=python"
) else (
  set "PYEXE=py -3.12"
)
%PYEXE% -c "import sys,platform;sys.exit(0 if sys.version_info[:2]==(3,12) and platform.machine().upper() in ('AMD64','X86_64') and sys.maxsize>2**32 else 1)"
if errorlevel 1 (
  echo Install 64-bit Python 3.12 for Windows x64 with the Python launcher and pip, then retry.
  exit /b 1
)
%PYEXE% -m venv .venv || exit /b 1
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links=wheels --require-hashes -r windows.lock || exit /b 1
".venv\Scripts\python.exe" storage.py init || exit /b 1
echo Setup complete. Run start.bat from this folder.
