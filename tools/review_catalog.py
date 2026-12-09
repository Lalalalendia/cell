"""MODEL-03: prepare a human review queue, never infer morphology approval."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

from tools.build_models import file_sha256
from tools.catalog_profile import BASELINE_PER_CLASS, BASELINE_PREFIX, require_baseline
from tools.control_catalog import PURPOSE, check_rows

ATTRIBUTES = (
    "cell_size",
    "cell_shape",
    "nucleus_shape",
    "nuclear_cytoplasmic_ratio",
    "chromatin_density",
    "cytoplasm_vacuole",
    "cytoplasm_texture",
    "cytoplasm_colour",
    "granule_type",
    "granule_colour",
    "granularity",
)
FIELDS = (
    "catalog_sha256",
    "id",
    "dataset_class",
    "cohort",
    "priority_reasons",
    "photo",
    "mask",
    "sprite",
    "photo_sha256",
    "mask_sha256",
    "sprite_sha256",
    "nucleus_fraction",
    "foreground_pixels",
    "largest_component_fraction",
    "technical_status",
    "expert_status",
    "reviewer",
    "label_assessment",
    "mask_assessment",
    "decision",
    "notes",
)


def numeric_summary(rows, key):
    values = [r[key] for r in rows]
    return {"min": min(values), "median": median(values), "max": max(values)}


def describe(rows):
    return {
        "count": len(rows),
        "cell_pixels": numeric_summary(rows, "cell_pixels"),
        "nucleus_area_fraction": numeric_summary(rows, "nucleus_area_fraction"),
        "upstream_attributes": {
            key: dict(
                sorted(Counter(r["annotation"].get(key, "") for r in rows).items())
            )
            for key in ATTRIBUTES
        },
    }


def priority_reasons(rows, *, control=False):
    reasons = {r["id"]: [] for r in rows}
    by_nucleus = sorted(rows, key=lambda r: (r["nucleus_area_fraction"], r["id"]))
    by_connected = sorted(
        rows, key=lambda r: (r["qa"]["largest_component_fraction"], r["id"])
    )
    for label, chosen in (
        ("new_specimen", [] if control else rows[BASELINE_PER_CLASS:]),
        ("lowest_connectivity_in_class", by_connected[:3]),
        ("low_nucleus_fraction_in_class", by_nucleus[:3]),
        ("high_nucleus_fraction_in_class", by_nucleus[-3:]),
    ):
        for row in chosen:
            reasons[row["id"]].append(label)
    return reasons


def review_row(row, source_hash, cohort, reasons):
    return {
        "catalog_sha256": source_hash,
        "id": row["id"],
        "dataset_class": row["cell_type"],
        "cohort": cohort,
        "priority_reasons": ";".join(reasons),
        **{
            key: row[key]
            for key in (
                "photo",
                "mask",
                "sprite",
                "photo_sha256",
                "mask_sha256",
                "sprite_sha256",
            )
        },
        "nucleus_fraction": row["nucleus_area_fraction"],
        "foreground_pixels": row["cell_pixels"],
        "largest_component_fraction": row["qa"]["largest_component_fraction"],
        "technical_status": row["qa"]["status"],
        "expert_status": "pending",
        "reviewer": "",
        "label_assessment": "",
        "mask_assessment": "",
        "decision": "",
        "notes": "",
    }


def prepare(samples, source_hash, *, control=False):
    records, classes = [], {}
    for cell in BASELINE_PREFIX:
        rows = [r for r in samples if r["cell_type"] == cell]
        old = rows[:BASELINE_PER_CLASS]
        reasons = priority_reasons(rows, control=control)
        classes[cell] = (
            {"control": describe(rows)}
            if control
            else {"baseline": describe(old), "expanded": describe(rows)}
        )
        for index, row in enumerate(rows):
            qa = row["qa"]
            if (
                qa["status"] != "technical_pass"
                or qa["expert_review"] != "pending"
                or qa["pixel_mismatches"] != 0
            ):
                raise ValueError(
                    "review queue requires unreviewed technically accepted specimens"
                )
            cohort = (
                "control"
                if control
                else "baseline"
                if index < BASELINE_PER_CLASS
                else "new"
            )
            records.append(review_row(row, source_hash, cohort, reasons[row["id"]]))
    records.sort(
        key=lambda r: (not bool(r["priority_reasons"]), r["dataset_class"], r["id"])
    )
    return records, classes


def generate(catalog_dir, *, control=False):
    root = Path(catalog_dir)
    manifest = root / "catalog.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    samples = data["samples"]
    if control:
        if data.get("control_provenance", {}).get("purpose") != PURPOSE:
            raise ValueError("control review requires candidate provenance")
        check_rows(samples, [])
    else:
        if "control_provenance" in data:
            raise ValueError("control catalog requires explicit --control review")
        require_baseline(samples)
    source_hash = file_sha256(manifest)
    records, classes = prepare(samples, source_hash, control=control)
    review = root / "review"
    review.mkdir(exist_ok=True)
    with (review / "REVIEW.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)
    summary = {
        "schema": 1,
        "catalog_sha256": source_hash,
        "baseline_preserved": 0 if control else 100,
        **({"purpose": PURPOSE, "control_candidates": len(records)} if control else {}),
        "total": len(records),
        "new_specimens": sum(r["cohort"] == "new" for r in records),
        "expert_approved": 0,
        "expert_pending": len(records),
        "priority_flagged": sum(bool(r["priority_reasons"]) for r in records),
        "classes": classes,
    }
    (review / "REVIEW_SUMMARY.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (review / "REVIEW_README.txt").write_text(
        (
            "CELL MODEL-07: CONTROL CANDIDATES, NOT DIAGNOSTIC VALIDATION.\n"
            if control
            else "CELL MODEL-03: HUMAN REVIEW, NOT DIAGNOSTIC VALIDATION.\n"
        )
        + "Open review/index.html in the extracted artifact for the offline review workbench; export the complete CSV regularly. "
        "Paths in REVIEW.csv are relative to the catalog root (one level above review/). "
        "Open the original photograph, indexed mask and segmented PNG at full resolution; "
        "class sheets are navigation aids, not substitutes for full-size review. "
        "Check dataset class label, retained cell boundary, nucleus/cytoplasm, excluded adjacent objects and artifacts. "
        "Set expert_status=reviewed and fill reviewer, label_assessment (agree/disagree/uncertain), "
        "mask_assessment (adequate/needs_correction/uncertain), decision (accept/reject/uncertain) only after human review. "
        "Accept requires agree and adequate; reject/uncertain requires notes. Leave all conclusion fields empty for pending rows. "
        "All rows begin pending. Priority reasons are relative technical review cues, not abnormality or diagnostic labels. "
        "Compare distributions of upstream annotations in REVIEW_SUMMARY.json; they are not independently validated. "
        "Keep all rows, catalog hash, paths and asset hashes unchanged. "
        + (
            "Keep this control CSV separate from training conclusions. Never package these candidates as a game or training catalog. "
            if control
            else "To build a separate review-filtered bundle: python -m tools.pack_game CATALOG OUTPUT --review COMPLETED.csv. "
        )
        + "The importer validates declarations, not reviewer credentials; no automatic expert approval.\n",
        encoding="utf-8",
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog", type=Path)
    p.add_argument("--control", action="store_true")
    args = p.parse_args()
    result = generate(args.catalog, control=args.control)
    if args.control:
        print(f"PROOF MODEL07-REVIEW {result['total']} control candidates; all pending")
    else:
        print(
            f"PROOF MODEL03-REVIEW {result['total']} pending; {result['new_specimens']} new; 100 preserved; 0 expert approved"
        )
