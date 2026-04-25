$ErrorActionPreference = "Stop"
Set-Location -Path (Split-Path -Parent $PSScriptRoot)
python -m simulator.run_simulation --params config/default-params.json --out outputs/demo --steps 300
