"""CELL Repository rules. Git-tracked sources only; no generated assets."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .graph import inspect_graph
from .metrics import measure_all

SOURCE = {".js", ".cjs", ".mjs", ".py", ".html", ".css"}
ARCHIVE = {".zip", ".tar", ".gz", ".7z", ".rar", ".npy", ".npz", ".parquet", ".h5"}
TEXTURE = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
LEGACY = "architecture/legacy.json"


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def base_revision(requested):
    if requested and set(requested) != {"0"}:
        return git("rev-parse", requested)
    return git("merge-base", "HEAD", "origin/main")


def prior_legacy(base):
    process = subprocess.run(
        ["git", "show", f"{base}:{LEGACY}"], text=True, capture_output=True
    )
    if process.returncode:
        return None
    return json.loads(process.stdout)


def verify_legacy(legacy, base):
    previous = prior_legacy(base)
    if previous is None:
        if base != legacy["bootstrapBase"]:
            raise ValueError("legacy bootstrap must use the recorded base revision")
        for path, sha in legacy["files"].items():
            if git("rev-parse", f"{base}:{path}") != sha:
                raise ValueError(
                    f"legacy entry is not an unchanged bootstrap blob: {path}"
                )
        return
    if legacy["bootstrapBase"] != previous["bootstrapBase"]:
        raise ValueError("legacy bootstrap revision is immutable")
    for path, sha in legacy["files"].items():
        if previous["files"].get(path) != sha:
            raise ValueError(f"new or expanded legacy exception: {path}")


def limit(value, pair, label, warnings, errors):
    if value > pair[1]:
        errors.append(f"{label}: {value} > {pair[1]}")
    elif value > pair[0]:
        warnings.append(f"{label}: {value} > {pair[0]}")


def source_findings(path, metric, policy):
    warnings, errors = [], []
    kind = "testLines" if path.startswith("tests/") else "productionLines"
    limit(metric["lines"], policy[kind], "formatted LOC", warnings, errors)
    if not metric["formatted"]:
        errors.append("formatting differs from pinned formatter")
    for fn in metric["functions"]:
        label = f"function at formatted line {fn['line']}"
        limit(fn["lines"], policy["functionLines"], label + " LOC", warnings, errors)
        limit(
            fn["complexity"],
            policy["complexity"],
            label + " complexity",
            warnings,
            errors,
        )
    return warnings, errors


def inventory(policy):
    paths = git("ls-files", "-z").split("\0")
    paths = [path for path in paths if path]
    warnings, errors = [], []
    for path in paths:
        p = Path(path)
        if p.is_symlink() or not p.is_file():
            errors.append(f"unsupported tracked file: {path}")
            continue
        suffix = p.suffix.lower()
        limit(p.stat().st_size, policy["gitBytes"], path + " bytes", warnings, errors)
        if suffix in ARCHIVE or path.startswith(
            ("datasets/", "data/raw/", "assets/raw/")
        ):
            errors.append(f"dataset/archive forbidden in Git: {path}")
        if suffix in TEXTURE:
            limit(
                p.stat().st_size,
                policy["textureBytes"],
                path + " texture bytes",
                warnings,
                errors,
            )
    return paths, warnings, errors


def apply_source_rules(metrics, policy, legacy, proposals):
    warnings, errors, debt, unused = [], [], {}, []
    for path, metric in metrics.items():
        w, e = source_findings(path, metric, policy)
        warnings.extend(f"{path}: {msg}" for msg in w)
        frozen = legacy["files"].get(path)
        if frozen and git("hash-object", path) != frozen:
            if e:
                errors.append(
                    f"{path}: legacy file changed; remove its violations and exception"
                )
            else:
                errors.append(f"{path}: remove obsolete legacy exception")
        elif frozen and e:
            debt[path] = e
            if proposals and e == ["formatting differs from pinned formatter"]:
                print(
                    "FORMAT_PROPOSAL "
                    + json.dumps({"path": path, "content": metric["normalized"]})
                )
            continue
        elif frozen:
            unused.append(path)
        errors.extend(f"{path}: {msg}" for msg in e)
        if proposals and e and not frozen and not metric["formatted"]:
            print(
                "FORMAT_PROPOSAL "
                + json.dumps({"path": path, "content": metric["normalized"]})
            )
    for path in set(legacy["files"]) - set(metrics):
        errors.append(f"remove stale legacy exception for missing source: {path}")
    return warnings, errors, debt, unused


def graph_findings(graph, policy):
    warnings, errors = [], []
    for path, metric in graph.items():
        limit(metric["fanOut"], policy["fanOut"], path + " fan-out", warnings, errors)
        if metric["fanIn"] > policy["fanInWarning"]:
            warnings.append(
                f"{path}: fan-in {metric['fanIn']} > {policy['fanInWarning']}"
            )
    return warnings, errors


def run(base, proposals=False, report_path=None):
    policy = load("architecture/policy.json")
    legacy = load(LEGACY)
    registry = load("architecture/modules.json")["modules"]
    verify_legacy(legacy, base)
    paths, warnings, errors = inventory(policy)
    sources = [path for path in paths if Path(path).suffix.lower() in SOURCE]
    metrics = measure_all(sources)
    w, e, debt, unused = apply_source_rules(metrics, policy, legacy, proposals)
    warnings.extend(w)
    errors.extend(e)
    graph = inspect_graph(registry, metrics)
    w, e = graph_findings(graph, policy)
    warnings.extend(w)
    errors.extend(e)
    report = {
        "base": base,
        "metrics": {
            path: {key: value for key, value in metric.items() if key != "normalized"}
            for path, metric in metrics.items()
        },
        "graph": graph,
        "legacy": debt,
        "unusedLegacy": unused,
        "warnings": warnings,
        "errors": errors,
    }
    for msg in warnings:
        print("WARNING", msg)
    for path, findings in debt.items():
        print(f"FROZEN {path}: {len(findings)} existing violations")
    for path in unused:
        print("UNUSED_LEGACY", path)
    for msg in errors:
        print("ERROR", msg)
    print(
        f"ARCH-01: {len(sources)} sources, {len(graph)} modules, "
        f"{len(debt)} frozen files, {len(errors)} blocking violations"
    )
    if report_path:
        Path(report_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 1 if errors else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=os.environ.get("CELL_ARCH_BASE", ""))
    parser.add_argument("--proposals", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    try:
        return run(base_revision(args.base), args.proposals, args.report)
    except (ValueError, subprocess.CalledProcessError) as exc:
        print("ARCH-01 ERROR:", exc, file=sys.stderr)
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            print(exc.stderr, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
