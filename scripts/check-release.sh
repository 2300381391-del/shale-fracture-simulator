#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

python -m unittest discover -s tests
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
npm run build

echo "Release checks passed."
