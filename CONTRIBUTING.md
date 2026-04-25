# Contributing

Thanks for improving Shale Fracture Simulator.

## Development setup

```bash
python -m venv .venv
python -m pip install -r requirements.txt
npm ci
```

Run checks before opening a pull request:

```bash
python -m unittest discover -s tests
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
npm run build
```

## Data and calibration contributions

Calibration data must be traceable. When adding a paper or experiment:

- Add the source to `data/literature-calibration.json`.
- Include DOI or stable URL when available.
- Record the measurement units exactly.
- Add a test or calibration report showing the error before and after the change.
- Do not claim engineering-grade accuracy unless the dataset validates that domain.

## Code style

- Keep the Python core dependency-light and reproducible.
- Keep the web UI usable on desktop and mobile.
- Prefer explicit parameters in JSON over hidden constants in code.
- Generated outputs belong under `outputs/` and should not be committed unless they are moved into documentation intentionally.
