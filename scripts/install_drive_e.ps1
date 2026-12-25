# HumanSim Studio Local - Windows 1-Command Installer for Drive E:\
$ErrorActionPreference = "Stop"

$TargetDir = "E:\humansim-studio"
$ZipUrl = "https://github.com/humyai99/humansim-studio/archive/refs/heads/main.zip"
$TempZip = Join-Path $env:TEMP "humansim-studio-main.zip"
$TempExtract = Join-Path $env:TEMP "humansim-studio-extract"

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  HumanSim Studio Local - Install to E:\humansim-studio" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

if (-not (Test-Path "E:\")) {
    Write-Host "[ERROR] Drive E:\ was not found on this PC." -ForegroundColor Red
    exit 1
}

Write-Host "[1/4] Downloading latest release from GitHub..." -ForegroundColor Yellow
Invoke-WebRequest -Uri $ZipUrl -OutFile $TempZip -UseBasicParsing

if (Test-Path $TempExtract) { Remove-Item -Recurse -Force $TempExtract }
Expand-Archive -Path $TempZip -DestinationPath $TempExtract -Force

$ExtractedRoot = Join-Path $TempExtract "humansim-studio-main"
if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
}

Write-Host "[2/4] Copying files to $TargetDir ..." -ForegroundColor Yellow
Get-ChildItem -Path $ExtractedRoot | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $TargetDir -Recurse -Force
}

Remove-Item -Force $TempZip -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force $TempExtract -ErrorAction SilentlyContinue

Write-Host "[3/4] Installing Python virtual environment and packages..." -ForegroundColor Yellow
Set-Location $TargetDir
cmd /c "install.bat --no-pause"
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] install.bat failed with exit code $LASTEXITCODE" -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host "[4/4] Opening OpenAI-Compatible configuration..." -ForegroundColor Yellow
cmd /c "setup_openai_compatible.bat"
