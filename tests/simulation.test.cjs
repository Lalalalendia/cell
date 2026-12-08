const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const source = html.match(/<script id="simulation">([\s\S]*?)<\/script>/)[1];
const sandbox = { CellTypes: require("../cell-types.js") };
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const fresh = () => sandbox.createSimulation({ random: () => 0.5 });
test("spawns 12 bacteria", () => {
  assert.equal(fresh().state.bacteria.length, 12);
});
test("player moves right", () => {
  const m = fresh(),
    x = m.state.player.x;
  m.step(0.05, { x: 1 });
  assert.ok(m.state.player.x > x);
});
test("phagocytosis requires proximity", () => {
  const m = fresh();
  m.step(0.05, { engulf: true });
  assert.equal(m.state.eaten, 0);
});
test("nearby bacterium is consumed once", () => {
  const m = fresh(),
    p = m.state.player,
    b = m.state.bacteria[0];
  b.x = p.x;
  b.y = p.y;
  m.step(0.01, { engulf: true });
  assert.equal(m.state.eaten, 1);
  assert.equal(m.state.bacteria.length, 11);
});
test("cooldown prevents immediate second consumption", () => {
  const m = fresh(),
    p = m.state.player;
  for (const b of m.state.bacteria) {
    b.x = p.x;
    b.y = p.y;
  }
  m.step(0.01, { engulf: true });
  m.step(0.01, { engulf: true });
  assert.equal(m.state.eaten, 1);
});
test("auto mode can finish scenario", () => {
  const m = fresh();
  m.state.auto = true;
  for (let i = 0; i < 2400 && !m.state.done; i++) m.step(0.05, { engulf: true });
  assert.equal(m.state.done, true);
  assert.equal(m.state.eaten, 12);
});
test("player stays inside field", () => {
  const m = fresh();
  for (let i = 0; i < 600; i++) m.step(0.05, { x: -1, y: -1 });
  assert.ok(m.state.player.x >= m.state.player.r);
  assert.ok(m.state.player.y >= m.state.player.r);
});
test("completed scenario does not advance simulation", () => {
  const m = fresh();
  m.state.done = true;
  const t = m.state.elapsed;
  m.step(0.05, { x: 1, engulf: true });
  assert.equal(m.state.elapsed, t);
});

test("lymphocyte does not inherit neutrophil scenario", () => {
  const m = sandbox.createSimulation({ cellType: "lymphocyte", random: () => 0.5 });
  assert.equal(m.state.behavior, "lymphocyte");
  assert.equal(m.state.targetCount, 0);
  assert.equal(m.state.bacteria.length, 0);
  m.state.auto = true;
  m.step(0.05, { engulf: true });
  assert.equal(m.state.eaten, 0);
  assert.equal(m.state.done, false);
});
test("class radius does not come from specimen crop pixels", () => {
  const n = fresh(),
    m = sandbox.createSimulation({ cellType: "monocyte" });
  assert.equal(n.state.player.r, 24);
  assert.equal(m.state.player.r, 37);
  assert.throws(() => sandbox.createSimulation({ cellType: "unknown" }), /Unknown cell class/);
});

const eos = () => sandbox.createSimulation({ cellType: "eosinophil", random: () => 0.5 });
function closeToWorm(m) {
  m.state.player.x = 640 - 53;
  m.state.player.y = 220;
}
test("eosinophil has a single large target and no bacteria", () => {
  const m = eos();
  assert.equal(m.state.behavior, "eosinophil");
  assert.equal(m.state.parasite.health, 100);
  assert.equal(m.state.parasite.bursts, 4);
  assert.equal(m.state.bacteria.length, 0);
  assert.equal(m.state.eaten, 0);
});
test("degranulation out of range consumes nothing", () => {
  const m = eos();
  m.step(0.01, { degranulate: true });
  assert.equal(m.state.parasite.health, 100);
  assert.equal(m.state.parasite.bursts, 4);
  assert.equal(m.state.player.cooldown, 0);
});
test("contact release damages surface and cannot engulf", () => {
  const m = eos();
  closeToWorm(m);
  assert.ok(m.inContact());
  m.step(0.01, { engulf: true });
  assert.equal(m.state.parasite.health, 100);
  m.step(0.01, { degranulate: true });
  assert.equal(m.state.parasite.health, 75);
  assert.equal(m.state.parasite.bursts, 3);
  assert.equal(m.state.eaten, 0);
  assert.ok(m.state.parasite.hit);
});
test("cooldown blocks duplicate release", () => {
  const m = eos();
  closeToWorm(m);
  m.step(0.01, { degranulate: true });
  m.step(0.05, { degranulate: true });
  assert.equal(m.state.parasite.bursts, 3);
});
test("four releases complete scenario and freeze progress", () => {
  const m = eos();
  closeToWorm(m);
  for (let i = 0; i < 200; i++) m.step(0.05, { degranulate: true });
  assert.equal(m.state.parasite.health, 0);
  assert.equal(m.state.parasite.bursts, 0);
  assert.equal(m.state.done, true);
  const t = m.state.elapsed;
  m.step(0.05, { degranulate: true, x: 1 });
  assert.equal(m.state.elapsed, t);
  assert.equal(m.state.parasite.bursts, 0);
});
test("parasite contact stops penetration at first endpoint", () => {
  const m = eos();
  m.state.player.x = 550;
  m.state.player.y = 220;
  for (let i = 0; i < 100; i++) m.step(0.05, { x: 1 });
  assert.ok(m.state.player.x <= 587.001);
  assert.ok(m.inContact());
});
test("degranulation never affects neutrophil or previews", () => {
  for (const cellType of ["neutrophil", "monocyte", "lymphocyte", "basophil"]) {
    const m = sandbox.createSimulation({ cellType });
    assert.equal(m.state.parasite, null);
    m.step(0.05, { degranulate: true });
    assert.equal(m.state.eaten, 0);
    assert.equal(m.state.done, false);
  }
});

