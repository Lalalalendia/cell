"""Attach the offline human review workbench to a copied, sealed catalog."""
import argparse
import csv
import json
from pathlib import Path
import re
import shutil

from tools.build_models import file_sha256
from tools.pack_game import ROOT, app_files, load_policy, check_limit, verify_files
from tools.review_catalog import FIELDS
from tools.review_import import load_review


def safe_path(value):
    return bool(re.fullmatch(r"[A-Za-z0-9_./-]+", value)) and all(
        part not in ("", ".", "..") for part in value.split("/")
    )


def attach(catalog_dir, root=ROOT):
    source = Path(catalog_dir).resolve()
    manifest = source / "catalog.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    digest = file_sha256(manifest)
    worksheet = source / "review/REVIEW.csv"
    results, _ = load_review(worksheet, data["samples"], digest)
    if any(status != "pending" for status in results.values()):
        raise ValueError("review workbench template must be pending")
    for sample in data["samples"]:
        verify_files(source, sample)
        if not all(safe_path(sample[key]) for key in ("photo", "mask", "sprite")):
            raise ValueError("unsupported review image path")
    with worksheet.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, strict=True))
    payload = {"schema": 1, "catalogSha256": digest, "fields": list(FIELDS), "rows": rows}
    script = "globalThis.CELL_REVIEW_DATA = " + json.dumps(payload, ensure_ascii=True, separators=(",", ":")) + ";\n"
    warnings = []
    check_limit("review metadata", len(script.encode("utf-8")), load_policy(root)["buildBudgets"]["manifestBytes"], warnings)
    for name in app_files(root, ("review/index.html",)):
        dest = source / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if name == "review/data.js":
            dest.write_text(script, encoding="utf-8")
        else:
            shutil.copyfile(root / name, dest)
    return {"count": len(rows), "manifest_bytes": len(script.encode("utf-8")), "warnings": warnings}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog", type=Path)
    result = attach(p.parse_args().catalog)
    print("PROOF ATLAS05-WORKBENCH " + json.dumps(result))
