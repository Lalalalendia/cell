"""Build real-cell raster sprites from WBCAtt+ v1 images and indexed masks.

No model inference, SVG conversion, resizing, or recoloring.
Input masks: 0 background, 1 cytoplasm, 2 nucleus, 3 platelets,
4 erythrocytes, 5 vacuoles (upstream visualization notebook).
"""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
from PIL import Image, ImageChops

KEEP = {1, 2, 5}
SOURCE_PHOTOS = "https://doi.org/10.17632/snkd93bnjr.1"
SOURCE_MASKS = "https://doi.org/10.57967/hf/8143"
ARCHIVE_URL = "https://huggingface.co/datasets/apple2373/wbcattplus/resolve/main/pbcseg_final_v1.tar"
ATTRIBUTES_URL = "https://raw.githubusercontent.com/apple2373/wbcattplus/main/dataset_txt/pbc_attr_v1_ccrop_all.csv"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_sprite(photo, labels, padding=4):
    if labels.mode not in ("L", "P"):
        raise ValueError("Expected indexed or grayscale integer class mask")
    if photo.size != labels.size:
        raise ValueError("Photo and mask must have identical dimensions")
    if padding < 0:
        raise ValueError("Negative padding")
    # Converting a P-mode image to L would replace class IDs with palette luminance.
    indices = Image.frombytes("L", labels.size, labels.tobytes())
    ids = set(indices.getdata())
    if not ids.issubset(set(range(6))):
        raise ValueError(f"Unknown mask labels: {sorted(ids)}")
    if not {1, 2}.issubset(ids):
        raise ValueError("Missing nucleus or cytoplasm")
    alpha = indices.point([255 if n in KEEP else 0 for n in range(256)])
    box = alpha.getbbox()
    if not box:
        raise ValueError("Empty cell mask")
    # Keep original RGB values and explicitly clear everything outside the cell.
    full = Image.new("RGBA", photo.size)
    full.paste(photo.convert("RGBA"), (0, 0), alpha)
    cropped = full.crop(box)
    sprite = Image.new(
        "RGBA", (cropped.width + 2 * padding, cropped.height + 2 * padding)
    )
    sprite.paste(cropped, (padding, padding))
    nucleus = sum(v == 2 for v in indices.getdata())
    area = sum(v in KEEP for v in indices.getdata())
    assert sprite.getchannel("A").histogram()[255] == area
    return sprite, {
        "crop_xyxy": list(box),
        "cell_pixels": area,
        "nucleus_pixels": nucleus,
        "nucleus_area_fraction": nucleus / area,
        "sprite_size_px": list(sprite.size),
        "source_size_px": list(photo.size),
    }


def read_member(tar, member):
    if not member.isfile() or not 0 < member.size <= 16 * 1024 * 1024:
        raise ValueError("Unexpected archive member type or size")
    with tar.extractfile(member) as handle:
        return handle.read()


def build_samples(archive, attributes, output, limit=3):
    if not 1 <= limit <= 100:
        raise ValueError("limit must be 1..100")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with open(attributes, encoding="utf-8-sig", newline="") as handle:
        rows = [
            r
            for r in csv.DictReader(handle)
            if r["label"].strip().lower() == "neutrophil"
        ]
    # Prefer segmented neutrophils, retaining the exact annotation in the manifest.
    rows.sort(
        key=lambda r: (
            not r.get("nucleus_shape", "").lower().startswith("segmented"),
            r["img_name"],
        )
    )
    samples = []
    with tarfile.open(archive, "r:*") as tar:
        members = {}
        for member in tar.getmembers():
            if not member.isfile():
                continue
            name = PurePosixPath(member.name).name
            if name in members:
                raise ValueError(f"Duplicate archive basename: {name}")
            members[name] = member
        for row in rows:
            name = row["img_name"]
            if Path(name).name != name or not name.lower().endswith(".jpg"):
                continue
            stem = Path(name).stem
            mask_name = stem + "_mask.png"
            if name not in members or mask_name not in members:
                continue
            photo_bytes = read_member(tar, members[name])
            mask_bytes = read_member(tar, members[mask_name])
            with (
                Image.open(io.BytesIO(photo_bytes)) as photo,
                Image.open(io.BytesIO(mask_bytes)) as mask,
            ):
                sprite, meta = build_sprite(photo, mask)
            sprite_path = output / (stem + "_sprite.png")
            sprite.save(sprite_path)
            (output / name).write_bytes(photo_bytes)
            (output / mask_name).write_bytes(mask_bytes)
            samples.append(
                {
                    "id": stem,
                    "cell_type": "neutrophil",
                    "photo": name,
                    "mask": mask_name,
                    "sprite": sprite_path.name,
                    "photo_sha256": sha256(photo_bytes),
                    "mask_sha256": sha256(mask_bytes),
                    "sprite_sha256": file_sha256(sprite_path),
                    "annotation": row,
                    **meta,
                }
            )
            if len(samples) >= limit:
                break
    if len(samples) != limit:
        raise RuntimeError(f"Expected {limit} matched pairs, got {len(samples)}")
    manifest = {
        "schema": 1,
        "source_photos": SOURCE_PHOTOS,
        "source_masks": SOURCE_MASKS,
        "archive_sha256": file_sha256(archive),
        "attributes_sha256": file_sha256(attributes),
        "sources": {"archive": ARCHIVE_URL, "attributes": ATTRIBUTES_URL},
        "licenses": {
            "photos": "CC BY 4.0",
            "mask_dataset": "MIT (Hugging Face metadata)",
        },
        "processing": "WBCAtt+ classes 1, 2, 5; binary alpha; tight crop plus 4 px padding; no resampling",
        "review": "experimental; expert morphology review pending",
        "samples": samples,
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (output / "ATTRIBUTION.txt").write_text(
        "Photographs: Andrea Acevedo, Anna Merino, Santiago Alferez, Angel Molina, Laura Boldu, Jose Rodellar. "
        "A dataset for microscopic peripheral blood cell images (2020). "
        "https://doi.org/10.17632/snkd93bnjr.1. CC BY 4.0: https://creativecommons.org/licenses/by/4.0/\n"
        "Masks and annotations: Satoshi Tsutsui, Winnie Pang, Shuting He, Bihan Wen. WBCAtt+ (2026). "
        "https://doi.org/10.57967/hf/8143. https://github.com/apple2373/wbcattplus. "
        "Dataset tagged MIT on Hugging Face; preserve this attribution.\n"
        "Modifications: masked background removal and transparent crop. Original images and masks retained for comparison.\n",
        encoding="utf-8",
    )
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("attributes")
    parser.add_argument("output")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()
    result = build_samples(args.archive, args.attributes, args.output, args.limit)
    print(
        json.dumps(
            {"count": len(result["samples"]), "samples": result["samples"]},
            ensure_ascii=False,
        )
    )
