"""Package the offline game from the audited MODEL-02 catalog."""

import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import shutil
from PIL import Image
from tools.build_catalog import CLASSES
from tools.build_models import file_sha256

ROOT = Path(__file__).resolve().parents[1]


def app_files(root):
    modules = json.loads(
        (root / "architecture/modules.json").read_text(encoding="utf-8")
    )["modules"]
    pending = ["index.html"]
    seen = set()
    while pending:
        path = pending.pop()
        if path in seen:
            continue
        seen.add(path)
        pending.extend(modules[path]["deps"])
    return sorted(seen - {"cell-catalog-data.js"})


def verify_files(source, sample):
    for key in ("photo", "mask", "sprite"):
        path = (source / sample[key]).resolve()
        if (
            not path.is_relative_to(source)
            or not path.is_file()
            or file_sha256(path) != sample[key + "_sha256"]
        ):
            raise ValueError("source file hash or path mismatch: " + key)
    return source / sample["sprite"]


def make_record(source, s):
    cell = s["cell_type"]
    if cell not in CLASSES or s["annotation"]["label"].strip().lower() != cell:
        raise ValueError("class mismatch")
    if s["qa"]["status"] != "technical_pass" or s["qa"]["pixel_mismatches"] != 0:
        raise ValueError("specimen not accepted")
    path = verify_files(source, s)
    with Image.open(path) as im:
        if (
            im.format != "PNG"
            or im.mode != "RGBA"
            or list(im.size) != s["sprite_size_px"]
        ):
            raise ValueError("sprite format or size mismatch")
        width, height = im.size
    return {
        "id": s["id"],
        "cellType": cell,
        "width": width,
        "height": height,
        "sha256": s["sprite_sha256"],
        "photoSha256": s["photo_sha256"],
        "maskSha256": s["mask_sha256"],
        "nucleusFraction": s["nucleus_area_fraction"],
        "sourcePhoto": s["photo"],
        "dataUrl": "data:image/png;base64,"
        + base64.b64encode(path.read_bytes()).decode("ascii"),
    }


def collect_records(source, data):
    if data["schema"] != 1 or data["kind"] != "cell-raster-catalog":
        raise ValueError("unknown source catalog")
    records = []
    seen_ids, seen_hashes = set(), set()
    for s in data["samples"]:
        if s["id"] in seen_ids or s["sprite_sha256"] in seen_hashes:
            raise ValueError("duplicate specimen")
        records.append(make_record(source, s))
        seen_ids.add(s["id"])
        seen_hashes.add(s["sprite_sha256"])
    counts = Counter(s["cellType"] for s in records)
    if (
        set(counts) != set(CLASSES)
        or len(set(counts.values())) != 1
        or not 1 <= next(iter(counts.values())) <= 100
    ):
        raise ValueError("balanced complete catalog required")
    return records, counts


def copy_app(root, output):
    for name in app_files(root):
        dest = output / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, dest)


def package(catalog_dir, output, root=ROOT):
    source = Path(catalog_dir).resolve()
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be empty")
    data = json.loads((source / "catalog.json").read_text(encoding="utf-8"))
    records, counts = collect_records(source, data)
    output.mkdir(parents=True, exist_ok=True)
    copy_app(root, output)
    payload = {
        "schema": 1,
        "samples": records,
        "sources": data["sources"],
        "sourceCatalogSha256": file_sha256(source / "catalog.json"),
        "expertReview": "pending",
    }
    (output / "cell-catalog-data.js").write_text(
        "globalThis.CELL_CATALOG = "
        + json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    shutil.copyfile(source / "ATTRIBUTION.txt", output / "ATTRIBUTION.txt")
    shutil.copyfile(source / "catalog.json", output / "SOURCE_CATALOG.json")
    (output / "README.txt").write_text(
        "CELL: extract all files to one directory and open index.html in Chromium or another modern browser. No server, internet or installation required. Five classes and seven educational roles. Generic lymphocyte photographs are not subtype-identified. Camera Auto follows the cell on narrow screens; select overview to navigate the whole field. SOURCE_CATALOG.json refers to the full MODEL-02 data artifact; source photos and masks are not duplicated in this game bundle. Expert morphology review pending. See ATTRIBUTION.txt.\n",
        encoding="utf-8",
    )
    return {
        "count": len(records),
        "classes": dict(counts),
        "data_bytes": (output / "cell-catalog-data.js").stat().st_size,
        "source_catalog_sha256": payload["sourceCatalogSha256"],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog")
    p.add_argument("output")
    a = p.parse_args()
    print(json.dumps(package(a.catalog, a.output), ensure_ascii=False))
