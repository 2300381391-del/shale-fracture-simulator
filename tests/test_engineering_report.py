from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from simulator.engineering_report import build_report, load_engineering_data, write_outputs
from simulator.models import load_params


ROOT = Path(__file__).resolve().parents[1]


class EngineeringReportTests(unittest.TestCase):
    def test_load_example_and_build_report(self) -> None:
        params = load_params(ROOT / "config" / "default-params.json")
        data = load_engineering_data(ROOT / "data" / "example-engineering-data.csv")
        usable, summary = build_report(data, params)
        self.assertEqual(summary["rowCount"], 6)
        self.assertEqual(summary["usableRows"], 6)
        self.assertLess(summary["rmseUmS"], 3.0)
        self.assertIn("residualUmS", usable.columns)

    def test_write_outputs(self) -> None:
        params = load_params(ROOT / "config" / "default-params.json")
        data = load_engineering_data(ROOT / "data" / "example-engineering-data.csv")
        usable, summary = build_report(data, params)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            write_outputs(usable, summary, out)
            self.assertTrue((out / "engineering-report.md").exists())
            self.assertTrue((out / "observed-vs-predicted.png").exists())
            self.assertTrue((out / "residual-bars.png").exists())


if __name__ == "__main__":
    unittest.main()
