@echo off
setlocal
cd /d "%~dp0"

echo ========================================================
echo   HumanSim Studio Local - Windows Installer
echo ========================================================
echo.

set "PY_CMD="
where py >nul 2>nul
if %errorlevel%==0 set "PY_CMD=py -3"
if "%PY_CMD%"=="" (
    where python >nul 2>nul
    if %errorlevel%==0 set "PY_CMD=python"
)

if "%PY_CMD%"=="" goto :no_python

echo [1/3] Found Python:
%PY_CMD% --version
echo.

echo [2/3] Creating virtual environment .venv ...
if not exist ".venv\Scripts\python.exe" (
    %PY_CMD% -m venv .venv
    if errorlevel 1 goto :venv_fail
)

echo [3/3] Installing required packages from requirements.txt ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :pip_fail

echo.
echo ========================================================
echo   Installation complete!
echo ========================================================
echo Next step:
echo   - Run setup_openai_compatible.bat to configure OpenAI-Compatible API
echo   - Run start.bat to launch HumanSim Studio
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:no_python
echo [ERROR] Python 3 was not found in PATH.
echo Download Python 3.10+ from https://www.python.org/downloads/
echo Make sure to check "Add python.exe to PATH" during installation.
if /i not "%~1"=="--no-pause" pause
exit /b 1

:venv_fail
echo [ERROR] Failed to create .venv virtual environment.
if /i not "%~1"=="--no-pause" pause
exit /b 1

:pip_fail
echo [ERROR] Failed to install packages from requirements.txt.
echo Check your internet connection and try running install.bat again.
if /i not "%~1"=="--no-pause" pause
exit /b 1
