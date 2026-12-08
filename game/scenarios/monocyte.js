const CellMonocyte = {
  initialize(state) {
    state.migration = {
      stage: "blood",
      top: 100,
      wall: 300,
      gateX: 520,
      signal: { x: 685, y: 425, r: 32 },
      timer: 0,
      crossFrom: 0,
      cleared: 0,
      debris: [
        { id: 0, x: 755, y: 410 },
        { id: 1, x: 835, y: 465 },
        { id: 2, x: 900, y: 375 },
      ],
    };
    if (state.migration) state.player.y = 220;
  },
  nearestDebris(state) {
    const m = state.migration,
      p = state.player;
    if (!m) return null;
    return m.debris.reduce(
      (best, d) =>
        !best || Math.hypot(d.x - p.x, d.y - p.y) < Math.hypot(best.x - p.x, best.y - p.y)
          ? d
          : best,
      null,
    );
  },
  canMonoAction(state, behavior) {
    const m = state.migration,
      p = state.player;
    if (!m || state.done) return false;
    if (m.stage === "blood")
      return Math.abs(p.x - m.gateX) <= 42 && Math.abs(p.y - (m.wall - p.r)) <= 12;
    if (m.stage === "tissue") return Math.hypot(p.x - m.signal.x, p.y - m.signal.y) <= m.signal.r;
    if (m.stage === "macrophage") {
      const d = this.nearestDebris(state);
      return (
        !!d && p.cooldown <= 0 && Math.hypot(p.x - d.x, p.y - d.y) <= p.r + behavior.debrisMargin
      );
    }
    return false;
  },
  beforeMove(state, behavior, dt) {
    const { migration: m, player: p, width, height } = state,
      clamp = CellMath.clamp;
    if (m && (m.stage === "crossing" || m.stage === "differentiating")) {
      const crossing = m.stage === "crossing",
        duration = crossing ? behavior.crossingSeconds : behavior.differentiationSeconds;
      m.timer = Math.min(duration, m.timer + dt);
      p.vx = p.vy = 0;
      state.target = null;
      if (crossing) {
        p.x = m.gateX;
        p.y = m.crossFrom + ((m.wall + p.r + 8 - m.crossFrom) * m.timer) / duration;
      }
      if (m.timer >= duration - 1e-9) {
        m.stage = crossing ? "tissue" : "macrophage";
        m.timer = 0;
        if (!crossing) {
          p.r = behavior.macrophageRadius;
          p.y = clamp(p.y, m.wall + p.r, height - p.r);
          p.x = clamp(p.x, p.r, width - p.r);
        }
      }
      return true;
    }
    return false;
  },
  step(state, behavior, dt, input) {
    const { migration: m, player: p, height } = state,
      clamp = CellMath.clamp;
    const low = m.stage === "blood" ? m.top + p.r : m.wall + p.r,
      high = m.stage === "blood" ? m.wall - p.r : height - p.r;
    p.y = clamp(p.y, low, high);
    if ((p.y === low && p.vy < 0) || (p.y === high && p.vy > 0)) p.vy = 0;
    if (behavior.monocyte && input.monocyte && this.canMonoAction(state, behavior)) {
      if (m.stage === "blood") {
        m.stage = "crossing";
        m.timer = 0;
        m.crossFrom = p.y;
        p.x = m.gateX;
        p.vx = p.vy = 0;
        state.target = null;
      } else if (m.stage === "tissue") {
        m.stage = "differentiating";
        m.timer = 0;
        p.vx = p.vy = 0;
        state.target = null;
      } else if (m.stage === "macrophage") {
        const d = this.nearestDebris(state);
        m.debris = m.debris.filter((v) => v.id !== d.id);
        m.cleared++;
        p.cooldown = behavior.cooldown;
        p.digestion = behavior.digestion;
        state.done = m.debris.length === 0;
      }
    }
  },
};
CellLoader.define(["game/math.js"]);
