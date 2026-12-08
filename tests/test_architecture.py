import ast
import unittest

from tools.architecture.check import graph_findings, limit, source_findings
from tools.architecture.graph import find_cycle, inspect_graph
from tools.architecture.metrics import complexity


def entry(layer="core", exports=None, deps=None, feature=None):
    return {
        "layer": layer,
        "exports": exports or [],
        "deps": deps or [],
        "feature": feature,
    }


def metric(refs=None, imports=None):
    return {"refs": refs or [], "imports": imports or [], "dynamicImports": 0}


class ArchitectureTests(unittest.TestCase):
    def test_limit_is_inclusive(self):
        warnings, errors = [], []
        limit(400, [400, 600], "lines", warnings, errors)
        limit(600, [400, 600], "lines", warnings, errors)
        limit(601, [400, 600], "lines", warnings, errors)
        self.assertEqual(len(warnings), 1)
        self.assertEqual(len(errors), 1)

    def test_function_and_format_violations(self):
        policy = {
            "productionLines": [400, 600],
            "testLines": [800, 1000],
            "functionLines": [60, 100],
            "complexity": [10, 20],
        }
        m = {
            "lines": 601,
            "formatted": False,
            "functions": [{"line": 1, "lines": 101, "complexity": 21}],
        }
        _, errors = source_findings("index.html", m, policy)
        self.assertEqual(len(errors), 4)

    def test_python_nested_function_not_charged_twice(self):
        fn = ast.parse(
            "def f(x):\n"
            "    def g(y):\n"
            "        if y:\n"
            "            return 1\n"
            "    if x and x > 2:\n"
            "        return 3\n"
        ).body[0]
        self.assertEqual(complexity(fn), 3)
        self.assertEqual(complexity(fn.body[0]), 2)

    def test_actual_registered_global_reference(self):
        registry = {
            "index.html": entry("entry", deps=["core.js"]),
            "core.js": entry(exports=["CellCore"]),
        }
        metrics = {"index.html": metric(["CellCore"]), "core.js": metric()}
        graph = inspect_graph(registry, metrics)
        self.assertEqual(graph["index.html"]["fanOut"], 1)
        self.assertEqual(graph["core.js"]["fanIn"], 1)
        registry["index.html"]["deps"] = []
        with self.assertRaisesRegex(ValueError, "undeclared"):
            inspect_graph(registry, metrics)

    def test_unregistered_module_and_unresolved_import(self):
        registry = {"a.js": entry()}
        with self.assertRaisesRegex(ValueError, "registry mismatch"):
            inspect_graph(registry, {"a.js": metric(), "b.js": metric()})
        with self.assertRaisesRegex(ValueError, "unresolved"):
            inspect_graph(registry, {"a.js": metric(imports=["./missing.js"])})

    def test_scenarios_cannot_depend_on_each_other(self):
        registry = {
            "a.js": entry("scenario", deps=["b.js"], feature="a"),
            "b.js": entry("scenario", feature="b"),
        }
        with self.assertRaisesRegex(ValueError, "forbidden dependency"):
            inspect_graph(
                registry, {"a.js": metric(imports=["./b.js"]), "b.js": metric()}
            )

    def test_cycles_and_fanout(self):
        self.assertEqual(find_cycle({"a": {"b"}, "b": {"a"}}), ["a", "b", "a"])
        self.assertIsNone(find_cycle({"a": {"b"}, "b": set()}))
        warnings, errors = graph_findings(
            {"a": {"fanOut": 9, "fanIn": 11}},
            {"fanOut": [5, 8], "fanInWarning": 10},
        )
        self.assertEqual(len(warnings), 1)
        self.assertEqual(len(errors), 1)
