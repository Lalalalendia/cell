"""Synthetic fixtures only. These declarations are NOT expert judgments of real cells."""

import csv
import json
from pathlib import Path
import tempfile
import unittest

from tests import test_pack_game
from tools.build_models import file_sha256
from tools.pack_game import package
from tools.review_catalog import FIELDS
from tools.review_import import load_review


def fixture(root):
    source = test_pack_game.PackTests().fixture(root, per_class=4)
    data = json.loads((source / "catalog.json").read_text(encoding="utf-8"))
    digest = file_sha256(source / "catalog.json")
    rows = []
    for sample in data["samples"]:
        row = dict.fromkeys(FIELDS, "")
        row.update(
            {
                key: sample[key]
                for key in (
                    "id",
                    "photo",
                    "mask",
                    "sprite",
                    "photo_sha256",
                    "mask_sha256",
                    "sprite_sha256",
                )
            }
        )
        row.update(
            catalog_sha256=digest,
            dataset_class=sample["cell_type"],
            technical_status="technical_pass",
            expert_status="pending",
        )
        index = int(row["id"].rsplit("_", 1)[1])
        if index <= 2 or (index == 3 and row["dataset_class"] == "basophil"):
            row.update(
                expert_status="reviewed",
                reviewer="SYNTHETIC TEST ONLY",
                label_assessment="agree",
                mask_assessment="adequate",
                decision="accept",
            )
        elif index == 3:
            row.update(
                expert_status="reviewed",
                reviewer="SYNTHETIC TEST ONLY",
                label_assessment="disagree",
                mask_assessment="adequate",
                decision="reject",
                notes="test rejection",
            )
        rows.append(row)
    return source, data, rows


def write_csv(path, rows):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def payload(folder):
    return json.loads(
        (folder / "cell-catalog-data.js")
        .read_text(encoding="utf-8")
        .split(" = ", 1)[1]
        .strip()
        .rstrip(";")
    )


class ReviewImportTests(unittest.TestCase):
    def test_import_balances_and_excludes_without_changing_original(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = fixture(root)
            digest = file_sha256(source / "catalog.json")
            review = write_csv(root / "review.csv", rows)
            out = root / "reviewed"
            result = package(source, out, review=review)
            receipt = result["review_receipt"]
            self.assertEqual(result["count"], 10)
            self.assertEqual(receipt["accepted"], 11)
            self.assertEqual(receipt["pending"], 5)
            self.assertEqual(receipt["rejected"], 4)
            self.assertEqual(receipt["accepted_withheld_for_balance"], 1)
            runtime = payload(out)
            self.assertEqual(runtime["expertReview"], "imported")
            self.assertEqual(runtime["reviewSha256"], file_sha256(review))
            self.assertEqual(runtime["sourceCatalogSha256"], digest)
            self.assertNotEqual(runtime["historyCatalogSha256"], digest)
            self.assertNotIn("compatibleHistoryCatalog", runtime)
            self.assertEqual(
                [s["id"] for s in runtime["samples"]], receipt["selected_ids"]
            )
            self.assertTrue(
                all(s["id"].endswith(("_1", "_2")) for s in runtime["samples"])
            )
            self.assertEqual(len(list((out / "assets/photos").glob("*"))), 10)
            self.assertEqual(len(list((out / "assets/models").rglob("*.png"))), 10)
            self.assertEqual(file_sha256(out / "SOURCE_CATALOG.json"), digest)
            self.assertEqual(file_sha256(source / "catalog.json"), digest)
            self.assertNotIn(
                "SYNTHETIC TEST ONLY", (out / "REVIEW_RECEIPT.json").read_text()
            )
            self.assertEqual(
                json.loads((out / "REVIEW_RECEIPT.json").read_text()), receipt
            )
            self.assertEqual(package(source, root / "experimental")["count"], 20)
            self.assertEqual(payload(root / "experimental")["expertReview"], "pending")
            self.assertNotIn("historyCatalogSha256", payload(root / "experimental"))

    def test_missing_duplicate_unknown_and_wrong_identity_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = fixture(root)
            digest = file_sha256(source / "catalog.json")
            variants = [
                rows[:-1],
                rows + [rows[0]],
                [{**rows[0], "id": "unknown"}, *rows[1:]],
            ]
            for field in (
                "catalog_sha256",
                "dataset_class",
                "photo",
                "mask",
                "sprite",
                "photo_sha256",
                "mask_sha256",
                "sprite_sha256",
                "technical_status",
            ):
                variants.append([{**rows[0], field: "changed"}, *rows[1:]])
            for variant in variants:
                path = write_csv(root / "review.csv", variant)
                with self.assertRaises(ValueError):
                    load_review(path, data["samples"], digest)

    def test_contradictions_and_missing_reviewer_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = fixture(root)
            digest = file_sha256(source / "catalog.json")
            for changes in (
                {"expert_status": "pending"},
                {"reviewer": ""},
                {"mask_assessment": "needs_correction"},
                {"label_assessment": "disagree"},
                {"decision": "reject"},
                {"decision": "uncertain"},
                {"expert_status": "accepted"},
            ):
                path = write_csv(
                    root / "review.csv", [{**rows[0], **changes}, *rows[1:]]
                )
                with self.assertRaises(ValueError):
                    load_review(path, data["samples"], digest)

    def test_pending_template_and_missing_class_never_publish_bundle(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, _, rows = fixture(root)
            for row in rows:
                if row["dataset_class"] == "monocyte":
                    row.update(
                        expert_status="pending",
                        reviewer="",
                        label_assessment="",
                        mask_assessment="",
                        decision="",
                        notes="",
                    )
            review = write_csv(root / "review.csv", rows)
            with self.assertRaisesRegex(ValueError, "all five classes"):
                package(source, root / "out", review=review)
            self.assertFalse((root / "out").exists())

    def test_uncertain_not_accepted_and_history_changes_only_with_subset(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, _, rows = fixture(root)
            review = write_csv(root / "review.csv", rows)
            first = package(source, root / "first", review=review)["review_receipt"]
            rows[0]["notes"] = "extra annotation"
            write_csv(review, rows)
            second = package(source, root / "second", review=review)["review_receipt"]
            self.assertNotEqual(first["review_csv_sha256"], second["review_csv_sha256"])
            self.assertEqual(
                first["history_catalog_sha256"], second["history_catalog_sha256"]
            )
            rows[0].update(
                decision="uncertain", label_assessment="uncertain", notes="needs review"
            )
            write_csv(review, rows)
            third = package(source, root / "third", review=review)["review_receipt"]
            self.assertEqual(third["uncertain"], 1)
            self.assertEqual(third["selected_count"], 5)
            self.assertNotIn(rows[0]["id"], third["selected_ids"])
            self.assertNotEqual(
                first["history_catalog_sha256"], third["history_catalog_sha256"]
            )

    def test_mutated_source_even_if_excluded_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source, data, rows = fixture(root)
            review = write_csv(root / "review.csv", rows)
            (source / data["samples"][-1]["mask"]).write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "source file hash"):
                package(source, root / "out", review=review)
            self.assertFalse((root / "out").exists())
