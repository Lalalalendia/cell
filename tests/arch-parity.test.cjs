const { test } = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const { execFileSync } = require("node:child_process");
const { loadGame } = require("./load-game.cjs");
const baseline = "c2df24bc0bcbca480e81c6766bb113d46fe97f17";
const html = execFileSync("git", ["show", baseline + ":index.html"], { encoding: "utf8" });
const old = { CellTypes: require("../cell-types.js") };
vm.createContext(old);
vm.runInContext(html.match(/<script id="simulation">([\s\S]*?)<\/script>/)[1], old);
const current = loadGame();
function rng() {
  let seed = 123456;
  return () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
}
function action(state, frame) {
  const input = {
    x: Math.sin(frame * 0.037),
    y: Math.cos(frame * 0.051),
    engulf: true,
    degranulate: true,
    histamine: true,
    monocyte: frame % 4 === 0,
    lymphocyte: frame % 4 === 0,
  };
  if (frame === 80 && state.parasite) {
    state.player.x = 587;
    state.player.y = 220;
  }
  if (frame === 80 && state.inflammation) {
    state.player.x = 560;
    state.player.y = 270;
  }
  if (state.migration && [80, 160, 240, 320, 400].includes(frame)) {
    const coords = {
      80: [520, 263],
      160: [685, 425],
      240: [755, 410],
      320: [835, 465],
      400: [900, 375],
    }[frame];
    [state.player.x, state.player.y] = coords;
  }
  if (frame === 80 && state.lymph) {
    const l = state.lymph;
    [state.player.x, state.player.y] =
      l.role === "b" ? [380, 270] : l.role === "cd8" ? [401, 150] : [701, 390];
  }
  if (frame > 80 && state.behavior !== "neutrophil") {
    input.x = 0;
    input.y = 0;
  }
  if (state.behavior === "neutrophil") state.auto = true;
  return input;
}
for (const [cellType, lymphRole] of [
  ["neutrophil"],
  ["eosinophil"],
  ["basophil"],
  ["monocyte"],
  ["lymphocyte", "b"],
  ["lymphocyte", "cd8"],
  ["lymphocyte", "nk"],
]) {
  test("ARCH02 deterministic parity " + cellType + " " + (lymphRole || ""), () => {
    const a = old.createSimulation({ cellType, lymphRole, random: rng() }),
      b = current.createSimulation({ cellType, lymphRole, random: rng() });
    assert.equal(JSON.stringify(a.state), JSON.stringify(b.state));
    for (let frame = 0; frame < 800; frame++) {
      const ia = action(a.state, frame),
        ib = action(b.state, frame);
      a.step(0.05, ia);
      b.step(0.05, ib);
      assert.equal(JSON.stringify(a.state), JSON.stringify(b.state), "frame " + frame);
      for (const name of [
        "inContact",
        "canReleaseHistamine",
        "canMonoAction",
        "nearLymphTarget",
        "canLymphAction",
      ])
        assert.equal(
          JSON.stringify(a[name]()),
          JSON.stringify(b[name]()),
          name + " frame " + frame,
        );
    }
  });
}
