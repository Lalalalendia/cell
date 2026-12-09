import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from tests.test_catalog import entry, fixture
from tools.build_catalog import CLASSES, build_catalog
from tools.build_models import build_samples, file_sha256
from tools.control_catalog import prepare_control, validate_control
from tools.pack_game import package
from tools.pack_review import attach
from tools.review_catalog import generate
from tools.review_import import load_review


class ControlCandidateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "fixture.tar"
        self.attributes = self.root / "attributes.csv"
        rows = ["img_name,label,nucleus_shape"]
        with tarfile.open(self.archive, "w") as tar:
            for i, cell in enumerate(CLASSES):
                for j in range(4):
                    photo, mask = fixture((50 + 30 * i, 50 + 35 * j, 160))
                    name = f"{cell}_{j}"
                    rows.append(f"{name}.jpg,{cell},segmented")
                    entry(tar, photo, name + ".jpg", "JPEG")
                    entry(tar, mask, name + "_mask.png", "PNG")
        self.attributes.write_text("\n".join(rows), encoding="utf-8")
        build_samples(self.archive, self.attributes, self.root / "sample", limit=1)
        build_catalog(self.archive, self.attributes, self.root / "catalog", per_class=1)
        self.catalog = self.root / "catalog/catalog.json"
        self.sample = self.root / "sample/manifest.json"

    def read(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def write(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_control_is_balanced_reproducible_and_disjoint(self):
        before = self.catalog.read_bytes(), self.sample.read_bytes()
        excluded = (
            self.read(self.catalog)["samples"] + self.read(self.sample)["samples"]
        )
        with patch("tools.control_catalog.CONTROL_PER_CLASS", 1):
            self.assertEqual(
                prepare_control(self.archive, self.attributes, self.root), 5
            )
            first = (self.root / "control/catalog.json").read_bytes()
            rows = validate_control(self.root)
            self.assertEqual({row["cell_type"] for row in rows}, set(CLASSES))
            for key in ("id", "photo_sha256"):
                self.assertFalse(
                    {row[key] for row in rows} & {row[key] for row in excluded}
                )
            self.assertTrue(
                all(row["qa"]["expert_review"] == "pending" for row in rows)
            )
            with self.assertRaisesRegex(ValueError, "already exists"):
                prepare_control(self.archive, self.attributes, self.root)
            (self.root / "control").rename(self.root / "first")
            prepare_control(self.archive, self.attributes, self.root)
            self.assertEqual(first, (self.root / "control/catalog.json").read_bytes())
        self.assertEqual(before, (self.catalog.read_bytes(), self.sample.read_bytes()))

    def test_changed_provenance_overlap_and_approval_fail_closed(self):
        with patch("tools.control_catalog.CONTROL_PER_CLASS", 1):
            prepare_control(self.archive, self.attributes, self.root)
            path = self.root / "control/catalog.json"
            original = self.read(path)
            excluded = self.read(self.catalog)["samples"][0]
            for field in ("id", "photo_sha256"):
                data = self.read(path)
                data["samples"][0][field] = excluded[field]
                self.write(path, data)
                with self.assertRaisesRegex(ValueError, "overlap"):
                    validate_control(self.root)
                self.write(path, original)
            data = self.read(path)
            data["samples"][0]["qa"]["expert_review"] = "approved"
            self.write(path, data)
            with self.assertRaisesRegex(ValueError, "review or technical QA"):
                validate_control(self.root)
            self.write(path, original)
            data = self.read(self.catalog)
            data["review"] = "changed"
            self.write(self.catalog, data)
            with self.assertRaisesRegex(ValueError, "provenance"):
                validate_control(self.root)

    def test_insufficient_or_mismatched_source_never_publishes_candidates(self):
        with patch("tools.control_catalog.CONTROL_PER_CLASS", 10):
            with self.assertRaisesRegex(RuntimeError, "accepted"):
                prepare_control(self.archive, self.attributes, self.root)
        self.assertFalse((self.root / "control").exists())
        data = self.read(self.sample)
        data["archive_sha256"] = "0" * 64
        self.write(self.sample, data)
        with self.assertRaisesRegex(ValueError, "different source snapshots"):
            prepare_control(self.archive, self.attributes, self.root)
        self.assertFalse((self.root / "control").exists())

    def test_control_workbench_is_separate_and_pending(self):
        with patch("tools.control_catalog.CONTROL_PER_CLASS", 1):
            prepare_control(self.archive, self.attributes, self.root)
            source = self.root / "control"
            digest = file_sha256(source / "catalog.json")
            with self.assertRaisesRegex(ValueError, "explicit --control"):
                generate(source)
            with self.assertRaisesRegex(ValueError, "candidate provenance"):
                generate(self.root / "catalog", control=True)
            result = generate(source, control=True)
            self.assertEqual(result["total"], 5)
            self.assertEqual(result["expert_pending"], 5)
            self.assertEqual(result["expert_approved"], 0)
            self.assertEqual(result["baseline_preserved"], 0)
            self.assertEqual(result["control_candidates"], 5)
            self.assertEqual(attach(source)["count"], 5)
            script = (source / "review/data.js").read_text(encoding="utf-8")
            payload = json.loads(script.split(" = ", 1)[1].strip().rstrip(";"))
            self.assertEqual(payload["catalogSha256"], digest)
            self.assertTrue(all(row["cohort"] == "control" for row in payload["rows"]))
            self.assertTrue((source / "review/index.html").is_file())
            worksheet = source / "review/REVIEW.csv"
            rows = validate_control(self.root)
            results, _ = load_review(worksheet, rows, digest)
            self.assertEqual(set(results.values()), {"pending"})
            with self.assertRaises(ValueError):
                load_review(
                    worksheet,
                    self.read(self.catalog)["samples"],
                    file_sha256(self.catalog),
                )
            for review in (None, worksheet):
                with self.assertRaisesRegex(
                    ValueError, "must not be packaged as a game"
                ):
                    package(source, self.root / "game", review=review)
                self.assertFalse((self.root / "game").exists())
            self.assertEqual(file_sha256(source / "catalog.json"), digest)
