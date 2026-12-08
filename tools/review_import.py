"""Import explicit human decisions tied to an exact catalog and image hashes."""

from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

from tools.review_catalog import FIELDS
from tools.catalog_profile import BASELINE_PREFIX

CLASSES = tuple(BASELINE_PREFIX)
IDENTITY = ("photo", "mask", "sprite", "photo_sha256", "mask_sha256", "sprite_sha256")
MAX_REVIEW_BYTES = 2_000_000


def decision(row):
    fields = ("reviewer", "label_assessment", "mask_assessment", "decision", "notes")
    values = {key: row[key].strip() for key in fields}
    status = row["expert_status"].strip()
    if status == "pending":
        if any(values.values()):
            raise ValueError("pending row contains a conclusion")
        return "pending"
    if status != "reviewed" or not values["reviewer"]:
        raise ValueError("reviewed row requires reviewer and reviewed status")
    label, mask, result = (
        values[key] for key in ("label_assessment", "mask_assessment", "decision")
    )
    if label not in ("agree", "disagree", "uncertain"):
        raise ValueError("invalid label assessment")
    if mask not in ("adequate", "needs_correction", "uncertain"):
        raise ValueError("invalid mask assessment")
    if result == "accept":
        if label != "agree" or mask != "adequate":
            raise ValueError("accept contradicts label or mask assessment")
        return "accepted"
    if result not in ("reject", "uncertain") or not values["notes"]:
        raise ValueError("reject or uncertain requires a reason")
    return "rejected" if result == "reject" else "uncertain"


def verify_identity(row, sample, source_hash):
    if (
        row["catalog_sha256"] != source_hash
        or row["dataset_class"] != sample["cell_type"]
    ):
        raise ValueError("review catalog or class mismatch")
    if any(row[key] != sample[key] for key in IDENTITY):
        raise ValueError("review specimen path or hash mismatch")
    if (
        row["technical_status"] != "technical_pass"
        or sample["qa"]["status"] != "technical_pass"
    ):
        raise ValueError("review requires technical acceptance")


def load_review(review_path, samples, source_hash):
    with Path(review_path).open("rb") as f:
        raw = f.read(MAX_REVIEW_BYTES + 1)
    if len(raw) > MAX_REVIEW_BYTES:
        raise ValueError("review file exceeds hard size limit")
    reader = csv.DictReader(
        io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
    )
    if (
        not reader.fieldnames
        or len(reader.fieldnames) != len(FIELDS)
        or set(reader.fieldnames) != set(FIELDS)
    ):
        raise ValueError("review CSV header mismatch")
    by_id = {sample["id"]: sample for sample in samples}
    if len(by_id) != len(samples):
        raise ValueError("duplicate catalog id")
    results = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("invalid review CSV row width")
        sample_id = row["id"]
        if sample_id not in by_id or sample_id in results:
            raise ValueError("unknown or duplicate review id")
        verify_identity(row, by_id[sample_id], source_hash)
        results[sample_id] = decision(row)
    if set(results) != set(by_id):
        raise ValueError("review CSV must include every catalog specimen")
    return results, hashlib.sha256(raw).hexdigest()


def select_reviewed(samples, results, source_hash, review_hash):
    counts = {cell: Counter() for cell in CLASSES}
    groups = {cell: [] for cell in CLASSES}
    for sample in samples:
        cell = sample["cell_type"]
        status = results[sample["id"]]
        counts[cell][status] += 1
        if status == "accepted":
            groups[cell].append(sample)
    per_class = min(len(group) for group in groups.values())
    if not per_class:
        raise ValueError(
            "reviewed bundle needs accepted specimens in all five classes: "
            + json.dumps({cell: len(rows) for cell, rows in groups.items()})
        )
    # Preserve deterministic source order. No unapproved row can fill a shortage.
    selected_ids = {row["id"] for rows in groups.values() for row in rows[:per_class]}
    selected = [s for s in samples if s["id"] in selected_ids]
    totals = Counter(results.values())
    receipt = {
        "schema": 1,
        "mode": "imported_review",
        "source_catalog_sha256": source_hash,
        "review_csv_sha256": review_hash,
        "selected_ids": [s["id"] for s in selected],
        "selected_per_class": per_class,
        "selected_count": len(selected),
        "accepted": totals["accepted"],
        "pending": totals["pending"],
        "rejected": totals["rejected"],
        "uncertain": totals["uncertain"],
        "accepted_withheld_for_balance": totals["accepted"] - len(selected),
        "classes": {
            cell: {
                status: counts[cell][status]
                for status in ("accepted", "pending", "rejected", "uncertain")
            }
            for cell in CLASSES
        },
        "qualification": "Imported human declarations; reviewer identity and competence are not independently authenticated.",
    }
    # Progress is isolated by source snapshot and selected subset, not reviewer notes.
    identity = json.dumps(
        ["reviewed-v1", source_hash, receipt["selected_ids"]], separators=(",", ":")
    )
    receipt["history_catalog_sha256"] = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()
    return selected, receipt


def import_review(review_path, samples, source_hash):
    results, review_hash = load_review(review_path, samples, source_hash)
    return select_reviewed(samples, results, source_hash, review_hash)
