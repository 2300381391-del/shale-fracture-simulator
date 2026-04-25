# Release Guide

## Before first public release

Replace placeholder repository URLs:

- `package.json`
- `pyproject.toml`
- `CITATION.cff`
- `README.md`
- `docs/quickstart.md`

Choose the final repository owner/name, for example:

```text
https://github.com/<owner>/shale-fracture-simulator
```

## Release checklist

Run:

```bash
python -m unittest discover -s tests
python -m simulator.calibrate --params config/default-params.json --out outputs/calibration --apply-best
npm run build
```

Or:

```bash
./scripts/check-release.sh
```

On Windows:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check-release.ps1
```

## Suggested GitHub release notes for v0.1.0

```markdown
Initial open-source release.

Highlights:
- Browser-based shale fracture two-phase flow workbench.
- Python NumPy D2Q9 Shan-Chen LBM batch simulation prototype.
- Literature-traceable calibration dataset.
- Automated calibration report generation.
- Windows/macOS/Linux setup scripts and Docker deployment.

Calibration:
- Primary calibration target: Khodadadi et al. 2020 Table 1 spontaneous imbibition velocities.
- Current default RMSE: about 1.73 um/s.
- Current default R2: about 0.819.

Known limitations:
- 2.5D prototype, not full 3D CFD.
- Linear fracture compliance.
- Statistical mineral heterogeneity unless users provide real maps.
```

## Recommended repository topics

```text
microfluidics
shale
fracture
two-phase-flow
lattice-boltzmann
spontaneous-imbibition
react
scientific-computing
```
