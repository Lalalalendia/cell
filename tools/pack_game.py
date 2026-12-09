"""Package the offline game from the audited MODEL-02 catalog."""

import argparse
import re
from collections import Counter
import json
from pathlib import Path
import shutil
import tempfile
from PIL import Image
from tools.build_catalog import CLASSES
from tools.build_models import file_sha256
from tools.catalog_profile import compatible_history
from tools.review_import import import_review

ROOT = Path(__file__).resolve().parents[1]


def app_files(root, entrypoints=("index.html", "atlas.html", "reference.html")):
    modules = json.loads(
        (root / "architecture/modules.json").read_text(encoding="utf-8")
    )["modules"]
    pending = list(entrypoints)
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


def photo_record(source, sample):
    path = source / sample["photo"]
    with Image.open(path) as im:
        extension = {"JPEG": "jpg", "PNG": "png"}.get(im.format)
        width, height = im.size
        im.verify()
    if not extension or not (1 <= width <= 2048 and 1 <= height <= 2048):
        raise ValueError("unsupported source photograph")
    return {
        "photoPath": f"assets/photos/{sample['photo_sha256']}.{extension}",
        "photoBytes": path.stat().st_size,
        "photoWidth": width,
        "photoHeight": height,
    }


def make_record(source, s):
    cell = s["cell_type"]
    if cell not in CLASSES or s["annotation"]["label"].strip().lower() != cell:
        raise ValueError("class mismatch")
    if s["qa"]["status"] != "technical_pass" or s["qa"]["pixel_mismatches"] != 0:
        raise ValueError("specimen not accepted")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", s["id"]):
        raise ValueError("invalid specimen id")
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
        "spritePath": f"assets/models/{cell}/{s['sprite_sha256']}.png",
        "spriteBytes": path.stat().st_size,
        **photo_record(source, s),
    }


def collect_records(source, data):
    if data["schema"] != 1 or data["kind"] != "cell-raster-catalog":
        raise ValueError("unknown source catalog")
    records = []
    seen_ids, seen_hashes, seen_photos = set(), set(), set()
    for s in data["samples"]:
        if (
            s["id"] in seen_ids
            or s["sprite_sha256"] in seen_hashes
            or s["photo_sha256"] in seen_photos
        ):
            raise ValueError("duplicate specimen")
        records.append(make_record(source, s))
        seen_ids.add(s["id"])
        seen_hashes.add(s["sprite_sha256"])
        seen_photos.add(s["photo_sha256"])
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


def load_policy(root):
    return json.loads((root / "architecture/policy.json").read_text(encoding="utf-8"))


def check_limit(label, size, bounds, warnings):
    if size > bounds[1]:
        raise ValueError(f"{label}: {size} bytes exceeds hard limit {bounds[1]}")
    if size > bounds[0]:
        warnings.append(f"{label}: {size} bytes exceeds warning {bounds[0]}")


def model_budgets(records, policy, warnings):
    groups = Counter()
    for record in records:
        for prefix in ("sprite", "photo"):
            size = record[prefix + "Bytes"]
            check_limit(record[prefix + "Path"], size, policy["textureBytes"], warnings)
            groups[record["cellType"]] += size
    for cell, size in groups.items():
        check_limit(
            "model pack " + cell,
            size,
            policy["buildBudgets"]["assetPackBytes"],
            warnings,
        )
    return dict(groups)


