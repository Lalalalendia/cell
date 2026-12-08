"""Synthetic-only review fixtures; no real cell is given a test verdict."""

import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from tests.test_review_import import fixture, write_csv
from tools.build_models import file_sha256
from tools.pack_game import package
from tools.pack_review import attach, COLORS


def pending_fixture(root):
    source, data, rows = fixture(root)
    for i, sample in enumerate(data["samples"]):
        mask = Image.new("L", (12, 12), 0)
        mask.putpixel((1, 1), 1)
        mask.putpixel((2, 2), 2)
        mask.putpixel((3, 3), 3 + i % 3)
        mask.save(source / sample["mask"])
        sample["mask_sha256"] = file_sha256(source / sample["mask"])
    manifest = source / "catalog.json"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    digest = file_sha256(manifest)
    for i, (row, sample) in enumerate(zip(rows, data["samples"], strict=True)):
        row.update(
            catalog_sha256=digest,
            mask_sha256=sample["mask_sha256"],
            expert_status="pending",
            reviewer="",
            label_assessment="",
            mask_assessment="",
            decision="",
            notes="",
            priority_reasons="new_specimen" if i % 4 == 0 else "",
        )
    review = source / "review"
    review.mkdir()
    write_csv(review / "REVIEW.csv", rows)
    (review / "REVIEW_README.txt").write_text("SYNTHETIC TEST ONLY")
    return source, data, rows


class WorkbenchTests(unittest.TestCase):
    def test_attachment_preserves_catalog_and_mask_indices(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = pending_fixture(root)
            digest = file_sha256(source / "catalog.json")
            result = attach(source)
            self.assertEqual(result["count"], 20)
            self.assertEqual(result["warnings"], [])
            script = (source / "review/data.js").read_text(encoding="utf-8")
            payload = json.loads(script.split(" = ", 1)[1].strip().rstrip(";"))
            self.assertEqual(payload["rows"], rows)
            self.assertEqual(payload["catalogSha256"], digest)
            self.assertEqual(file_sha256(source / "catalog.json"), digest)
            for s in data["samples"]:
                original = source / s["mask"]
                preview = source / "review/masks" / (s["mask_sha256"] + ".png")
                self.assertEqual(file_sha256(original), s["mask_sha256"])
                with Image.open(original) as a, Image.open(preview) as b:
                    self.assertEqual(a.size, b.size)
                    self.assertEqual(a.tobytes(), b.tobytes())
                    self.assertEqual(
                        b.getpalette()[:18], [v for c in COLORS for v in c]
                    )
            for name in ("index.html", "page.js", "records.js", "csv.js", "style.css"):
                self.assertTrue((source / "review" / name).is_file())
            package(source, root / "game")
            self.assertFalse((root / "game/review").exists())

    def test_attachment_refuses_tampered_mask_or_preaccepted_template(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = pending_fixture(root)
            rows[0].update(
                expert_status="reviewed",
                reviewer="SYNTHETIC TEST ONLY",
                label_assessment="agree",
                mask_assessment="adequate",
                decision="accept",
            )
            write_csv(source / "review/REVIEW.csv", rows)
            with self.assertRaisesRegex(ValueError, "must be pending"):
                attach(source)
            rows[0].update(
                expert_status="pending",
                reviewer="",
                label_assessment="",
                mask_assessment="",
                decision="",
            )
            write_csv(source / "review/REVIEW.csv", rows)
            (source / data["samples"][0]["mask"]).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "source file hash"):
                attach(source)
            self.assertFalse((source / "review/index.html").exists())
