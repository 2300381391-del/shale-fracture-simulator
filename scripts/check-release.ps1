$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)

python -m unittest discover -s tests
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
npm run build

Write-Host "Release checks passed."
