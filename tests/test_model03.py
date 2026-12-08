import copy
import unittest
from unittest.mock import patch

from tools.catalog_profile import (
    BASELINE_SHA,
    compatible_history,
    prefix_hashes,
    preserves_baseline,
    require_baseline,
)
from tools.review_catalog import prepare, describe, priority_reasons
from tools.catalog_profile import BASELINE_PREFIX


def specimens():
    return [
        {
            "id": f"{cell}_{j}",
            "cell_type": cell,
            "photo": f"{cell}_{j}.jpg",
            "mask": f"{cell}_{j}_mask.png",
            "sprite": f"{cell}_{j}_sprite.png",
            "photo_sha256": "a" * 64,
            "mask_sha256": "b" * 64,
            "sprite_sha256": "c" * 64,
            "nucleus_area_fraction": (j + 1) / 40,
            "cell_pixels": 1000 + j,
            "annotation": {"nucleus_shape": "round" if j < 20 else "other"},
            "qa": {
                "status": "technical_pass",
                "expert_review": "pending",
                "pixel_mismatches": 0,
                "largest_component_fraction": 0.96 + j / 1000,
            },
        }
        for cell in BASELINE_PREFIX
        for j in range(30)
    ]


class Model03Tests(unittest.TestCase):
    def test_prefix_integrity_and_compatible_history(self):
        rows = specimens()
        with patch("tools.catalog_profile.BASELINE_PREFIX", prefix_hashes(rows)):
            self.assertTrue(preserves_baseline(rows))
            self.assertEqual(compatible_history(rows, "d" * 64), BASELINE_SHA)
            self.assertIsNone(compatible_history(rows, BASELINE_SHA))
            rows[29]["annotation"]["nucleus_shape"] = "changed"
            require_baseline(rows)
            rows[0]["photo_sha256"] = "e" * 64
            self.assertFalse(preserves_baseline(rows))
            self.assertIsNone(compatible_history(rows, "d" * 64))
            with self.assertRaisesRegex(ValueError, "baseline records changed"):
                require_baseline(rows)

    def test_review_rows_have_no_automatic_verdict(self):
        rows = specimens()
        records, classes = prepare(rows, "d" * 64)
        self.assertEqual(len(records), 150)
        self.assertEqual(sum(r["cohort"] == "new" for r in records), 50)
        self.assertEqual(len({r["id"] for r in records}), 150)
        for r in records:
            self.assertEqual(r["expert_status"], "pending")
            for key in (
                "reviewer",
                "label_assessment",
                "mask_assessment",
                "decision",
                "notes",
            ):
                self.assertEqual(r[key], "")
            self.assertEqual(r["catalog_sha256"], "d" * 64)
        for value in classes.values():
            self.assertEqual(value["baseline"]["count"], 20)
            self.assertEqual(value["expanded"]["count"], 30)
            self.assertEqual(
                value["expanded"]["upstream_attributes"]["nucleus_shape"],
                {"round": 20, "other": 10},
            )

    def test_technical_flags_are_relative_not_expert_decisions(self):
        rows = specimens()[:30]
        reasons = priority_reasons(rows)
        self.assertIn("new_specimen", reasons[rows[-1]["id"]])
        self.assertIn("low_nucleus_fraction_in_class", reasons[rows[0]["id"]])
        self.assertEqual(describe(rows)["cell_pixels"]["median"], 1014.5)

    def test_review_requires_technical_pass_and_pending_status(self):
        for key, value in (
            ("pixel_mismatches", 1),
            ("expert_review", "accepted"),
            ("status", "rejected"),
        ):
            rows = copy.deepcopy(specimens())
            rows[0]["qa"][key] = value
            with self.assertRaisesRegex(ValueError, "unreviewed technically accepted"):
                prepare(rows, "d" * 64)
