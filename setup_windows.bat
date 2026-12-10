@echo off
setlocal
cd /d "%~dp0"
py -3.12 -c "import sys; print(sys.version)" || goto :no_python
set "GAP_ENV=.venv"
if exist ".venv" (
    ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(sys.version_info[:2] != (3, 12))" >nul 2>&1 || set "GAP_ENV=.venv-py312"
)
if not exist "%GAP_ENV%" py -3.12 -m venv "%GAP_ENV%" || exit /b 1
set "GAP_PY=%GAP_ENV%\Scripts\python.exe"
"%GAP_PY%" -c "import sys; raise SystemExit(sys.version_info[:2] != (3, 12))" || exit /b 1
"%GAP_PY%" -m pip install -r requirements-installer.txt || exit /b 1
"%GAP_PY%" -m pip install -r requirements.txt || exit /b 1
"%GAP_PY%" -m pip check || exit /b 1
"%GAP_PY%" scripts\check_python.py || exit /b 1
"%GAP_PY%" -m database init || exit /b 1
echo Setup complete using %GAP_PY%. Run start_windows.bat.
exit /b 0

:no_python
echo Install Python 3.12 with the Windows Python launcher, then run setup again.
exit /b 1
