const { test } = require("node:test");
const assert = require("node:assert/strict");
const { measure } = require("../tools/architecture/js_metrics.cjs");

test("minified lines are counted after formatting", async () => {
  const source = "function f(){" + "x++;".repeat(610) + "}";
  const m = await measure("sample.js", source);
  assert.ok(m.lines > 600);
  assert.ok(m.functions[0].lines > 600);
  assert.equal(m.formatted, false);
});

test("complexity counts decisions, excludes nested functions", async () => {
  const m = await measure(
    "sample.js",
    "function f(x){function g(y){if(y)return 1;}if(x&&x>2)return 3;}",
  );
  assert.deepEqual(
    m.functions.map((f) => f.complexity),
    [3, 2],
  );
});

test("html imports, global references and dynamic require detected", async () => {
  const m = await measure(
    "index.html",
    '<script src="core.js"></script><script>CellCore.run();require(name);</script>',
  );
  assert.ok(m.imports.includes("./core.js"));
  assert.ok(m.refs.includes("CellCore"));
  assert.equal(m.dynamicImports, 1);
});
