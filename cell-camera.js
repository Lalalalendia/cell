/* Pure view transforms; never change simulation geometry. */
(function (root) {
  "use strict";
  const WORLD = Object.freeze({ width: 960, height: 540 }),
    MODES = Object.freeze(["auto", "overview", "close"]);
  const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n));
  function view(mode, narrow, p) {
    if (!MODES.includes(mode) || !Number.isFinite(p.x) || !Number.isFinite(p.y))
      throw Error("Invalid camera input");
    const close = mode === "close" || (mode === "auto" && narrow);
    const width = close && narrow ? 540 : 960,
      height = close && narrow ? 600 : 540,
      scale = close ? 1.8 : 1;
    const visibleWidth = width / scale,
      visibleHeight = height / scale;
    return {
      width,
      height,
      scale,
      x: clamp(p.x - visibleWidth / 2, 0, WORLD.width - visibleWidth),
      y: clamp(p.y - visibleHeight / 2, 0, WORLD.height - visibleHeight),
      visibleWidth,
      visibleHeight,
      close,
    };
  }
  function worldToScreen(c, x, y) {
    return { x: (x - c.x) * c.scale, y: (y - c.y) * c.scale };
  }
  function screenToWorld(c, x, y) {
    return {
      x: clamp(c.x + x / c.scale, 0, WORLD.width),
      y: clamp(c.y + y / c.scale, 0, WORLD.height),
    };
  }
  function pointer(c, r, x, y) {
    if (!(r.width > 0 && r.height > 0)) throw Error("Empty canvas bounds");
    return screenToWorld(
      c,
      ((x - r.left) * c.width) / r.width,
      ((y - r.top) * c.height) / r.height,
    );
  }
  // Geometry only: no mutation of the camera, player or target.
  function edgeMarker(c, player, target, radius = 0) {
    if (!c.close || !target) return null;
    const goal = worldToScreen(c, target.x, target.y);
    const r = Math.max(0, radius) * c.scale;
    if (
      goal.x + r >= 0 &&
      goal.x - r <= c.width &&
      goal.y + r >= 0 &&
      goal.y - r <= c.height
    )
      return null;
    const from = worldToScreen(c, player.x, player.y);
    const dx = goal.x - from.x,
      dy = goal.y - from.y;
    const pad = 32;
    const x = clamp(from.x, pad, c.width - pad),
      y = clamp(from.y, pad, c.height - pad);
    const tx = dx > 0 ? (c.width - pad - x) / dx : dx < 0 ? (pad - x) / dx : Infinity;
    const ty = dy > 0 ? (c.height - pad - y) / dy : dy < 0 ? (pad - y) / dy : Infinity;
    const t = Math.min(tx, ty);
    return { x: x + dx * t, y: y + dy * t, angle: Math.atan2(dy, dx) };
  }
  function backdrop(seed, count, bounds) {
    let n = seed >>> 0;
    const rnd = () => (n = (Math.imul(n, 1664525) + 1013904223) >>> 0) / 4294967296;
    return Array.from({ length: count }, () => {
      const radius = 9 + rnd() * 7;
      return {
        x: bounds.x + radius + rnd() * (bounds.width - 2 * radius),
        y: bounds.y + radius + rnd() * (bounds.height - 2 * radius),
        radius,
        tilt: rnd() * Math.PI,
        aspect: 0.66 + rnd() * 0.23,
        tone: rnd(),
      };
    });
  }
  const api = { WORLD, MODES, view, worldToScreen, screenToWorld, pointer, edgeMarker, backdrop };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CellCamera = api;
})(typeof globalThis === "undefined" ? this : globalThis);
