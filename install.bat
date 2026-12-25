@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

echo.
echo   Video Manager - system-selective installer
echo   ------------------------------------------------------------
echo   Choose which subsystem(s) to install when prompted.
echo.

py -3 -c "import sys" >nul 2>nul
if %errorlevel%==0 (
    set "PY_CMD=py -3"
) else (
    set "PY_CMD=python"
)
%PY_CMD% install.py %*
set RC=%ERRORLEVEL%

echo.
if "%RC%"=="0" (
    echo   [DONE] Install finished. Start backend with: cd backend ^&^& venv\Scripts\python app.py
) else (
    echo   [FAILED] Installer exited with code %RC%. Fix the issue above and run again.
)
echo.
pause
