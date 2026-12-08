const CellRenderNeutrophil = {
  draw(ctx, s) {
    for (const b of s.bacteria) {
      const g = ctx.createRadialGradient(b.x, b.y, 1, b.x, b.y, 105);
      g.addColorStop(0, "rgba(155,205,105,.085)");
      g.addColorStop(1, "rgba(155,205,105,0)");
      ctx.fillStyle = g;
      ctx.fillRect(b.x - 105, b.y - 105, 210, 210);
    }
    for (const b of s.bacteria) {
      ctx.save();
      ctx.translate(b.x, b.y);
      ctx.rotate(b.phase);
      ctx.beginPath();
      ctx.roundRect(-10, -4.5, 20, 9, 4.5);
      ctx.fillStyle = "#9ed47c";
      ctx.fill();
      ctx.strokeStyle = "#4b7847";
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(10, 0);
      ctx.quadraticCurveTo(16, -9, 21, 0);
      ctx.strokeStyle = "#9ed47c";
      ctx.stroke();
      ctx.restore();
    }
  },
};
CellLoader.define([]);
