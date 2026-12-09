"""MODEL-02: deterministic balanced catalog; exact pixel and mask audit.

Uses only existing upstream labels; technical acceptance is not morphology review.
Run as python -m tools.build_catalog ARCHIVE CSV OUTPUT --per-class 20.
"""

import argparse
from collections import Counter, deque
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile

from PIL import Image, ImageChops, ImageDraw, ImageFont
from tools.build_models import (
    KEEP,
    SOURCE_PHOTOS,
    SOURCE_MASKS,
    ARCHIVE_URL,
    ATTRIBUTES_URL,
    build_sprite,
    file_sha256,
    read_member,
    sha256,
)

CLASSES = {
    "neutrophil": "Нейтрофил",
    "eosinophil": "Эозинофил",
    "basophil": "Базофил",
    "lymphocyte": "Лимфоцит",
    "monocyte": "Моноцит",
}
PADDING = 4
POLICY = {
    "min_cell_pixels": 256,
    "min_nucleus_fraction": 0.01,
    "max_nucleus_fraction": 0.99,
    "min_largest_component_fraction": 0.95,
    "reject_border_contact": True,
    "padding": PADDING,
    "selection": "ascending SHA256 of CELL-MODEL-02:source filename within each class",
}
ATTRIBUTION = (
    "Photographs: Andrea Acevedo, Anna Merino, Santiago Alferez, Angel Molina, "
    "Laura Boldu, Jose Rodellar. A dataset for microscopic peripheral blood cell "
    "images (2020). https://doi.org/10.17632/snkd93bnjr.1. "
    "CC BY 4.0: https://creativecommons.org/licenses/by/4.0/\n"
    "Masks/annotations: WBCAtt+ (2026), https://github.com/apple2373/wbcattplus; "
    "https://doi.org/10.57967/hf/8143; dataset tagged MIT on Hugging Face. "
    "Upstream license and attribution apply to their respective components.\n"
    "Modification: background masked out, cropped, padded. No RGB change or resampling.\n"
)


class Rejected(ValueError):
    """Technical candidate rejection, not a medical assessment."""


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def mask_values(mask):
    return Image.frombytes("L", mask.size, mask.tobytes())


def largest_component(mask):
    """8-connected foreground; nucleus lobes are NOT required to be connected."""
    w, h = mask.size
    points = {i for i, p in enumerate(mask.getdata()) if p in KEEP}
    total = len(points)
    largest = 0
    while points:
        q = deque([points.pop()])
        count = 0
        while q:
            i = q.popleft()
            count += 1
            x, y = i % w, i // w
            for yy in range(max(0, y - 1), min(h, y + 2)):
                for xx in range(max(0, x - 1), min(w, x + 2)):
                    j = yy * w + xx
                    if j in points:
                        points.remove(j)
                        q.append(j)
        largest = max(largest, count)
    return largest / total if total else 0.0


def audit(photo, mask, sprite, meta):
    require(mask.mode in ("L", "P") and photo.size == mask.size, "invalid_mask_shape")
    labels = mask_values(mask)
    classes = Counter(labels.getdata())
    require(set(classes) <= set(range(6)), "unknown_labels")
    area = sum(classes[k] for k in KEEP)
    nucleus = classes[2]
    require(area >= POLICY["min_cell_pixels"], "small_foreground")
    require(classes[1] > 0 and nucleus > 0, "missing_structure")
    fraction = nucleus / area
    require(
        POLICY["min_nucleus_fraction"] <= fraction <= POLICY["max_nucleus_fraction"],
        "nucleus_fraction_outside_technical_bounds",
    )
    alpha = labels.point([255 if k in KEEP else 0 for k in range(256)])
    l, t, r, b = alpha.getbbox()
    w, h = photo.size
    require(l > 0 and t > 0 and r < w and b < h, "foreground_touches_border")
    connected = largest_component(labels)
    require(
        connected >= POLICY["min_largest_component_fraction"], "fragmented_foreground"
    )
    require(
        meta["crop_xyxy"] == [l, t, r, b]
        and meta["cell_pixels"] == area
        and meta["nucleus_pixels"] == nucleus,
        "metadata_mismatch",
    )
    require(
        sprite.mode == "RGBA"
        and sprite.size == (r - l + 2 * PADDING, b - t + 2 * PADDING),
        "sprite_shape_mismatch",
    )
    # Independent reference, checking every pixel including transparent padding.
    rgb = photo.convert("RGB").crop((l, t, r, b))
    a = alpha.crop((l, t, r, b))
    expected = Image.new("RGBA", sprite.size)
    ref = Image.new("RGBA", rgb.size)
    ref.putdata(
        [(*p, 255) if m else (0, 0, 0, 0) for p, m in zip(rgb.getdata(), a.getdata())]
    )
    expected.paste(ref, (PADDING, PADDING))
    diff = ImageChops.difference(sprite, expected)
    require(all(band.getbbox() is None for band in diff.split()), "rgba_pixel_mismatch")
    return {
        "pixel_mismatches": 0,
        "verified_foreground_pixels": area,
        "verified_rgba_pixels": sprite.width * sprite.height,
        "largest_component_fraction": connected,
        "border_contact": False,
        "mask_counts": {str(k): classes[k] for k in range(6)},
        "status": "technical_pass",
        "expert_review": "pending",
    }


