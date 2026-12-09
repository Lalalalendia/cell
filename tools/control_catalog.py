"""Prepare unseen-source candidates beside, never inside, the game catalog."""

import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile

from tools.build_catalog import CLASSES, build_catalog
from tools.build_models import file_sha256

CONTROL_PER_CLASS = 10
PURPOSE = "same-source-control-candidates-v1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def exclusion_context(root):
    sample_path = root / "sample/manifest.json"
    catalog_path = root / "catalog/catalog.json"
    sample, catalog = read_json(sample_path), read_json(catalog_path)
    source = catalog["source_sha256"]
    if source != {
        "archive": sample["archive_sha256"],
        "attributes": sample["attributes_sha256"],
    }:
        raise ValueError("control exclusions use different source snapshots")
    excluded = sample["samples"] + catalog["samples"]
    if not sample["samples"] or not catalog["samples"]:
        raise ValueError("control exclusion manifests must be nonempty")
    provenance = {
        "purpose": PURPOSE,
        "training_manifest_sha256": file_sha256(catalog_path),
        "simulation_manifest_sha256": file_sha256(sample_path),
        "excluded_unique_ids": len({row["id"] for row in excluded}),
        "excluded_unique_photos": len({row["photo_sha256"] for row in excluded}),
        "expert_review": "pending",
    }
    return excluded, source, provenance


def check_rows(rows, excluded):
    counts = Counter(row["cell_type"] for row in rows)
    if counts != {key: CONTROL_PER_CLASS for key in CLASSES}:
        raise ValueError("control candidate class balance mismatch")
    for key in ("id", "photo_sha256"):
        values = {row[key] for row in rows}
        if len(values) != len(rows) or values.intersection(
            row[key] for row in excluded
        ):
            raise ValueError("control candidate overlap or duplicate: " + key)
    if any(
        row["qa"]["expert_review"] != "pending"
        or row["qa"]["status"] != "technical_pass"
        or row["qa"]["pixel_mismatches"] != 0
        for row in rows
    ):
        raise ValueError("control candidate review or technical QA mismatch")


def validate_control(root, folder=None):
    excluded, source, provenance = exclusion_context(root)
    folder = folder if folder is not None else root / "control"
    data = read_json(folder / "catalog.json")
    quality = read_json(folder / "quality.json")
    if (
        data["source_sha256"] != source
        or data.get("control_provenance") != provenance
        or data["kind"] != "cell-raster-catalog"
        or data["schema"] != 1
        or data["review"] != "experimental; expert morphology review pending"
    ):
        raise ValueError("control candidate provenance mismatch")
    rows = data["samples"]
    check_rows(rows, excluded)
    if (
        quality["accepted"] != len(rows)
        or quality["pixel_mismatches"] != 0
        or quality["expert_review"] != "pending"
    ):
        raise ValueError("control candidate quality report mismatch")
    return rows


def prepare_control(archive, attributes, root):
    root = Path(root)
    dest = root / "control"
    if dest.exists():
        raise ValueError("control output already exists")
    excluded, _, provenance = exclusion_context(root)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp) / "control"
        build_catalog(archive, attributes, stage, CONTROL_PER_CLASS, excluded=excluded)
        manifest = stage / "catalog.json"
        data = read_json(manifest)
        data["control_provenance"] = provenance
        manifest.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        rows = validate_control(root, stage)
        (stage / "CONTROL_SCOPE.txt").write_text(
            "New specimens from the same WBCAtt+ snapshot, excluded by exact ID and photo SHA-256. "
            "No patient-level or near-duplicate independence established. "
            "Technical QA only; all human review pending. Not included in the game. Not for diagnosis.\n",
            encoding="utf-8",
        )
        stage.rename(dest)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("attributes")
    parser.add_argument("root")
    args = parser.parse_args()
    count = prepare_control(args.archive, args.attributes, args.root)
    print(
        f"PROOF MODEL05-CANDIDATES {count}; separate same-source candidates; expert pending"
    )


if __name__ == "__main__":
    main()
