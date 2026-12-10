@echo off
setlocal
cd /d "%~dp0"

if defined LEARNING_GAP_PYTHON (
    "%LEARNING_GAP_PYTHON%" scripts\check_python.py || exit /b 1
    set "GAP_PY=%LEARNING_GAP_PYTHON%"
    goto :launch
)

for %%P in (".venv-py312\Scripts\python.exe" ".venv\Scripts\python.exe" ".venv-clean\Scripts\python.exe") do (
    if exist "%%~P" (
        "%%~P" scripts\check_python.py --preferred >nul 2>&1 && (
            set "GAP_PY=%%~P"
            goto :launch
        )
    )
)
if defined VIRTUAL_ENV (
    "%VIRTUAL_ENV%\Scripts\python.exe" scripts\check_python.py >nul 2>&1 && (
        set "GAP_PY=%VIRTUAL_ENV%\Scripts\python.exe"
        goto :launch
    )
)
py -3.12 scripts\check_python.py >nul 2>&1 || (
    echo No usable Python environment found. Run setup_windows.bat.
    exit /b 1
)
if "%~1"=="--print-python" (
    py -3.12 -c "import sys; print(sys.executable)"
    exit /b %errorlevel%
)
py -3.12 -m database init || exit /b 1
py -3.12 -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502 %*
exit /b %errorlevel%

:launch
if "%~1"=="--print-python" (
    "%GAP_PY%" -c "import sys; print(sys.executable)"
    exit /b %errorlevel%
)
"%GAP_PY%" -m database init || exit /b 1
"%GAP_PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502 %*
exit /b %errorlevel%
