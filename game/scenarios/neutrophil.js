const CellNeutrophil = {
  initialize(state, behavior, opts, focus, random) {
    for (let i = 0; i < behavior.targetCount; i++) {
      const a = 2 * Math.PI * random(),
        r = 25 + 140 * random();
      state.bacteria.push({
        id: i,
        x: focus.x + Math.cos(a) * r,
        y: focus.y + Math.sin(a) * r,
        phase: random() * Math.PI * 2,
      });
    }
  },
  closest(state) {
    const p = state.player;
    return state.bacteria.reduce(
      (best, b) =>
        !best || Math.hypot(b.x - p.x, b.y - p.y) < Math.hypot(best.x - p.x, best.y - p.y)
          ? b
          : best,
      null,
    );
  },
  step(state, behavior, dt, input) {
    const { width, height, player: p } = state,
      clamp = CellMath.clamp;
    for (const b of state.bacteria) {
      b.phase += dt * 0.65;
      b.x = clamp(b.x + Math.cos(b.phase) * 9 * dt, 35, width - 35);
      b.y = clamp(b.y + Math.sin(b.phase) * 9 * dt, 35, height - 35);
    }
    if (behavior.engulf && input.engulf && p.cooldown <= 0) {
      const closest = state.bacteria.reduce(
        (best, b) =>
          !best || Math.hypot(b.x - p.x, b.y - p.y) < Math.hypot(best.x - p.x, best.y - p.y)
            ? b
            : best,
        null,
      );
      if (closest && Math.hypot(closest.x - p.x, closest.y - p.y) <= p.r + behavior.engulfMargin) {
        state.bacteria = state.bacteria.filter((b) => b.id !== closest.id);
        state.eaten++;
        p.cooldown = behavior.cooldown;
        p.digestion = behavior.digestion;
        state.done = state.bacteria.length === 0;
      }
    }
  },
};
CellLoader.define(["game/math.js"]);
