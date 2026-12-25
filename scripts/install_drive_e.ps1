# HumanSim Studio Local — Windows 1-Command Installer for Drive E:\
# รันได้บน Windows 10/11 PowerShell โดยไม่ต้องติดตั้ง Git ล่วงหน้า
$ErrorActionPreference = "Stop"

$TargetDir = "E:\humansim-studio"
$ZipUrl = "https://github.com/humyai99/humansim-studio/archive/refs/heads/main.zip"
$TempZip = Join-Path $env:TEMP "humansim-studio-main.zip"
$TempExtract = Join-Path $env:TEMP "humansim-studio-extract"

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  HumanSim Studio Local — ติดตั้งลงไดร์ฟ E:\humansim-studio" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

if (-not (Test-Path "E:\")) {
    Write-Host "[ERROR] ไม่พบไดร์ฟ E:\ ในเครื่องนี้ กรุณาตรวจสอบไดร์ฟก่อนรันอีกครั้ง" -ForegroundColor Red
    exit 1
}

Write-Host "[1/4] กำลังดาวน์โหลดโปรเจกต์ล่าสุดจาก GitHub..." -ForegroundColor Yellow
Invoke-WebRequest -Uri $ZipUrl -OutFile $TempZip -UseBasicParsing

if (Test-Path $TempExtract) { Remove-Item -Recurse -Force $TempExtract }
Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force

$ExtractedRoot = Join-Path $TempExtract "humansim-studio-main"
if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

Write-Host "[2/4] กำลังคัดลอกไฟล์ไปยัง $TargetDir (เก็บข้อมูลเก่า data\ และ .env ไว้ถ้ามี)..." -ForegroundColor Yellow
Get-ChildItem -Path $ExtractedRoot | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $TargetDir -Recurse -Force
}

Remove-Item -Force $TempZip -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $TempExtract -ErrorAction SilentlyContinue

Write-Host "[3/4] กำลังติดตั้ง Python Virtual Environment และไลบรารี..." -ForegroundColor Yellow
Set-Location $TargetDir
cmd /c "install.bat"

Write-Host "[4/4] กำลังเปิดหน้าตั้งค่า OpenAI-Compatible..." -ForegroundColor Yellow
cmd /c "setup_openai_compatible.bat"
