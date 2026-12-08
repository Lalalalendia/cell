const CellEosinophil = {
  initialize(state, behavior) {
    state.parasite = {
      points: [
        { x: 640, y: 220 },
        { x: 690, y: 184 },
        { x: 750, y: 225 },
        { x: 790, y: 298 },
        { x: 850, y: 275 },
      ],
      radius: 24,
      health: 100,
      bursts: behavior.bursts,
      flash: 0,
      hit: null,
    };
  },
  closestPoint(state, x, y) {
    const clamp = CellMath.clamp;
    const worm = state.parasite;
    if (!worm) return null;
    let best = null;
    for (let i = 1; i < worm.points.length; i++) {
      const a = worm.points[i - 1],
        b = worm.points[i],
        dx = b.x - a.x,
        dy = b.y - a.y;
      const t = clamp(((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy), 0, 1);
      const px = a.x + dx * t,
        py = a.y + dy * t,
        d = Math.hypot(x - px, y - py);
      if (!best || d < best.distance) best = { x: px, y: py, distance: d };
    }
    return best;
  },
  inContact(state, behavior) {
    if (!state.parasite) return false;
    const p = state.player,
      c = this.closestPoint(state, p.x, p.y);
    return c.distance <= p.r + state.parasite.radius + behavior.contactMargin + 1e-6;
  },
  step(state, behavior, dt, input) {
    const { width, height, player: p } = state,
      clamp = CellMath.clamp;
    const worm = state.parasite,
      nearest = this.closestPoint(state, p.x, p.y),
      minDist = p.r + worm.radius;
    if (nearest.distance < minDist) {
      const nx = nearest.distance > 1e-8 ? (p.x - nearest.x) / nearest.distance : -1,
        ny = nearest.distance > 1e-8 ? (p.y - nearest.y) / nearest.distance : 0;
      p.x = clamp(nearest.x + nx * minDist, p.r, width - p.r);
      p.y = clamp(nearest.y + ny * minDist, p.r, height - p.r);
      const inward = p.vx * nx + p.vy * ny;
      if (inward < 0) {
        p.vx -= nx * inward;
        p.vy -= ny * inward;
      }
    }
    worm.flash = Math.max(0, worm.flash - dt);
    if (
      behavior.degranulate &&
      input.degranulate &&
      p.cooldown <= 0 &&
      worm.bursts > 0 &&
      this.inContact(state, behavior)
    ) {
      const hit = this.closestPoint(state, p.x, p.y),
        dx = p.x - hit.x,
        dy = p.y - hit.y,
        d = Math.hypot(dx, dy) || 1;
      worm.hit = { x: hit.x + (dx / d) * worm.radius, y: hit.y + (dy / d) * worm.radius };
      worm.health = Math.max(0, worm.health - behavior.burstDamage);
      worm.bursts--;
      worm.flash = 0.5;
      p.cooldown = behavior.cooldown;
      state.done = worm.health === 0;
    }
  },
};
CellLoader.define(["game/math.js"]);
