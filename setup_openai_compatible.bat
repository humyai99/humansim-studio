@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ========================================================
echo   HumanSim Studio - ตั้งค่า OpenAI-Compatible Server
echo ========================================================
echo.
echo ตัวอย่าง Base URL:
echo   - vLLM / LocalAI ในองค์กร:  http://127.0.0.1:8000/v1
echo   - LM Studio:                http://127.0.0.1:1234/v1
echo   - Ollama (/v1):             http://127.0.0.1:11434/v1
echo   - Typhoon (ไทย):            https://api.opentyphoon.ai/v1
echo   - OpenRouter:               https://openrouter.ai/api/v1
echo   - OpenAI:                   https://api.openai.com/v1
echo.

set /p "OAI_URL=กรอก Base URL [ค่าเริ่มต้น http://127.0.0.1:8000/v1]: "
if "%OAI_URL%"=="" set "OAI_URL=http://127.0.0.1:8000/v1"

set /p "OAI_MODEL=กรอกชื่อ Model ID [ค่าเริ่มต้น qwen2.5-7b-instruct]: "
if "%OAI_MODEL%"=="" set "OAI_MODEL=qwen2.5-7b-instruct"

set /p "OAI_KEY=กรอก API Key (ถ้าเซิร์ฟเวอร์ไม่ใช้ให้กด Enter ข้าม): "

(
  echo HUMANSIM_LLM_PROVIDER=openai_compatible
  echo OPENAI_BASE_URL=%OAI_URL%
  echo OPENAI_MODEL=%OAI_MODEL%
  echo OPENAI_API_KEY=%OAI_KEY%
) > .env

echo.
echo [OK] บันทึกไฟล์ .env เรียบร้อยแล้ว!
echo      Provider : openai_compatible
echo      Base URL : %OAI_URL%
echo      Model    : %OAI_MODEL%
echo.
set /p "RUN_NOW=ต้องการเปิด HumanSim Studio ทันทีเลยไหม? (Y/N) [Y]: "
if /i "%RUN_NOW%"=="" set "RUN_NOW=Y"
if /i "%RUN_NOW%"=="Y" (
  call start.bat
)
