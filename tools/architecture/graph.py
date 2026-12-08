"""Registry and actual static dependency graph."""

from collections import Counter
import posixpath

LAYERS = {
    "entry": {"app", "game", "atlas", "ui", "core", "render", "data"},
    "app": {"game", "atlas", "ui", "core", "render", "data"},
    "game": {"game", "scenario", "core", "render", "data"},
    "scenario": {"scenario", "core", "render"},
    "atlas": {"atlas", "core", "render", "data"},
    "ui": {"ui", "game", "atlas", "core", "render", "data"},
    "render": {"render", "core"},
    "core": {"core"},
    "data": {"data", "core"},
    "tool": {"tool"},
}
SUFFIXES = ("", ".js", ".cjs", ".mjs", ".html", ".css", ".py", "/index.js")


def module_paths(paths):
    return {
        path for path in paths if not path.startswith(("tests/", "tools/architecture/"))
    }


def resolve_import(owner, spec, registry):
    if spec.startswith("cell-root:"):
        target = spec.removeprefix("cell-root:")
        if target not in registry:
            raise ValueError(f"{owner}: unresolved or unregistered module {target}")
        return target
    if owner.endswith(".py"):
        relative = spec.startswith(".")
        if relative:
            parts = owner.split("/")[:-1]
            level = len(spec) - len(spec.lstrip("."))
            if level > len(parts) + 1:
                raise ValueError(f"{owner}: import escapes repository: {spec}")
            prefix = parts[: len(parts) - level + 1]
            stem = "/".join(prefix + spec.lstrip(".").split(".")).rstrip("/")
        else:
            stem = spec.replace(".", "/")
        original = stem
        local = relative or stem.split("/")[0] in {"tools", "tests"}
        # A from-import may name an attribute, not another module.
        while stem:
            for suffix in (".py", "/__init__.py"):
                if stem + suffix in registry:
                    return stem + suffix
            stem = stem.rpartition("/")[0]
        if local and not any(p.startswith(original + "/") for p in registry):
            raise ValueError(f"{owner}: unresolved or unregistered import {spec}")
        return None
    if not spec.startswith("."):
        if registry[owner]["layer"] == "tool":
            return None
        raise ValueError(f"{owner}: external or absolute runtime import {spec}")
    stem = posixpath.normpath(posixpath.join(posixpath.dirname(owner), spec))
    for suffix in SUFFIXES:
        if stem + suffix in registry:
            return stem + suffix
    raise ValueError(f"{owner}: unresolved or unregistered import {spec}")


def exports_for(registry):
    exports = {}
    for path, module in registry.items():
        if module["layer"] not in LAYERS:
            raise ValueError(f"{path}: unknown layer")
        for symbol in module["exports"]:
            if symbol in exports:
                raise ValueError(f"duplicate module export {symbol}")
            exports[symbol] = path
    return exports


def actual_edges(path, metric, registry, exports):
    actual = {exports[ref] for ref in metric["refs"] if ref in exports}
    actual.discard(path)
    for spec in metric["imports"]:
        resolved = resolve_import(path, spec, registry)
        if resolved:
            actual.add(resolved)
    if metric["dynamicImports"]:
        raise ValueError(f"{path}: dynamic nonliteral imports are forbidden")
    return actual


def allowed(source, target):
    layer = source["layer"]
    if target["layer"] not in LAYERS[layer]:
        return False
    if layer == target["layer"] == "scenario":
        return bool(source.get("feature")) and source["feature"] == target.get(
            "feature"
        )
    return True


def find_cycle(edges):
    visiting, done = [], set()

    def visit(path):
        if path in visiting:
            return visiting[visiting.index(path) :] + [path]
        if path in done:
            return None
        visiting.append(path)
        for dep in sorted(edges[path]):
            cycle = visit(dep)
            if cycle:
                return cycle
        visiting.pop()
        done.add(path)
        return None

    for path in sorted(edges):
        cycle = visit(path)
        if cycle:
            return cycle
    return None


def inspect_graph(registry, metrics):
    if set(registry) != module_paths(metrics):
        raise ValueError(
            f"registry mismatch: missing={sorted(module_paths(metrics) - set(registry))}; "
            f"stale={sorted(set(registry) - module_paths(metrics))}"
        )
    exports = exports_for(registry)
    edges = {}
    for path, module in registry.items():
        actual = actual_edges(path, metrics[path], registry, exports)
        declared = set(module["deps"])
        if actual != declared:
            raise ValueError(
                f"{path}: undeclared={sorted(actual - declared)}; "
                f"stale declarations={sorted(declared - actual)}"
            )
        for dep in actual:
            if not allowed(module, registry[dep]):
                raise ValueError(f"forbidden dependency: {path} -> {dep}")
        edges[path] = actual
    cycle = find_cycle(edges)
    if cycle:
        raise ValueError("dependency cycle: " + " -> ".join(cycle))
    incoming = Counter(dep for deps in edges.values() for dep in deps)
    return {
        path: {"fanOut": len(deps), "fanIn": incoming[path], "deps": sorted(deps)}
        for path, deps in edges.items()
    }
