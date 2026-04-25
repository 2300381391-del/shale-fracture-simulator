$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  throw "Python 3.10+ is required. Install Python, then rerun this script."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
  throw "Node.js/npm is required. Install Node.js 20+, then rerun this script."
}

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
npm ci

Write-Host "Setup complete."
Write-Host "Run: powershell -ExecutionPolicy Bypass -File scripts\\start.ps1"
