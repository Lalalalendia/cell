"""Normalized source metrics; no line-count shortcut for minified code."""

import ast
import json
from pathlib import Path
import subprocess

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
DECISION = (
    ast.If,
    ast.IfExp,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.comprehension,
    ast.Match,
)


def scope_nodes(root):
    yield root
    for child in ast.iter_child_nodes(root):
        if not isinstance(child, FUNCTION):
            yield from scope_nodes(child)


def complexity(fn):
    total = 1
    for node in scope_nodes(fn):
        if isinstance(node, ast.BoolOp):
            total += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            total += 1 + len(node.ifs)
        elif isinstance(node, ast.Match):
            total += len(node.cases)
        elif isinstance(node, DECISION):
            total += 1
    return total


def python_imports(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            prefix = "." * node.level + (node.module or "")
            if node.module:
                names.add(prefix)
            separator = "." if node.module else ""
            names.update(prefix + separator + alias.name for alias in node.names)
    return sorted(names)


def measure_python(path):
    source = Path(path).read_text(encoding="utf-8")
    normalized = subprocess.run(
        ["ruff", "format", "--stdin-filename", path, "-"],
        input=source,
        text=True,
        check=True,
        capture_output=True,
    ).stdout
    tree = ast.parse(normalized, filename=path)
    return {
        "lines": len(normalized.splitlines()),
        "formatted": source == normalized,
        "functions": [
            {
                "line": node.lineno,
                "lines": node.end_lineno - node.lineno + 1,
                "complexity": complexity(node),
            }
            for node in ast.walk(tree)
            if isinstance(node, FUNCTION)
        ],
        "refs": [],
        "imports": python_imports(tree),
        "dynamicImports": 0,
        "normalized": normalized,
    }


def measure_all(paths):
    python = [path for path in paths if path.endswith(".py")]
    javascript = [path for path in paths if not path.endswith(".py")]
    result = {path: measure_python(path) for path in python}
    if javascript:
        process = subprocess.run(
            ["node", "tools/architecture/js_metrics.cjs"],
            input=json.dumps(javascript),
            text=True,
            check=True,
            capture_output=True,
        )
        result.update(json.loads(process.stdout))
    return result
