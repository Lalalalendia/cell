const { test } = require("node:test");
const assert = require("node:assert/strict");
const c = require("../cell-camera.js");
test("overview is original world at any viewport", () => {
  for (const narrow of [false, true])
    assert.deepEqual(c.view("overview", narrow, { x: 120, y: 270 }), {
      width: 960,
      height: 540,
      scale: 1,
      x: 0,
      y: 0,
      visibleWidth: 960,
      visibleHeight: 540,
      close: false,
    });
});
test("auto is desktop overview and portrait mobile close-up", () => {
  const p = { x: 480, y: 270 },
    a = c.view("auto", false, p),
    b = c.view("auto", true, p);
  assert.equal(a.scale, 1);
  assert.equal(b.scale, 1.8);
  assert.equal(b.width, 540);
  assert.equal(b.height, 600);
  assert.equal(b.visibleWidth, 300);
  assert.ok(b.visibleHeight < 540);
});
test("close-up clamps all four world edges and keeps player visible", () => {
  for (const narrow of [true, false])
    for (const x of [0, 960])
      for (const y of [0, 540]) {
        const v = c.view("close", narrow, { x, y }),
          p = c.worldToScreen(v, x, y);
        assert.ok(
          v.x >= 0 &&
            v.y >= 0 &&
            v.x + v.visibleWidth <= 960 + 1e-8 &&
            v.y + v.visibleHeight <= 540 + 1e-8,
        );
        assert.ok(p.x >= -1e-8 && p.y >= -1e-8 && p.x <= v.width + 1e-8 && p.y <= v.height + 1e-8);
      }
});
test("world/screen coordinates invert exactly up to float precision", () => {
  for (const mode of c.MODES)
    for (const narrow of [false, true]) {
      const v = c.view(mode, narrow, { x: 655, y: 400 }),
        p = c.worldToScreen(v, 670, 405),
        w = c.screenToWorld(v, p.x, p.y);
      assert.ok(Math.abs(w.x - 670) < 1e-8 && Math.abs(w.y - 405) < 1e-8);
    }
});
test("pointer maps CSS dimensions independently of backing dimensions", () => {
  const v = c.view("auto", true, { x: 500, y: 300 }),
    r = { left: 10, top: 200, width: 350, height: (350 * 600) / 540 };
  const p = c.pointer(v, r, r.left + r.width * 0.75, r.top + r.height * 0.25);
  assert.ok(
    Math.abs(p.x - (v.x + 225)) < 1e-8 && Math.abs(p.y - (v.y + v.visibleHeight * 0.25)) < 1e-8,
  );
  assert.deepEqual(c.pointer(v, r, -1e8, -1e8), { x: 0, y: 0 });
  assert.throws(() => c.pointer(v, { ...r, width: 0 }, 20, 20));
});
test("decorative background is deterministic and bounded", () => {
  const b = { x: 0, y: 100, width: 960, height: 200 },
    a = c.backdrop(101, 35, b);
  assert.deepEqual(a, c.backdrop(101, 35, b));
  assert.notDeepEqual(a, c.backdrop(102, 35, b));
  assert.equal(a.length, 35);
  for (const d of a) {
    assert.ok(
      d.x - d.radius >= 0 &&
        d.x + d.radius <= 960 &&
        d.y - d.radius >= 100 &&
        d.y + d.radius <= 300 &&
        d.aspect > 0,
    );
  }
  assert.equal(new Set(a.map((d) => d.x)).size, 35);
});
