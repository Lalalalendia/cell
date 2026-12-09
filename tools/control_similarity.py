"""Flag visually similar candidates; no automatic removal or expert verdict."""

import argparse
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from PIL import Image, ImageDraw

THRESHOLD = 20
BITS = 128


def gradient_hash(image):
    gray = image.convert("L")
    value = 0
    for size, dx, dy in (((9, 8), 1, 0), ((8, 9), 0, 1)):
        resized = gray.resize(size, Image.Resampling.LANCZOS)
        w, h = resized.size
        pixels = list(resized.getdata())
        for y in range(h - dy):
            for x in range(w - dx):
                value = (value << 1) | int(
                    pixels[y * w + x] > pixels[(y + dy) * w + x + dx]
                )
    return value


def fingerprint(folder, row, cohort):
    photo_path = folder / row["photo"]
    sprite_path = folder / row["sprite"]
    for path, key in ((photo_path, "photo"), (sprite_path, "sprite")):
        if not path.resolve().is_relative_to(folder.resolve()):
            raise ValueError("similarity image outside catalog")
        if sha256(path.read_bytes()).hexdigest() != row[key + "_sha256"]:
            raise ValueError("similarity image hash mismatch")
    with Image.open(photo_path) as source, Image.open(sprite_path) as model:
        photo = source.convert("RGB")
        sprite = model.convert("RGBA")
    white = Image.new("RGBA", sprite.size, "white")
    white.alpha_composite(sprite)
    return {
        "id": row["id"],
        "class": row["cell_type"],
        "cohort": cohort,
        "photo_path": photo_path,
        "sprite_path": sprite_path,
        "photo_sha256": row["photo_sha256"],
        "rgb": sha256(str(photo.size).encode() + photo.tobytes()).hexdigest(),
        "photo_hash": gradient_hash(photo),
        "sprite_hash": gradient_hash(white),
    }


def load(folder, manifest, cohort):
    data = json.loads((folder / manifest).read_text(encoding="utf-8"))
    return [fingerprint(folder, row, cohort) for row in data["samples"]]


def pair(a, b):
    photo = (a["photo_hash"] ^ b["photo_hash"]).bit_count()
    sprite = (a["sprite_hash"] ^ b["sprite_hash"]).bit_count()
    exact_rgb = a["rgb"] == b["rgb"]
    flagged = exact_rgb or min(photo, sprite) <= THRESHOLD
    return {
        "a": a["id"],
        "a_class": a["class"],
        "a_cohort": a["cohort"],
        "b": b["id"],
        "b_class": b["class"],
        "b_cohort": b["cohort"],
        "photo_distance": photo,
        "sprite_distance": sprite,
        "exact_rgb": exact_rgb,
        "flagged": flagged,
    }


def compare(previous, candidates):
    if not previous or not candidates:
        raise ValueError("similarity cohorts must be nonempty")
    unique = {}
    for row in previous:
        other = unique.get(row["id"])
        if other and other["photo_sha256"] != row["photo_sha256"]:
            raise ValueError("conflicting previous specimen")
        unique.setdefault(row["id"], row)
    previous = list(unique.values())
    all_rows = previous + candidates
    if len({r["id"] for r in all_rows}) != len(all_rows):
        raise ValueError("overlapping or duplicate candidate ID")
    if len({r["photo_sha256"] for r in all_rows}) != len(all_rows):
        raise ValueError("overlapping or duplicate photo SHA-256")
    cross = [pair(a, b) for a in candidates for b in previous]
    within = [pair(a, b) for a, b in combinations(candidates, 2)]
    pairs = cross + within
    flagged = sorted(
        (p for p in pairs if p["flagged"]),
        key=lambda p: (
            not p["exact_rgb"],
            min(p["photo_distance"], p["sprite_distance"]),
            p["a"],
            p["b"],
        ),
    )
    return {
        "schema": 1,
        "algorithm": "horizontal+vertical luminance dHash",
        "bits": BITS,
        "threshold": THRESHOLD,
        "previous": len(previous),
        "candidates": len(candidates),
        "cross_pairs": len(cross),
        "candidate_pairs": len(within),
        "exact_rgb_pairs": sum(p["exact_rgb"] for p in pairs),
        "flagged_pairs": len(flagged),
        "flags": flagged,
        "pairs": pairs,
        "interpretation": "Heuristic flags only; no review verdict or duplicate exclusion.",
    }


def tile(sheet, path, x, y):
    with Image.open(path) as raw:
        image = raw.convert("RGBA")
    image.thumbnail((145, 145), Image.Resampling.LANCZOS)
    sheet.paste(
        image, (x + (145 - image.width) // 2, y + (145 - image.height) // 2), image
    )


def sheets(output, flags, rows):
    lookup = {row["id"]: row for row in rows}
    for start in range(0, len(flags), 6):
        group = flags[start : start + 6]
        sheet = Image.new("RGB", (660, 40 + 185 * len(group)), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text(
            (10, 10),
            "MODEL-06: photo / sprite | photo / sprite (manual review)",
            fill="black",
        )
        for i, flag in enumerate(group):
            y = 40 + 185 * i
            a, b = lookup[flag["a"]], lookup[flag["b"]]
            draw.text((8, y), a["id"] + " | " + b["id"], fill="black")
            for j, path in enumerate(
                (a["photo_path"], a["sprite_path"], b["photo_path"], b["sprite_path"])
            ):
                tile(sheet, path, 8 + j * 163, y + 18)
            draw.text(
                (8, y + 166),
                f"photo={flag['photo_distance']}/128  sprite={flag['sprite_distance']}/128"
                f"  exact RGB={flag['exact_rgb']}",
                fill="black",
            )
        sheet.save(output / f"flags-{start // 6 + 1:02d}.png")


def run(root, output):
    previous = load(root / "catalog", "catalog.json", "game")
    previous += load(root / "sample", "manifest.json", "simulation")
    candidates = load(root / "control", "catalog.json", "candidate")
    report = compare(previous, candidates)
    output.mkdir(parents=True, exist_ok=True)
    (output / "similarity.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    sheets(output, report["flags"], previous + candidates)
    print(
        f"PROOF MODEL06-SIMILARITY {len(report['pairs'])} pairs; "
        f"{report['exact_rgb_pairs']} exact RGB; {report['flagged_pairs']} flags; no verdict"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.root, args.output)
