const CellSimulation = {
  create(opts = {}) {
    const width = 960,
      height = 540,
      random = opts.random || Math.random;
    const cell = CellTypes.get(opts.cellType || "neutrophil"),
      behavior = CellTypes.BEHAVIORS[cell.behavior];
    const scenario =
      {
        neutrophil: CellNeutrophil,
        eosinophil: CellEosinophil,
        basophil: CellBasophil,
        monocyte: CellMonocyte,
        lymphocyte: CellLymphocyte,
      }[cell.behavior] || {};
    const state = {
      width,
      height,
      cellType: cell.id,
      behavior: cell.behavior,
      targetCount: behavior.targetCount,
      player: { x: 120, y: 270, r: cell.gameRadius, vx: 0, vy: 0, cooldown: 0, digestion: 0 },
      target: null,
      auto: false,
      eaten: 0,
      elapsed: 0,
      done: false,
      bacteria: [],
      parasite: null,
      inflammation: null,
      migration: null,
      lymph: null,
    };
    const focus = { x: 720, y: 270 };
    scenario.initialize?.(state, behavior, opts, focus, random);
    return {
      state,
      focus,
      step: (dt, input = {}) => this.step(state, behavior, scenario, dt, input),
      inContact: () => scenario.inContact?.(state, behavior) ?? false,
      canReleaseHistamine: () => scenario.canReleaseHistamine?.(state, behavior) ?? false,
      canMonoAction: () => scenario.canMonoAction?.(state, behavior) ?? false,
      nearLymphTarget: () => scenario.nearLymphTarget?.(state, behavior) ?? null,
      canLymphAction: () => scenario.canLymphAction?.(state, behavior) ?? false,
    };
  },
  move(state, behavior, scenario, dt, input) {
    const { width, height, player: p } = state,
      clamp = CellMath.clamp;
    let dx = Number.isFinite(input.x) ? input.x : 0,
      dy = Number.isFinite(input.y) ? input.y : 0;
    if (!dx && !dy) {
      let t = state.target;
      if (state.auto && behavior.chemotaxis) {
        t = scenario.closest(state);
      }
      if (t) {
        const d = Math.hypot(t.x - p.x, t.y - p.y);
        if (d > 4) {
          dx = (t.x - p.x) / d;
          dy = (t.y - p.y) / d;
        }
      }
    }
    const l = Math.hypot(dx, dy),
      scale = l > 1 ? 1 / l : 1;
    const speed = p.digestion > 0 ? behavior.digestionSpeed : behavior.speed;
    const ease = 1 - Math.exp(-dt * 12);
    p.vx += (dx * scale * speed - p.vx) * ease;
    p.vy += (dy * scale * speed - p.vy) * ease;
    p.x = clamp(p.x + p.vx * dt, p.r, width - p.r);
    p.y = clamp(p.y + p.vy * dt, p.r, height - p.r);
  },
  step(state, behavior, scenario, dt, input) {
    if (!Number.isFinite(dt) || dt <= 0 || state.done) return;
    dt = Math.min(dt, 0.05);
    state.elapsed += dt;
    const p = state.player;
    p.cooldown = Math.max(0, p.cooldown - dt);
    p.digestion = Math.max(0, p.digestion - dt);
    if (scenario.beforeMove?.(state, behavior, dt)) return;
    this.move(state, behavior, scenario, dt, input);
    scenario.step?.(state, behavior, dt, input);
  },
};
CellLoader.define([
  "cell-types.js",
  "game/math.js",
  "game/scenarios/neutrophil.js",
  "game/scenarios/eosinophil.js",
  "game/scenarios/basophil.js",
  "game/scenarios/monocyte.js",
  "game/scenarios/lymphocyte.js",
]);
