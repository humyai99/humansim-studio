@echo off
setlocal
cd /d "%~dp0"

echo ========================================================
echo   HumanSim Studio - OpenAI-Compatible Setup
echo ========================================================
echo.
echo Example Base URLs:
echo   - Intranet vLLM / LocalAI : http://127.0.0.1:8000/v1
echo   - LM Studio               : http://127.0.0.1:1234/v1
echo   - Ollama OpenAI API       : http://127.0.0.1:11434/v1
echo   - Typhoon                 : https://api.opentyphoon.ai/v1
echo   - OpenRouter              : https://openrouter.ai/api/v1
echo   - OpenAI                  : https://api.openai.com/v1
echo.

set "OAI_URL="
set /p "OAI_URL=Enter Base URL [default http://127.0.0.1:8000/v1]: "
if "%OAI_URL%"=="" set "OAI_URL=http://127.0.0.1:8000/v1"

set "OAI_MODEL="
set /p "OAI_MODEL=Enter Model ID [default qwen2.5-7b-instruct]: "
if "%OAI_MODEL%"=="" set "OAI_MODEL=qwen2.5-7b-instruct"

set "OAI_KEY="
set /p "OAI_KEY=Enter API Key [press Enter to leave blank]: "

> .env echo HUMANSIM_LLM_PROVIDER=openai_compatible
>> .env echo OPENAI_BASE_URL=%OAI_URL%
>> .env echo OPENAI_MODEL=%OAI_MODEL%
>> .env echo OPENAI_API_KEY=%OAI_KEY%

echo.
echo [OK] Saved configuration to .env
echo      Provider : openai_compatible
echo      Base URL : %OAI_URL%
echo      Model    : %OAI_MODEL%
echo.

set "RUN_NOW="
set /p "RUN_NOW=Launch HumanSim Studio now? [Y/N, default Y]: "
if "%RUN_NOW%"=="" set "RUN_NOW=Y"
if /i "%RUN_NOW%"=="Y" call start.bat