const baso = () => sandbox.createSimulation({ cellType: "basophil", random: () => 0.5 });
function closeToAllergen(m) {
  m.state.player.x = 560;
  m.state.player.y = 270;
}
test("basophil scenario starts at baseline, no bacteria or parasite", () => {
  const m = baso();
  assert.equal(m.state.behavior, "basophil");
  assert.equal(m.state.bacteria.length, 0);
  assert.equal(m.state.parasite, null);
  assert.equal(m.state.inflammation.released, false);
  assert.equal(m.state.inflammation.escaped, 0);
  assert.equal(m.state.inflammation.tracers.length, 8);
});
test("baseline has no additional tracer escape or passive activation", () => {
  const m = baso();
  closeToAllergen(m);
  for (let i = 0; i < 100; i++) m.step(0.05);
  assert.equal(m.state.inflammation.released, false);
  assert.equal(m.state.inflammation.escaped, 0);
});
test("out-of-range release is ignored", () => {
  const m = baso();
  m.step(0.05, { histamine: true });
  assert.equal(m.state.inflammation.released, false);
  assert.equal(m.state.inflammation.escaped, 0);
});
test("activation requires its own action and nearby allergen", () => {
  const m = baso();
  closeToAllergen(m);
  assert.ok(m.canReleaseHistamine());
  m.step(0.05, { engulf: true, degranulate: true });
  assert.equal(m.state.inflammation.released, false);
  m.step(0.05, { histamine: true });
  assert.equal(m.state.inflammation.released, true);
  assert.equal(m.state.inflammation.escaped, 0);
  assert.equal(m.state.eaten, 0);
});
test("release occurs once, observation completes with all eight extra tracers", () => {
  const m = baso();
  closeToAllergen(m);
  m.step(0.05, { histamine: true });
  const origin = m.state.inflammation.origin;
  assert.equal(m.canReleaseHistamine(), false);
  for (let i = 0; i < 100; i++) m.step(0.05, { histamine: true, x: -1 });
  assert.equal(m.state.inflammation.origin, origin);
  assert.equal(m.state.inflammation.escaped, 8);
  assert.ok(m.state.inflammation.tracers.every((t) => t.crossed));
  assert.equal(m.state.done, true);
  const time = m.state.elapsed;
  m.step(0.05, { histamine: true });
  assert.equal(m.state.elapsed, time);
});
test("basophil stays inside the vessel in this simplified scenario", () => {
  const m = baso();
  for (let i = 0; i < 150; i++) m.step(0.05, { y: -1 });
  assert.equal(m.state.player.y, m.state.inflammation.top + m.state.player.r);
  for (let i = 0; i < 150; i++) m.step(0.05, { y: 1 });
  assert.equal(m.state.player.y, m.state.inflammation.bottom - m.state.player.r);
});
test("histamine action cannot activate other classes", () => {
  for (const cellType of ["neutrophil", "eosinophil", "monocyte", "lymphocyte"]) {
    const m = sandbox.createSimulation({ cellType });
    assert.equal(m.state.inflammation, null);
    m.step(0.05, { histamine: true });
    assert.equal(m.state.done, false);
    assert.equal(m.state.eaten, 0);
  }
});

