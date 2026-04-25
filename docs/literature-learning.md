# Literature Learning Workflow

The simulator can search for new literature candidates and rank them before any model parameters are changed.

Run:

```bash
python -m simulator.literature \
  --config config/literature-search-queries.json \
  --library data/literature-calibration.json \
  --out data/literature-candidates.json \
  --report outputs/literature/literature-learning-report.md
```

The command searches OpenAlex and Crossref, removes sources already present in `data/literature-calibration.json`, scores candidates with domain keywords, classifies their likely role, and extracts simple parameter hints from title/abstract text.

## Roles

- `calibration_candidate`: likely to contain directly useful microfluidic or shale fracture validation data.
- `validation_candidate`: likely to constrain contact angle, wettability, imbibition, or rough-fracture behavior.
- `model_upgrade_candidate`: useful for improving equations or numerical methods.
- `background`: relevant context, but not enough to change parameters.

## Important rule

The search command does not automatically overwrite calibrated parameters. A paper must be reviewed, its units checked, and its measurement domain compared with the current model card before it is moved into `data/literature-calibration.json`.

## Good next upgrades

- Add a PDF extraction workflow for open-access papers with tables.
- Store extracted numeric datasets as separate JSON files under `data/validation/`.
- Fit multiple datasets with dataset-specific weights instead of fitting only Khodadadi et al. 2020 Table 1.
- Add a color-gradient LBM option for stronger viscosity ratios and more controlled contact angles.