def copy_models(source, output, data, records):
    for sample, record in zip(data["samples"], records, strict=True):
        for prefix, digest in (("sprite", "sha256"), ("photo", "photoSha256")):
            dest = output / record[prefix + "Path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / sample[prefix], dest)
            if (
                file_sha256(dest) != record[digest]
                or dest.stat().st_size != record[prefix + "Bytes"]
            ):
                raise ValueError("packaged image hash or size mismatch")


def write_bundle(source, output, root, data, records, receipt=None):
    copy_app(root, output)
    copy_models(source, output, data, records)
    payload = {
        "schema": 2,
        "samples": records,
        "sources": data["sources"],
        "sourceCatalogSha256": file_sha256(source / "catalog.json"),
        "expertReview": "pending",
    }
    if receipt is not None:
        payload["expertReview"] = "imported"
        payload["reviewSha256"] = receipt["review_csv_sha256"]
        payload["historyCatalogSha256"] = receipt["history_catalog_sha256"]
        (output / "REVIEW_RECEIPT.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        previous = compatible_history(data["samples"], payload["sourceCatalogSha256"])
        if previous:
            payload["compatibleHistoryCatalog"] = previous
    (output / "cell-catalog-data.js").write_text(
        "globalThis.CELL_CATALOG = "
        + json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )
    shutil.copyfile(source / "ATTRIBUTION.txt", output / "ATTRIBUTION.txt")
    shutil.copyfile(source / "catalog.json", output / "SOURCE_CATALOG.json")
    (output / "README.txt").write_text(
        "CELL: extract all files to one directory and open index.html in Chromium or another modern browser. No server, internet or installation required. Keep assets/models with the game. Images are loaded from local PNG files only as selected. Five classes and seven educational roles. Generic lymphocyte photographs are not subtype-identified. Camera Auto follows the cell on narrow screens; select overview to navigate the whole field. SOURCE_CATALOG.json refers to the full model catalog artifact; the atlas uses the original source photos, and masks remain in the full model artifact. Open atlas.html for identification exercises and reference.html for the class reference. See ATTRIBUTION.txt.\n"
        + (
            "Experimental catalog: morphology review pending.\n"
            if receipt is None
            else "Review-filtered bundle: imported human declarations, not independently authenticated. Only selected accepted specimens are packaged; SOURCE_CATALOG.json is the complete provenance manifest. REVIEW_RECEIPT.json lists selection and exclusions. Not for diagnosis.\n"
        ),
        encoding="utf-8",
    )
    return payload["sourceCatalogSha256"]


def bundle_budgets(output, root, policy, model_groups, records, warnings):
    bounds = policy["buildBudgets"]
    manifest_sizes = {
        name: (output / name).stat().st_size
        for name in (
            "cell-catalog-data.js",
            "SOURCE_CATALOG.json",
            "REVIEW_RECEIPT.json",
        )
        if (output / name).is_file()
    }
    for name, size in manifest_sizes.items():
        check_limit(name, size, bounds["manifestBytes"], warnings)
    # The complete distributed starter directory, not just HTTP transfers.
    total = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
    check_limit("complete starter bundle", total, bounds["startupBytes"], warnings)
    texture_bytes = sum(r["spriteBytes"] for r in records)
    photo_bytes = sum(r["photoBytes"] for r in records)
    initial_code_bytes = sum(
        (output / name).stat().st_size for name in app_files(root, ("index.html",))
    )
    first = next(r for r in records if r["cellType"] == "neutrophil")
    return {
        "runtime_manifest_bytes": manifest_sizes["cell-catalog-data.js"],
        "source_manifest_bytes": manifest_sizes["SOURCE_CATALOG.json"],
        "texture_bytes": texture_bytes,
        "photo_bytes": photo_bytes,
        "largest_photo_bytes": max(r["photoBytes"] for r in records),
        "largest_texture_bytes": max(r["spriteBytes"] for r in records),
        "model_pack_bytes": model_groups,
        "starter_bundle_bytes": total,
        "initial_runtime_bytes": initial_code_bytes
        + manifest_sizes["cell-catalog-data.js"]
        + first["spriteBytes"],
        "warnings": warnings,
    }


def package(catalog_dir, output, root=ROOT, review=None):
    source = Path(catalog_dir).resolve()
    output = Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be empty")
    data = json.loads((source / "catalog.json").read_text(encoding="utf-8"))
    if "control_provenance" in data:
        raise ValueError("control candidates must not be packaged as a game")
    records, counts = collect_records(source, data)
    receipt = None
    if review is not None:
        samples, receipt = import_review(
            review, data["samples"], file_sha256(source / "catalog.json")
        )
        selected = set(receipt["selected_ids"])
        records = [r for r in records if r["id"] in selected]
        counts = Counter(r["cellType"] for r in records)
        data = {**data, "samples": samples}
    policy = load_policy(root)
    warnings = []
    groups = model_budgets(records, policy, warnings)
    output.parent.mkdir(parents=True, exist_ok=True)
    # Failed validation never leaves a partially accepted destination.
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        stage.mkdir()
        source_hash = write_bundle(source, stage, root, data, records, receipt)
        budgets = bundle_budgets(stage, root, policy, groups, records, warnings)
        if output.exists():
            output.rmdir()
        stage.rename(output)
    return {
        "count": len(records),
        "classes": dict(counts),
        "data_bytes": budgets["runtime_manifest_bytes"],
        "source_catalog_sha256": source_hash,
        "review_mode": "experimental" if receipt is None else "imported_review",
        **({"review_receipt": receipt} if receipt is not None else {}),
        **budgets,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog")
    p.add_argument("output")
    p.add_argument(
        "--review",
        type=Path,
        help="Build a separate balanced bundle from completed review CSV",
    )
    a = p.parse_args()
    print(json.dumps(package(a.catalog, a.output, review=a.review), ensure_ascii=False))
