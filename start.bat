@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running install.bat first...
    call install.bat --no-pause
    if errorlevel 1 (
        pause
        exit /b 1
    )
)

echo ========================================================
echo   HumanSim Studio Local is starting...
echo   URL      : http://127.0.0.1:8765
echo   Database : data\humansim.db
echo   Press Ctrl+C or close this window to stop.
echo ========================================================
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8765"

".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
pause
