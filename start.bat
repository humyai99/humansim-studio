@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ยังไม่ได้ติดตั้งสภาพแวดล้อม กำลังรัน install.bat ให้อัตโนมัติ...
    call install.bat
    if errorlevel 1 exit /b 1
)

echo ========================================================
echo   กำลังเปิด HumanSim Studio บนเครื่องนี้เท่านั้น
echo   URL: http://127.0.0.1:8765
echo   ฐานข้อมูล: data\humansim.db (เก็บในเครื่อง 100%%)
echo   กด Ctrl+C หรือปิดหน้าต่างนี้เพื่อหยุดการทำงาน
echo ========================================================
echo.

REM เปิดเบราว์เซอร์อัตโนมัติหลังเซิร์ฟเวอร์เริ่มทำงาน 2 วินาที
start "" /b cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8765"

.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
pause
