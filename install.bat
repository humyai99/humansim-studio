@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ========================================================
echo   HumanSim Studio Local - Windows Installer
echo   ระบบจำลองพฤติกรรมมนุษย์เพื่อพัฒนา AI (รัน 100%% บนเครื่อง)
echo ========================================================
echo.

REM ตรวจหา Python
set "PY_CMD="
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY_CMD=py -3"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY_CMD=python"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] ไม่พบ Python 3 ในเครื่องนี้
    echo กรุณาดาวน์โหลด Python 3.10+ จาก https://www.python.org/downloads/
    echo และติ๊ก "Add python.exe to PATH" ระหว่างติดตั้ง แล้วรันไฟล์นี้อีกครั้ง
    pause
    exit /b 1
)

echo [1/3] พบ Python แล้ว:
%PY_CMD% --version

echo.
echo [2/3] กำลังสร้าง Virtual Environment (.venv)...
if not exist ".venv" (
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] สร้าง .venv ไม่สำเร็จ
        pause
        exit /b 1
    )
)

echo.
echo [3/3] กำลังติดตั้งไลบรารีที่จำเป็น (FastAPI, Uvicorn, HTTPX)...
.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] ติดตั้งแพ็กเกจไม่สำเร็จ กรุณาตรวจสอบการเชื่อมต่ออินเทอร์เน็ตระหว่างติดตั้ง
    pause
    exit /b 1
)

echo.
echo ========================================================
echo   ติดตั้งเสร็จสมบูรณ์!
echo ========================================================
where ollama >nul 2>nul
if %errorlevel%==0 (
    echo [OK] พบ Ollama ในเครื่องแล้ว
    echo      แนะนำโมเดลภาษาไทย/ทั่วไป: ollama pull qwen2.5:7b
) else (
    echo [TIP] ยังไม่พบ Ollama ในเครื่อง (สามารถใช้งาน Offline Engine ได้ทันที)
    echo       หากต้องการเชื่อม Local LLM ให้โหลด Ollama ที่ https://ollama.com/download
    echo       แล้วรันคำสั่ง: ollama pull qwen2.5:7b
)
echo.
echo ขั้นต่อไป: ดับเบิลคลิกไฟล์ start.bat เพื่อเปิดใช้งาน HumanSim Studio
echo.
pause
