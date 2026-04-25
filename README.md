# Shale Fracture Simulator

Interactive 2.5D simulator for oil-water two-phase flow in deformable shale fractures, inspired by the Utica shale microfluidic system reported by Khodadadi et al. (2020).

The project includes:

- a browser-based React/Vite instrument console
- a Python NumPy D2Q9 Shan-Chen LBM batch prototype
- shared JSON parameters for web and Python workflows
- literature-traceable calibration data
- automated calibration reports with residuals and error metrics

> Accuracy note: this is a research and teaching prototype. It is calibrated against published microfluidic data, but it is not a substitute for validated commercial CFD or reservoir simulation.

## Quickstart

中文使用说明书见：`docs/user-manual-zh.md`

导出桌面 PDF 说明书：

```bash
python scripts/export_manual_pdf.py
```

### Windows

```powershell
git clone https://github.com/2300381391-del/shale-fracture-simulator.git
cd shale-fracture-simulator
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

Open `http://127.0.0.1:5174`.

### macOS/Linux

```bash
git clone https://github.com/2300381391-del/shale-fracture-simulator.git
cd shale-fracture-simulator
chmod +x scripts/*.sh
./scripts/setup.sh
./scripts/start.sh
```

Open `http://127.0.0.1:5174`.

### Docker

```bash
docker compose up --build
```

Open `http://127.0.0.1:8000`.

## Main Workflows

Run the web workbench:

```bash
npm run start
```

Run the calibrated Python batch simulation:

```bash
python -m simulator.run_simulation --params config/default-params.json --out outputs/demo --steps 300
```

Run literature calibration:

```bash
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
```

Search for new literature candidates:

```bash
python -m simulator.literature --config config/literature-search-queries.json --library data/literature-calibration.json --out data/literature-candidates.json --report outputs/literature/literature-learning-report.md
```

Generate an engineering interpretation report from uploaded project data:

```bash
python -m simulator.engineering_report --data data/example-engineering-data.csv --params config/default-params.json --out outputs/engineering-report
```

Run release checks:

```bash
python -m unittest discover -s tests
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
npm run build
```

Or use:

```bash
npm run test:python
npm run calibrate
npm run build
```

## What You Can Adjust

The browser workbench exposes:

- experiment mode: water drive oil, oil drive water, spontaneous imbibition, pressurized deformation
- fracture length, mean aperture, roughness amplitude, JRC
- contact-angle mean, spread, calibrated bias, mineral wetting patch fraction
- flow rate, back pressure, water/oil viscosity, effective interfacial tension
- deformation compliance

Parameters live in `config/default-params.json`. The web app can import/export compatible JSON files.

## Outputs

Python batch runs write to `outputs/`:

- `metrics.csv`
- `simulation.gif`
- `frames/frame_*.png`

Generated outputs are ignored by Git by default.

## Calibration

Literature data is stored in `data/literature-calibration.json`.
Search queries and ranking weights are stored in `config/literature-search-queries.json`.

Current default fast-model calibration uses Khodadadi et al. (2020) Table 1 spontaneous imbibition velocities:

- effective interfacial tension: `0.0002183 mN/m`
- contact angle bias: `10.2789 deg`
- RMSE: about `1.73 um/s`
- R2: about `0.819`

The calibration script writes:

- `outputs/calibration/calibration-report.md`
- `outputs/calibration/calibration-report.json`
- `outputs/calibration/calibrated-params.json`

The literature search script writes:

- `data/literature-candidates.json`
- `outputs/literature/literature-learning-report.md`

The engineering report script writes:

- `outputs/engineering-report/engineering-report.md`
- `outputs/engineering-report/engineering-report.json`
- `outputs/engineering-report/observed-vs-predicted.png`
- `outputs/engineering-report/residual-bars.png`
- `outputs/engineering-report/parameter-summary.png`

## Repository Layout

```text
config/                 default shared parameter JSON
data/                   literature calibration database
docs/                   quickstart, model card, references
simulator/              Python numerical and calibration core
src/                    React/Vite web workbench
tests/                  Python tests
scripts/                setup, start, simulation, calibration, release checks
outputs/                generated local outputs, ignored by Git
```

## Model Scope

See `docs/model-card.md` for intended use, limitations, calibration status, and the best path to higher fidelity.

Short version:

- web preview: simplified Washburn/Poiseuille relationship
- Python batch core: stable D2Q9 Shan-Chen LBM prototype
- geometry: 2.5D rough fracture with aperture as a field
- deformation: linear compliance relation
- mineral heterogeneity: statistical patches unless real EDS/contact-angle maps are supplied

## Citation

If you use this project in research, cite the software metadata in `CITATION.cff` and the calibration references in `docs/references.md`.

Primary calibration reference:

Khodadadi, B. et al. (2020). Direct observation of two-phase flow in deformable fractures of shales: A Utica shale example. Journal of Petroleum Science and Engineering. DOI: `10.1016/j.petrol.2020.107487`.

## Contributing

See `CONTRIBUTING.md`.

New calibration data must include traceable sources, units, and error metrics.

## License

MIT. See `LICENSE`.
