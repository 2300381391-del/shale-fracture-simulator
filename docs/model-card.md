# Model Card

## Intended use

Shale Fracture Simulator is a research and teaching prototype for exploring two-phase oil-water flow in deformable shale fractures.

It is designed for:

- interactive parameter exploration
- reproducing the trends in the Khodadadi et al. 2020 microfluidic experiment
- batch experiments using a 2.5D rough-fracture LBM prototype
- transparent calibration reports

## Not intended for

- engineering-grade reservoir prediction without additional validation
- replacing commercial CFD or reservoir simulators
- safety-critical design decisions
- extrapolation outside the calibrated aperture, contact-angle, pressure, and fluid-property ranges

## Current calibration

The default fast preview model is calibrated against the six spontaneous imbibition velocity points reported by Khodadadi et al. 2020.

Current default fit:

- effective interfacial tension: `0.0002183 mN/m`
- contact angle bias: `10.2789 deg`
- RMSE: about `1.73 um/s`
- R2: about `0.819`

These values are effective calibration parameters. They should not be interpreted as direct physical measurements.

## Known limitations

- The web preview uses a simplified Washburn/Poiseuille relationship.
- The Python LBM core is a stable prototype using D2Q9 Shan-Chen pseudopotential interactions.
- The model is 2.5D: fracture aperture is represented as a field, not a full 3D flow domain.
- Mineral heterogeneity is represented statistically, not from actual EDS segmentation.
- Deformation is linear compliance, not a coupled geomechanics solver.

## Best path to higher fidelity

Add:

- segmented real fracture geometry or CT/microscope-derived masks
- measured oil-water interfacial tension for the exact fluids
- pressure-aperture curves under multiple back-pressure levels
- local contact-angle maps tied to mineral/EDS data
- independent validation cases from other rough-fracture microfluidic papers
