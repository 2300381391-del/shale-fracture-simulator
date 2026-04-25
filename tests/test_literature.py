from __future__ import annotations

import unittest

from simulator.literature import PaperRecord, extract_parameter_hints, score_record


class LiteratureTests(unittest.TestCase):
    def test_parameter_hint_extraction(self) -> None:
        text = "The fracture aperture ranged from 60-100 um. Contact angle was 35 deg. Flow rate was 1 ul/min."
        hints = extract_parameter_hints(text)
        self.assertIn("aperture", hints)
        self.assertIn("contactAngle", hints)
        self.assertIn("flowRate", hints)

    def test_scoring_promotes_relevant_microfluidic_paper(self) -> None:
        config = {
            "scoringKeywords": {
                "shale": 5,
                "fracture": 5,
                "microfluidic": 5,
                "two-phase": 4,
                "contact angle": 4,
                "wettability": 4,
            },
            "negativeKeywords": {},
        }
        record = PaperRecord(
            title="Shale microfluidic two-phase fracture flow with contact angle and wettability",
            year=2024,
            doi="10.0000/example",
            url="https://example.test",
            source="unit",
            abstract="A rough deformable fracture microfluidic experiment.",
        )
        scored = score_record(record, config)
        self.assertGreaterEqual(scored.score, 20)
        self.assertEqual(scored.role, "calibration_candidate")


if __name__ == "__main__":
    unittest.main()
