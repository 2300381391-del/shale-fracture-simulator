#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