const mono = () => sandbox.createSimulation({ cellType: "monocyte", random: () => 0.5 });
function tick(m, n, input = {}) {
  for (let i = 0; i < n; i++) m.step(0.05, input);
}
function cross(m) {
  m.state.player.x = 520;
  m.state.player.y = 263;
  m.step(0.01, { monocyte: true });
  tick(m, 25);
}
function mature(m) {
  cross(m);
  m.state.player.x = 685;
  m.state.player.y = 425;
  m.step(0.01, { monocyte: true });
  tick(m, 51);
}
test("monocyte starts in vessel with no pathogen scenario", () => {
  const m = mono();
  assert.equal(m.state.migration.stage, "blood");
  assert.equal(m.state.bacteria.length, 0);
  assert.equal(m.state.parasite, null);
  assert.equal(m.state.inflammation, null);
  assert.equal(m.state.player.r, 37);
  assert.equal(m.state.migration.debris.length, 3);
});
test("cannot bypass endothelium by movement or remote action", () => {
  const m = mono();
  tick(m, 100, { y: 1, monocyte: true });
  assert.equal(m.state.migration.stage, "blood");
  assert.equal(m.state.player.y, 263);
  assert.equal(m.state.migration.cleared, 0);
});
test("diapedesis requires local dedicated action and completes in tissue", () => {
  const m = mono();
  m.state.player.x = 520;
  m.state.player.y = 263;
  assert.ok(m.canMonoAction());
  m.step(0.05, { engulf: true, histamine: true });
  assert.equal(m.state.migration.stage, "blood");
  m.step(0.05, { monocyte: true });
  assert.equal(m.state.migration.stage, "crossing");
  tick(m, 23, { y: -1 });
  assert.equal(m.state.migration.stage, "crossing");
  assert.ok(m.state.player.y < 345);
  m.step(0.05, { y: -1 });
  assert.equal(m.state.migration.stage, "tissue");
  assert.ok(Math.abs(m.state.player.y - 345) < 1e-8);
  m.step(0.05, { y: -1 });
  assert.ok(m.state.player.y < 345 && m.state.player.y >= 337);
});
test("tissue wall remains a boundary; differentiation needs local signal", () => {
  const m = mono();
  cross(m);
  tick(m, 100, { y: -1, monocyte: true });
  assert.equal(m.state.migration.stage, "tissue");
  assert.equal(m.state.player.y, 337);
  assert.equal(m.state.migration.cleared, 0);
});
test("differentiation is timed and changes illustrative radius only on completion", () => {
  const m = mono();
  cross(m);
  m.state.player.x = 685;
  m.state.player.y = 425;
  m.step(0.01, { monocyte: true });
  assert.equal(m.state.migration.stage, "differentiating");
  tick(m, 20, { x: 1, monocyte: true });
  assert.equal(m.state.player.r, 37);
  assert.equal(m.state.player.x, 685);
  tick(m, 31);
  assert.equal(m.state.migration.stage, "macrophage");
  assert.equal(m.state.player.r, 44);
  assert.equal(m.state.cellType, "monocyte");
});
test("macrophage cleanup requires proximity and cooldown", () => {
  const m = mono();
  mature(m);
  m.step(0.01, { monocyte: true });
  assert.equal(m.state.migration.cleared, 0);
  m.state.player.x = 755;
  m.state.player.y = 410;
  m.step(0.01, { monocyte: true });
  assert.equal(m.state.migration.cleared, 1);
  m.state.player.x = 835;
  m.state.player.y = 465;
  m.step(0.01, { monocyte: true });
  assert.equal(m.state.migration.cleared, 1);
  tick(m, 15);
  m.step(0.01, { monocyte: true });
  assert.equal(m.state.migration.cleared, 2);
  assert.equal(m.state.eaten, 0);
});
test("all three distinct remnants complete cleanup and freeze simulation", () => {
  const m = mono();
  mature(m);
  for (const d of [...m.state.migration.debris]) {
    m.state.player.x = d.x;
    m.state.player.y = d.y;
    tick(m, 15);
    m.step(0.01, { monocyte: true });
  }
  assert.equal(m.state.migration.cleared, 3);
  assert.equal(m.state.migration.debris.length, 0);
  assert.equal(m.state.done, true);
  const elapsed = m.state.elapsed;
  tick(m, 10, { monocyte: true, x: 1 });
  assert.equal(m.state.elapsed, elapsed);
});
test("monocyte actions do not affect other classes", () => {
  for (const cellType of ["neutrophil", "eosinophil", "basophil", "lymphocyte"]) {
    const m = sandbox.createSimulation({ cellType });
    assert.equal(m.state.migration, null);
    assert.equal(m.canMonoAction(), false);
    m.step(0.05, { monocyte: true });
    assert.equal(m.state.done, false);
    assert.equal(m.state.eaten, 0);
  }
});

const lymph = (role) =>
  sandbox.createSimulation({ cellType: "lymphocyte", lymphRole: role, random: () => 0.5 });
