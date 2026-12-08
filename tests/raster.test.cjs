const { test } = require("node:test");
const assert = require("node:assert/strict");
const raster = require("../cell-raster.js");
test("rest pose is identity", () => {
  assert.deepEqual(raster.pose(0, 0, 3), { angle: 0, stretch: 1, squeeze: 1 });
});
test("moving pose preserves area and uses movement axis", () => {
  const p = raster.pose(0, 125, 1);
  assert.equal(p.angle, Math.PI / 2);
  assert.ok(p.stretch > 1);
  assert.ok(Math.abs(p.stretch * p.squeeze - 1) < 1e-10);
});
test("texture retains aspect ratio and fits the diameter", () => {
  assert.deepEqual(raster.dimensions(100, 50, 24), { width: 48, height: 24 });
});
test("drawing restores canvas transform and uses whole image", () => {
  const calls = [];
  const ctx = {};
  for (const k of ["save", "rotate", "scale", "drawImage", "restore"])
    ctx[k] = (...a) => calls.push([k, ...a]);
  const img = { width: 100, height: 50 };
  raster.draw(ctx, img, { vx: 0, vy: 0, r: 24 }, 1);
  assert.deepEqual(
    calls.find((x) => x[0] === "drawImage"),
    ["drawImage", img, -24, -12, 48, 24],
  );
  assert.equal(calls.at(-1)[0], "restore");
});
