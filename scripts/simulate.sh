#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m simulator.run_simulation --params config/default-params.json --out outputs/demo --steps 300
