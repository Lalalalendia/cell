const CellBasophil = {
  initialize(state) {
    state.inflammation = {
      allergen: { x: 600, y: 270, radius: 14 },
      top: 150,
      bottom: 390,
      released: false,
      time: 0,
      escaped: 0,
      origin: null,
      tracers: Array.from({ length: 8 }, (_, i) => ({
        x: 495 + i * 30,
        side: i % 2 === 0 ? -1 : 1,
        delay: 0.18 * i,
        progress: 0,
        crossed: false,
      })),
    };
  },
  canReleaseHistamine(state, behavior) {
    const inf = state.inflammation,
      p = state.player;
    if (!inf || inf.released) return false;
    return (
      Math.hypot(p.x - inf.allergen.x, p.y - inf.allergen.y) <=
      p.r + inf.allergen.radius + behavior.activationMargin
    );
  },
  step(state, behavior, dt, input) {
    const p = state.player,
      clamp = CellMath.clamp;
    const inf = state.inflammation;
    p.y = clamp(p.y, inf.top + p.r, inf.bottom - p.r);
    if ((p.y === inf.top + p.r && p.vy < 0) || (p.y === inf.bottom - p.r && p.vy > 0)) p.vy = 0;
    if (behavior.histamine && input.histamine && this.canReleaseHistamine(state, behavior)) {
      inf.released = true;
      inf.origin = { x: p.x, y: p.y };
      inf.time = 0;
    }
    if (inf.released) {
      inf.time = Math.min(behavior.observationSeconds, inf.time + dt);
      for (const t of inf.tracers) {
        t.progress = clamp((inf.time - t.delay) * 0.65, 0, 1);
        t.crossed = t.progress >= 0.2;
      }
      inf.escaped = inf.tracers.filter((t) => t.crossed).length;
      if (inf.time >= behavior.observationSeconds && inf.escaped === inf.tracers.length)
        state.done = true;
    }
  },
};
CellLoader.define(["game/math.js"]);
