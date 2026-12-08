const CellRenderPlayer = {
  granules: Array.from({ length: 42 }, (_, i) => {
    const a = i * 2.39996,
      r = 19 * Math.sqrt((i + 0.5) / 42);
    return [Math.cos(a) * r, Math.sin(a) * r, 1 + (i % 3) * 0.22];
  }),
  draw(ctx, s, sim, sprite, t, profile) {
    const p = s.player;
    ctx.save();
    ctx.translate(p.x, p.y);
    if (
      s.lymph &&
      s.lymph.role === "b" &&
      (s.lymph.stage === "plasma" || s.lymph.stage === "binding")
    )
      this.drawPlasma(ctx, p);
    else if (s.migration && s.migration.stage === "macrophage") this.drawMacrophage(ctx, p, t);
    else if (sprite) {
      if (s.migration && s.migration.stage === "crossing") {
        ctx.save();
        ctx.scale(0.72, 1.15);
        CellRaster.draw(ctx, sprite, p, t);
        ctx.restore();
      } else CellRaster.draw(ctx, sprite, p, t);
    } else this.drawSchematic(ctx, p, t);
    if (profile.engulf || profile.degranulate) {
      ctx.beginPath();
      ctx.arc(0, 0, p.r + (profile.engulf ? 15 : profile.contactMargin), 0, Math.PI * 2);
      ctx.setLineDash([4, 5]);
      ctx.strokeStyle = p.cooldown
        ? "#e4be8b88"
        : profile.degranulate
          ? sim.inContact()
            ? "#ffe5a9"
            : "#b9efbd55"
          : "#b9efbd88";
      ctx.lineWidth = 1.4;
      ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.restore();
  },
  drawPlasma(ctx, p) {
    // Schematic plasma cell, not a relabeled WBCAtt+ lymphocyte.
    ctx.beginPath();
    ctx.ellipse(0, 0, p.r * 0.86, p.r, 0, 0, Math.PI * 2);
    ctx.fillStyle = "#aca2ce";
    ctx.strokeStyle = "#c5b9e2";
    ctx.lineWidth = 2;
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(-11, 9, 13, 15, -0.3, 0, Math.PI * 2);
    ctx.fillStyle = "#614a81";
    ctx.fill();
    ctx.beginPath();
    ctx.ellipse(8, -5, 9, 11, 0.3, 0, Math.PI * 2);
    ctx.fillStyle = "#eadce7";
    ctx.fill();
    for (let i = 0; i < 7; i++) {
      const a = (i * 2 * Math.PI) / 7;
      ctx.beginPath();
      ctx.arc(-11 + 9 * Math.cos(a), 9 + 10 * Math.sin(a), 2.6, 0, Math.PI * 2);
      ctx.fillStyle = "#3d3158";
      ctx.fill();
    }
  },
  drawMacrophage(ctx, p, t) {
    // A distinct schematic macrophage, never the source monocyte photograph.
    ctx.beginPath();
    for (let i = 0; i <= 80; i++) {
      const a = (i / 80) * Math.PI * 2,
        r = p.r * (0.88 + 0.12 * Math.sin(a * 5 + t * 2) + 0.07 * Math.cos(a * 3 - t));
      const x = r * Math.cos(a),
        y = r * Math.sin(a);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.closePath();
    ctx.fillStyle = "#b9ccae";
    ctx.strokeStyle = "#789a81";
    ctx.lineWidth = 2;
    ctx.fill();
    ctx.stroke();
    ctx.save();
    ctx.clip();
    ctx.beginPath();
    ctx.ellipse(-11, 1, 16, 22, -0.45, 0, Math.PI * 2);
    ctx.fillStyle = "#746182";
    ctx.fill();
    for (const [x, y, r] of [
      [15, -14, 8],
      [21, 12, 10],
      [-18, 23, 6],
      [1, -28, 5],
    ]) {
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = "#92af97";
      ctx.fill();
      ctx.strokeStyle = "#799783";
      ctx.stroke();
    }
    ctx.restore();
  },
  drawSchematic(ctx, p, t) {
    const moving = Math.hypot(p.vx, p.vy) > 6,
      angle = moving ? Math.atan2(p.vy, p.vx) : 0,
      amp = moving ? 3.5 : 1.1;
    ctx.beginPath();
    for (let i = 0; i <= 64; i++) {
      const a = (i / 64) * Math.PI * 2,
        r =
          p.r +
          amp * Math.sin(3 * a + t * 6) +
          amp * 0.65 * Math.cos(5 * a - t * 4) +
          (moving ? 4 * Math.max(0, Math.cos(a - angle)) : 0);
      const x = r * Math.cos(a),
        y = r * Math.sin(a);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.closePath();
    ctx.fillStyle = p.digestion > 0 ? "#ead6cd" : "#ddc1de";
    ctx.strokeStyle = "#bb94c5";
    ctx.lineWidth = 2;
    ctx.fill();
    ctx.stroke();
    ctx.save();
    ctx.clip();
    for (const [x, y, r] of this.granules) {
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fillStyle = "#b78bb5";
      ctx.fill();
    }
    ctx.translate(Math.sin(t * 3) * 1.5, Math.cos(t * 2.6));
    ctx.rotate(Math.sin(t * 2) * 0.12);
    ctx.strokeStyle = "#754785";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(-9, -9);
    ctx.lineTo(9, -3);
    ctx.lineTo(0, 12);
    ctx.stroke();
    for (const [x, y, rx, ry, a] of [
      [-10, -9, 8, 10, -0.3],
      [9, -4, 8, 10, 0.4],
      [0, 12, 8, 8, 0],
    ]) {
      ctx.beginPath();
      ctx.ellipse(x, y, rx, ry, a, 0, Math.PI * 2);
      ctx.fillStyle = "#754785";
      ctx.fill();
    }
    ctx.restore();
  },
};
CellLoader.define(["cell-raster.js"]);
