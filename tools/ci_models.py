"""Seal and revalidate the model outputs cached by the integration workflow."""

import argparse
from collections import Counter
import json
from pathlib import Path

from tools.build_models import file_sha256
from tools.catalog_profile import CATALOG_COUNT, PER_CLASS, require_baseline
from tools.control_catalog import CONTROL_PER_CLASS, validate_control

SOURCE = {
    "archive": "2a1730ce3a772e34bd1089b1aec44597e75b94ab0d26fbe697cb1189a9155090",
    "attributes": "5061872d1eaef209231895aac66a1af2a201019755ce9d64d9bcb80408f128cd",
}
CLASSES = {"neutrophil", "eosinophil", "basophil", "lymphocyte", "monocyte"}
SEAL = "inventory.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_samples(folder, samples):
    if len({s["id"] for s in samples}) != len(samples):
        raise ValueError("duplicate cached sample")
    for s in samples:
        for key in ("photo", "mask", "sprite"):
            path = (folder / s[key]).resolve()
            if (
                not path.is_relative_to(folder.resolve())
                or not path.is_file()
                or file_sha256(path) != s[key + "_sha256"]
            ):
                raise ValueError("cached sample hash or path mismatch: " + key)


def validate_prepared(root):
    sample = read_json(root / "sample/manifest.json")
    catalog = read_json(root / "catalog/catalog.json")
    quality = read_json(root / "catalog/quality.json")
    if (
        sample["archive_sha256"] != SOURCE["archive"]
        or sample["attributes_sha256"] != SOURCE["attributes"]
        or catalog["source_sha256"] != SOURCE
    ):
        raise ValueError("cached source snapshot mismatch")
    if len(sample["samples"]) != 3 or any(
        s["cell_type"] != "neutrophil" for s in sample["samples"]
    ):
        raise ValueError("expected three neutrophil samples")
    counts = Counter(s["cell_type"] for s in catalog["samples"])
    if counts != {k: PER_CLASS for k in CLASSES}:
        raise ValueError("expected balanced catalog samples")
    require_baseline(catalog["samples"])
    if quality["accepted"] != CATALOG_COUNT or quality["pixel_mismatches"] != 0:
        raise ValueError("cached quality report mismatch")
    verify_samples(root / "sample", sample["samples"])
    verify_samples(root / "catalog", catalog["samples"])
    verify_samples(root / "control", validate_control(root))


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("symlink in model cache")
        if path.is_file() and path != root / SEAL:
            result[path.relative_to(root).as_posix()] = file_sha256(path)
    return result


def seal(root):
    validate_prepared(root)
    files = inventory(root)
    (root / SEAL).write_text(
        json.dumps({"schema": 1, "files": files}, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    return len(files)


def verify(root):
    record = read_json(root / SEAL)
    if record != {"schema": 1, "files": inventory(root)}:
        raise ValueError("cached file inventory mismatch")
    validate_prepared(root)
    return len(record["files"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("mode", choices=("seal", "verify"))
    args = parser.parse_args()
    count = (seal if args.mode == "seal" else verify)(args.root)
    print(
        f"PROOF CI01-CACHE {args.mode}: {count} files verified; "
        f"3 + {CATALOG_COUNT} + {CONTROL_PER_CLASS * len(CLASSES)} specimens"
    )


if __name__ == "__main__":
    main()
