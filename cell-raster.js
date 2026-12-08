/* Raster appearance is independent from simulation and cell class. */
(function (root) {
  "use strict";
  function pose(vx, vy, t) {
    const speed = Math.hypot(vx, vy),
      effort = Math.min(1, speed / 125);
    const stretch = 1 + effort * (0.08 + 0.035 * Math.sin(t * 7));
    return { angle: speed > 1e-3 ? Math.atan2(vy, vx) : 0, stretch, squeeze: 1 / stretch };
  }
  function dimensions(width, height, r) {
    if (!(width > 0 && height > 0 && r > 0)) throw Error("Invalid sprite dimensions");
    const scale = (2 * r) / Math.max(width, height);
    return { width: width * scale, height: height * scale };
  }
  function draw(ctx, image, player, t) {
    const d = dimensions(
      image.naturalWidth || image.width,
      image.naturalHeight || image.height,
      player.r,
    );
    const p = pose(player.vx, player.vy, t);
    ctx.save();
    // Rotate the deformation axes, not the resting sprite.
    ctx.rotate(p.angle);
    ctx.scale(p.stretch, p.squeeze);
    ctx.rotate(-p.angle);
    ctx.drawImage(image, -d.width / 2, -d.height / 2, d.width, d.height);
    ctx.restore();
  }
  const api = { pose, dimensions, draw };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CellRaster = api;
})(typeof globalThis === "undefined" ? this : globalThis);
