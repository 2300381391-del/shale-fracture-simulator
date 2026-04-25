$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
