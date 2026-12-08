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

test("offscreen arrow lies on the inset edge and points toward the target", () => {
  const player = { x: 480, y: 270 };
  const v = c.view("close", true, player);
  for (const target of [
    { x: 0, y: 270 },
    { x: 960, y: 270 },
    { x: 480, y: 0 },
    { x: 480, y: 540 },
    { x: 0, y: 0 },
    { x: 960, y: 540 },
  ]) {
    const m = c.edgeMarker(v, player, target);
    assert.ok(m.x >= 32 - 1e-8 && m.x <= v.width - 32 + 1e-8);
    assert.ok(m.y >= 32 - 1e-8 && m.y <= v.height - 32 + 1e-8);
    assert.ok(
      [m.x - 32, m.y - 32, v.width - 32 - m.x, v.height - 32 - m.y].some((n) => Math.abs(n) < 1e-8),
    );
    assert.equal(m.angle, Math.atan2(target.y - player.y, target.x - player.x));
  }
});
test("visible, partially visible, missing and overview targets show no arrow", () => {
  const player = { x: 480, y: 270 };
  const v = c.view("close", true, player);
  assert.equal(c.edgeMarker(v, player, player), null);
  assert.equal(c.edgeMarker(v, player, { x: v.x - 5, y: 270 }, 10), null);
  assert.equal(c.edgeMarker(v, player, null), null);
  assert.equal(c.edgeMarker(c.view("overview", true, player), player, { x: 960, y: 540 }), null);
});
test("clamped player at every world corner gives finite on-screen marker", () => {
  for (const x of [0, 960]) {
    for (const y of [0, 540]) {
      const p = { x, y };
      const v = c.view("close", true, p);
      const m = c.edgeMarker(v, p, { x: 960 - x, y: 540 - y });
      assert.ok(Number.isFinite(m.angle) && m.x >= 32 - 1e-8 && m.y >= 32 - 1e-8);
      assert.ok(m.x <= v.width - 32 + 1e-8 && m.y <= v.height - 32 + 1e-8);
    }
  }
});
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const sceneContext = { CellCamera: c, CellLoader: { define() {} } };
vm.createContext(sceneContext);
vm.runInContext(fs.readFileSync(path.join(__dirname, "../render/scene.js"), "utf8"), sceneContext);
const scene = vm.runInContext("CellScene", sceneContext);
const { loadGame } = require("./load-game.cjs");
const game = loadGame();
test("seven roles have guidance with no changes to simulation state", () => {
  const roles = [
    ["neutrophil", undefined, "бактерия"],
    ["eosinophil", undefined, "гельминт"],
    ["basophil", undefined, "аллерген"],
    ["monocyte", undefined, "участок эндотелия"],
    ["lymphocyte", "b", "зона активации"],
    ["lymphocyte", "cd8", "клетки для проверки"],
    ["lymphocyte", "nk", "клетки для проверки"],
  ];
  for (const [cellType, lymphRole, label] of roles) {
    const s = game.createSimulation({ cellType, lymphRole, random: () => 0.5 }).state;
    const v = c.view("close", true, s.player);
    const before = JSON.stringify(s);
    assert.equal(scene.guide(s, v).label, label);
    assert.equal(JSON.stringify(s), before);
    s.done = true;
    assert.equal(scene.guide(s, v), null);
  }
});
test("guidance respects observation and staged migration", () => {
  const m = game.createSimulation({ cellType: "monocyte" }).state;
  const v = c.view("close", true, m.player);
  m.migration.stage = "crossing";
  assert.equal(scene.guide(m, v), null);
  m.migration.stage = "tissue";
  assert.equal(scene.guide(m, v).label, "тканевый сигнал");
  m.migration.stage = "macrophage";
  assert.equal(scene.guide(m, v).label, "клеточные остатки");
  m.migration.debris = [];
  assert.equal(scene.guide(m, v), null);
  const b = game.createSimulation({ cellType: "basophil" }).state;
  b.inflammation.released = true;
  assert.equal(scene.guide(b, v), null);
  const ly = game.createSimulation({ cellType: "lymphocyte", lymphRole: "b" }).state;
  for (const stage of ["differentiating", "plasma", "binding"]) {
    ly.lymph.stage = stage;
    assert.equal(scene.guide(ly, v), null);
  }
});
test("candidate guidance is independent of CD8 and NK recognition signals", () => {
  for (const role of ["cd8", "nk"]) {
    const s = game.createSimulation({ cellType: "lymphocyte", lymphRole: role }).state;
    const v = c.view("close", true, s.player);
    const before = JSON.stringify(scene.guide(s, v));
    for (const t of s.lymph.targets) {
      t.mhc = t.mhc === "normal" ? "low" : "normal";
      t.stress = !t.stress;
      t.peptide = "B";
    }
    assert.equal(JSON.stringify(scene.guide(s, v)), before);
  }
});
