from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from simulator.models import deform_aperture, generate_fracture, load_params, paper_preview_series


ROOT = Path(__file__).resolve().parents[1]


class ModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.params = load_params(ROOT / "config" / "default-params.json")

    def test_defaults_match_paper_values(self) -> None:
        geometry = self.params["geometry"]
        fluids = self.params["fluids"]
        flow = self.params["flowControl"]
        self.assertEqual(geometry["shaleThicknessUm"], 500)
        self.assertEqual(geometry["meanApertureUm"], 80)
        self.assertEqual(flow["flowRateUlMin"], 1)
        self.assertEqual(flow["maxBackPressurePsi"], 10)
        self.assertAlmostEqual(fluids["oilViscosityCp"], 1.14)
        self.assertEqual(len(self.params["paperCalibration"]["spontaneousImbibition"]), 6)

    def test_washburn_preview_tracks_cosine_trend(self) -> None:
        rows = paper_preview_series(self.params)
        pairs = sorted((row["contactAngleDeg"], row["predictedUmS"]) for row in rows)
        velocities = [value for _, value in pairs]
        self.assertTrue(all(earlier >= later for earlier, later in zip(velocities, velocities[1:])))
        self.assertGreater(velocities[0], velocities[-1])

    def test_fracture_generator_respects_bounds(self) -> None:
        fracture = generate_fracture(self.params)
        aperture = fracture["aperture_um"]
        self.assertGreaterEqual(float(aperture.min()), self.params["geometry"]["apertureMinUm"])
        self.assertLessEqual(float(aperture.max()), self.params["geometry"]["apertureMaxUm"])
        self.assertTrue(np.all(fracture["bottom"] > fracture["top"]))
        self.assertEqual(fracture["solid"].shape, (self.params["geometry"]["gridNy"], self.params["geometry"]["gridNx"]))

    def test_pressure_deformation_opens_fracture(self) -> None:
        fracture = generate_fracture(self.params)
        at_zero = deform_aperture(fracture["aperture_um"], 0.0, self.params)
        at_ten = deform_aperture(fracture["aperture_um"], 10.0, self.params)
        self.assertGreater(float(at_ten.mean()), float(at_zero.mean()))


if __name__ == "__main__":
    unittest.main()
