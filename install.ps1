# SHAKER AI STUDIO - Community Edition: install into a local virtual environment (Windows PowerShell 5.1+).
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Python path\to\python.exe]
# Creates .venv in this folder only. Does not change PATH, system settings or GPU drivers.
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& $Python -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10 or newer is needed'"
if ($LASTEXITCODE -ne 0) { exit 1 }
if (-not (Test-Path .venv)) { & $Python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e .
if ($LASTEXITCODE -ne 0) { exit 1 }
Write-Output ""
Write-Output "Installed. Check your setup with:"
Write-Output "  .\.venv\Scripts\shaker-studio.exe doctor"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and -not $env:SHAKER_FFMPEG) {
    Write-Output "FFmpeg was not found. Install it (for example: winget install Gyan.FFmpeg) or set SHAKER_FFMPEG and SHAKER_FFPROBE."
}
