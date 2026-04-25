from __future__ import annotations

import unittest
from pathlib import Path

from simulator.calibrate import fit_effective_sigma, fit_sigma_and_angle_bias
from simulator.models import load_params


ROOT = Path(__file__).resolve().parents[1]


class CalibrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.params = load_params(ROOT / "config" / "default-params.json")

    def test_sigma_fit_improves_reasonable_error(self) -> None:
        result = fit_effective_sigma(self.params)
        self.assertGreater(result["effectiveInterfacialTensionMnM"], 0)
        self.assertLess(result["rmseUmS"], 3.0)

    def test_angle_bias_fit_is_bounded_and_useful(self) -> None:
        result = fit_sigma_and_angle_bias(self.params)
        self.assertGreater(result["effectiveInterfacialTensionMnM"], 0)
        self.assertLess(abs(result["contactAngleBiasDeg"]), 35)
        self.assertLess(result["rmseUmS"], 2.5)


if __name__ == "__main__":
    unittest.main()