function atTarget(m, id) {
  const d = m.state.lymph.targets.find((x) => x.id === id);
  m.state.player.x = d.x - m.state.player.r - d.r - 3;
  m.state.player.y = d.y;
  m.state.player.vx = m.state.player.vy = 0;
  return d;
}
test("lymphocyte has three explicit roles, invalid role fails closed", () => {
  for (const role of ["b", "cd8", "nk"]) {
    const m = lymph(role);
    assert.equal(m.state.lymph.role, role);
    assert.equal(m.state.bacteria.length, 0);
    assert.equal(m.state.parasite, null);
    assert.equal(m.state.inflammation, null);
    assert.equal(m.state.migration, null);
  }
  assert.throws(() => lymph("unknown"), /Unknown lymphocyte role/);
});
test("B activation requires local cognate antigen and assumed helper signal", () => {
  const m = lymph("b");
  m.step(0.01, { lymphocyte: true });
  assert.equal(m.state.lymph.stage, "activation");
  m.state.player.x = 380;
  m.state.player.y = 270;
  m.step(0.01, { engulf: true });
  assert.equal(m.state.lymph.stage, "activation");
  m.step(0.01, { lymphocyte: true });
  assert.equal(m.state.lymph.stage, "differentiating");
  tick(m, 20, { x: 1, lymphocyte: true });
  assert.equal(m.state.lymph.stage, "differentiating");
  assert.equal(m.state.player.x, 380);
  tick(m, 12);
  assert.equal(m.state.lymph.stage, "plasma");
  assert.equal(m.state.player.r, 32);
  assert.equal(m.state.cellType, "lymphocyte");
});
test("plasma secretion selectively binds A without destroying any antigen", () => {
  const m = lymph("b");
  m.state.player.x = 380;
  m.state.player.y = 270;
  m.step(0.01, { lymphocyte: true });
  tick(m, 32);
  m.step(0.01, { lymphocyte: true });
  assert.equal(m.state.lymph.stage, "binding");
  assert.equal(m.state.lymph.bound, 0);
  tick(m, 24, { lymphocyte: true });
  assert.equal(m.state.lymph.bound, 2);
  assert.equal(m.state.lymph.antigens.length, 3);
  assert.equal(m.state.lymph.antigens.find((a) => a.kind === "B").bound, false);
  assert.equal(m.state.done, true);
  assert.equal(m.state.eaten, 0);
});
test("CD8 requires contact and cognate peptide presented by sufficient MHC I", () => {
  const m = lymph("cd8");
  m.step(0.01, { lymphocyte: true });
  assert.equal(m.state.lymph.recognized, 0);
  for (const id of ["other", "healthy", "low-only", "low-stress"]) {
    const d = atTarget(m, id);
    m.step(0.01, { lymphocyte: true });
    assert.equal(d.apoptotic, false);
    assert.equal(m.state.done, false);
  }
  const d = atTarget(m, "match");
  m.step(0.01, { lymphocyte: true });
  assert.equal(d.apoptotic, true);
  assert.equal(m.state.lymph.recognized, 1);
  assert.equal(m.state.done, true);
});
test("NK model requires both low inhibitory signal and activating stress signal", () => {
  const m = lymph("nk");
  for (const id of ["match", "other", "healthy", "low-only"]) {
    const d = atTarget(m, id);
    m.step(0.01, { lymphocyte: true });
    assert.equal(d.apoptotic, false);
    assert.equal(m.state.done, false);
  }
  const d = atTarget(m, "low-stress");
  m.step(0.01, { lymphocyte: true });
  assert.equal(d.apoptotic, true);
  assert.equal(m.state.lymph.recognized, 1);
  assert.equal(m.state.done, true);
});
test("target collision permits contact but prevents penetration", () => {
  const m = lymph("cd8");
  const d = atTarget(m, "match");
  tick(m, 60, { x: 1 });
  assert.ok(
    Math.hypot(m.state.player.x - d.x, m.state.player.y - d.y) >= m.state.player.r + d.r - 1e-8,
  );
  assert.ok(m.canLymphAction());
});
test("role changes create independent fresh state and no shared targets", () => {
  const a = lymph("cd8");
  atTarget(a, "match");
  a.step(0.01, { lymphocyte: true });
  const b = lymph("nk");
  assert.equal(b.state.done, false);
  assert.ok(b.state.lymph.targets.every((d) => !d.apoptotic));
  assert.equal(b.state.lymph.recognized, 0);
});
test("lymphocyte action never affects other class scenarios", () => {
  for (const cellType of ["neutrophil", "eosinophil", "basophil", "monocyte"]) {
    const m = sandbox.createSimulation({ cellType });
    assert.equal(m.state.lymph, null);
    assert.equal(m.canLymphAction(), false);
    m.step(0.01, { lymphocyte: true });
    assert.equal(m.state.done, false);
    assert.equal(m.state.eaten, 0);
  }
});