def make_sheets(output, samples):
    dest = output / "review"
    dest.mkdir()
    font = ImageFont.load_default(size=14)
    for cell_type in CLASSES:
        group = [s for s in samples if s["cell_type"] == cell_type]
        cols, tw, th = 4, 288, 164
        sheet = Image.new(
            "RGB", (cols * tw, 44 + ((len(group) + cols - 1) // cols) * th), "#f3f5f7"
        )
        draw = ImageDraw.Draw(sheet)
        draw.text(
            (10, 10),
            f"{cell_type.upper()} | {len(group)} real specimens | photo / mask / sprite | technical review",
            fill="#26313b",
            font=font,
        )
        for i, s in enumerate(group):
            x, y = (i % cols) * tw, (i // cols) * th + 44
            draw.rectangle(
                (x + 4, y + 3, x + tw - 4, y + th - 4), fill="white", outline="#d4d9dd"
            )
            draw.text((x + 9, y + 8), s["id"], fill="#26313b", font=font)
            photo = Image.open(output / s["photo"]).convert("RGB")
            mask = mask_values(Image.open(output / s["mask"]))
            colors = [
                (30, 40, 48),
                (241, 159, 61),
                (51, 204, 238),
                (240, 120, 240),
                (255, 0, 124),
                (61, 245, 61),
            ]
            colored = Image.new("RGB", mask.size)
            colored.putdata([colors[k] for k in mask.getdata()])
            sprite = Image.open(output / s["sprite"]).convert("RGBA")
            for j, image in enumerate((photo, colored, sprite)):
                image.thumbnail((84, 94), Image.Resampling.LANCZOS)
                tile = Image.new("RGB", (84, 94), "#29393d" if j == 2 else "#eeeeee")
                at = ((84 - image.width) // 2, (94 - image.height) // 2)
                if image.mode == "RGBA":
                    tile.paste(image, at, image)
                else:
                    tile.paste(image, at)
                sheet.paste(tile, (x + 9 + j * 90, y + 27))
            draw.text(
                (x + 9, y + 126),
                "photo          mask          sprite",
                fill="#26313b",
                font=font,
            )
            draw.text(
                (x + 9, y + 143),
                f"Nucleus/cell: {s['nucleus_area_fraction']:.2f} | {s['cell_pixels']} px",
                fill="#505b65",
                font=font,
            )
        sheet.save(dest / (cell_type + ".png"))


def archive_members(tar):
    members = {}
    for m in tar.getmembers():
        if not m.isfile():
            continue
        name = PurePosixPath(m.name).name
        if name in members:
            raise ValueError("duplicate archive basename: " + name)
        members[name] = m
    return members


def read_candidate(tar, members, row, seen_ids, seen_photos):
    name = row["img_name"]
    stem = Path(name).stem
    mask_name = stem + "_mask.png"
    require(
        PurePosixPath(name).name == name
        and "\\" not in name
        and name.lower().endswith(".jpg"),
        "invalid_filename",
    )
    require(stem not in seen_ids, "duplicate_id")
    require(name in members and mask_name in members, "missing_pair")
    pb = read_member(tar, members[name])
    mb = read_member(tar, members[mask_name])
    photo_hash = sha256(pb)
    require(photo_hash not in seen_photos, "duplicate_photo")
    try:
        with Image.open(io.BytesIO(pb)) as photo, Image.open(io.BytesIO(mb)) as mask:
            sprite, meta = build_sprite(photo, mask, padding=PADDING)
            qa = audit(photo, mask, sprite, meta)
    except (OSError, ValueError) as exc:
        if isinstance(exc, Rejected):
            raise
        raise Rejected("invalid_image_or_mask: " + str(exc)) from exc
    return pb, mb, photo_hash, sprite, meta, qa


def save_candidate(output, cell_type, row, candidate):
    name = row["img_name"]
    stem = Path(name).stem
    mask_name = stem + "_mask.png"
    pb, mb, photo_hash, sprite, meta, qa = candidate
    folder = output / "cells" / cell_type
    folder.mkdir(parents=True, exist_ok=True)
    pp = folder / name
    mp = folder / mask_name
    sp = folder / (stem + "_sprite.png")
    pp.write_bytes(pb)
    mp.write_bytes(mb)
    sprite.save(sp)
    with Image.open(sp) as disk:
        require(
            all(
                b.getbbox() is None for b in ImageChops.difference(sprite, disk).split()
            ),
            "png_roundtrip_mismatch",
        )
    record = {
        "id": stem,
        "cell_type": cell_type,
        "photo": pp.relative_to(output).as_posix(),
        "mask": mp.relative_to(output).as_posix(),
        "sprite": sp.relative_to(output).as_posix(),
        "photo_sha256": photo_hash,
        "mask_sha256": sha256(mb),
        "sprite_sha256": file_sha256(sp),
        "annotation": row,
        "qa": qa,
        **meta,
    }
    return record


def select_class(
    tar,
    members,
    rows,
    output,
    cell_type,
    per_class,
    samples,
    rejected,
    seen_ids,
    seen_photos,
):
    candidates = [r for r in rows if r["label"].strip().lower() == cell_type]
    candidates.sort(
        key=lambda r: (
            sha256(("CELL-MODEL-02:" + r["img_name"]).encode()),
            r["img_name"],
        )
    )
    accepted = 0
    for row in candidates:
        name = row["img_name"]
        stem = Path(name).stem
        mask_name = stem + "_mask.png"
        try:
            candidate = read_candidate(tar, members, row, seen_ids, seen_photos)
        except Rejected as exc:
            rejected.append({"id": stem, "cell_type": cell_type, "reason": str(exc)})
            continue
        record = save_candidate(output, cell_type, row, candidate)
        photo_hash = record["photo_sha256"]
        samples.append(record)
        seen_ids.add(stem)
        seen_photos.add(photo_hash)
        accepted += 1
        if accepted == per_class:
            break
    if accepted != per_class:
        raise RuntimeError(
            f"{cell_type}: accepted {accepted}/{per_class}; rejected {len(rejected)}"
        )


def write_catalog(archive, attributes, output, samples, rejected, available):
    counts = Counter(s["cell_type"] for s in samples)
    manifest = {
        "schema": 1,
        "kind": "cell-raster-catalog",
        "sources": {
            "archive": ARCHIVE_URL,
            "attributes": ATTRIBUTES_URL,
            "photos_doi": SOURCE_PHOTOS,
            "masks_doi": SOURCE_MASKS,
        },
        "source_sha256": {
            "archive": file_sha256(archive),
            "attributes": file_sha256(attributes),
        },
        "licenses": {
            "photos": "CC BY 4.0",
            "mask_dataset": "MIT (upstream HF metadata)",
        },
        "policy": POLICY,
        "classes": [
            {"id": k, "name_ru": v, "count": counts[k]} for k, v in CLASSES.items()
        ],
        "samples": samples,
        "review": "experimental; expert morphology review pending",
    }
    report = {
        "schema": 1,
        "accepted": len(samples),
        "classes": dict(counts),
        "available_annotations": {k: available[k] for k in CLASSES},
        "rejected": len(rejected),
        "rejections": rejected,
        "rejection_reasons": dict(Counter(r["reason"] for r in rejected)),
        "verified_foreground_pixels": sum(
            s["qa"]["verified_foreground_pixels"] for s in samples
        ),
        "verified_rgba_pixels": sum(s["qa"]["verified_rgba_pixels"] for s in samples),
        "pixel_mismatches": sum(s["qa"]["pixel_mismatches"] for s in samples),
        "expert_review": "pending",
    }
    for name, value in (("catalog.json", manifest), ("quality.json", report)):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    (output / "ATTRIBUTION.txt").write_text(ATTRIBUTION, encoding="utf-8")
    make_sheets(output, samples)
    return report


def build_catalog(archive, attributes, output, per_class=20, *, excluded=()):
    if not 1 <= per_class <= 100:
        raise ValueError("per_class must be 1..100")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("output must be empty")
    with open(attributes, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    samples, rejected = [], []
    seen_ids = {row["id"] for row in excluded}
    seen_photos = {row["photo_sha256"] for row in excluded}
    available = Counter(r["label"].strip().lower() for r in rows)
    with tarfile.open(archive, "r:*") as tar:
        members = archive_members(tar)
        for cell_type in CLASSES:
            select_class(
                tar,
                members,
                rows,
                output,
                cell_type,
                per_class,
                samples,
                rejected,
                seen_ids,
                seen_photos,
            )
    return write_catalog(archive, attributes, output, samples, rejected, available)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("attributes")
    p.add_argument("output")
    p.add_argument("--per-class", type=int, default=20)
    a = p.parse_args()
    print(
        json.dumps(
            build_catalog(a.archive, a.attributes, a.output, a.per_class),
            ensure_ascii=False,
        )
    )
