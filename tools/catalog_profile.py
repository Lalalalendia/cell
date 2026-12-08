"""MODEL-03 catalog contract and verified MODEL-02 prefix compatibility."""

import hashlib
import json

PER_CLASS = 30
BASELINE_PER_CLASS = 20
BASELINE_SHA = "4597f26fbd62d77cc8fa862d93d9167dbf07e7e13d9a5c64d3fd971e7121fd9e"
# SHA-256 of canonical JSON for the complete first 20 records of each class.
# Independently extracted from accepted PR #19 catalog artifact 16195856687.
BASELINE_PREFIX = {
    "neutrophil": "154f54e84069e7952dbaaf9779a9b8c58028f2ff72fffa909d1a98db0085c8b1",
    "eosinophil": "f0fb30ca797706cdbd2cf041b85d0a4fbd83209ac05c87c1c8c6a63b455c777b",
    "basophil": "dc66c67f948701409c50c99c7b2c543526691058316478545b69a4ba9ebe5590",
    "lymphocyte": "e2d1f39083df0c36d8a73cf2485676052af23313833ebaf89ca5d5af1030d030",
    "monocyte": "4c1998d6a575b83f652d27afb9f107dd76892005b96a4bc2fbe3dd33ae14dcc3",
}
CATALOG_COUNT = PER_CLASS * len(BASELINE_PREFIX)


def prefix_hashes(samples, per_class=BASELINE_PER_CLASS):
    hashes = {}
    for cell in BASELINE_PREFIX:
        rows = [s for s in samples if s["cell_type"] == cell][:per_class]
        raw = json.dumps(rows, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        hashes[cell] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return hashes


def preserves_baseline(samples):
    return prefix_hashes(samples) == BASELINE_PREFIX


def require_baseline(samples):
    if not preserves_baseline(samples):
        raise ValueError("MODEL-02 baseline records changed")


def compatible_history(samples, source_hash):
    if source_hash != BASELINE_SHA and preserves_baseline(samples):
        return BASELINE_SHA
    return None
