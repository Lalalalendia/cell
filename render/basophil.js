const CellRenderBasophil = {
  draw(ctx, s, drawRBC, basoRBC) {
    const inf = s.inflammation,
      a = inf.allergen;
    ctx.save();
    ctx.fillStyle = "#56333b";
    ctx.fillRect(0, inf.top, 960, inf.bottom - inf.top);
    drawRBC(ctx, basoRBC);
    for (const wall of [inf.top, inf.bottom]) {
      for (let x = 0; x < 960; x += 48) {
        const local = inf.released && x > 450 && x < 765;
        ctx.fillStyle = local ? "#e6bb86" : "#b48185";
        ctx.fillRect(x + 2, wall - 7, local ? 34 : 44, 14);
      }
    }
    ctx.fillStyle = "#d4e5e9";
    ctx.font = "16px system-ui";
    ctx.textAlign = "left";
    ctx.fillText("Ткань", 22, 60);
    ctx.fillText("Просвет сосуда", 22, inf.top + 27);
    ctx.fillText(
      "Стенка сосуда: " + (inf.released ? "проницаемость повышена" : "исходное состояние"),
      22,
      inf.bottom + 35,
    );
    this.drawAllergen(ctx, a);
    if (inf.released) this.drawRelease(ctx, inf);
    for (const t of inf.tracers) {
      const wall = t.side < 0 ? inf.top : inf.bottom,
        y = wall + t.side * (-16 + t.progress * 80);
      ctx.beginPath();
      ctx.arc(t.x, y, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = t.crossed ? "#bcebf9" : "#88c3d9";
      ctx.fill();
    }
    ctx.textAlign = "right";
    ctx.fillStyle = "#d4e5e9";
    ctx.fillText("Голубые точки — условные маркеры выхода жидкости", 938, 492);
    ctx.restore();
  },
  drawAllergen(ctx, a) {
    ctx.beginPath();
    ctx.arc(a.x, a.y, a.radius + 18, 0, Math.PI * 2);
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = "#e7d59f";
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    for (let i = 0; i < 12; i++) {
      const t = (i * Math.PI) / 6,
        r = i % 2 ? a.radius * 0.55 : a.radius;
      const x = a.x + r * Math.cos(t),
        y = a.y + r * Math.sin(t);
      i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
    }
    ctx.closePath();
    ctx.fillStyle = "#e3ba69";
    ctx.fill();
    ctx.fillStyle = "#f1e0b0";
    ctx.textAlign = "center";
    ctx.fillText("Аллерген", a.x, a.y - 40);
  },
  drawRelease(ctx, inf) {
    if (inf.released) {
      const g = ctx.createRadialGradient(
        inf.origin.x,
        inf.origin.y,
        0,
        inf.origin.x,
        inf.origin.y,
        170,
      );
      g.addColorStop(0, "rgba(239,185,107,.18)");
      g.addColorStop(1, "rgba(239,185,107,0)");
      ctx.fillStyle = g;
      ctx.fillRect(inf.origin.x - 170, inf.origin.y - 170, 340, 340);
      for (let i = 0; i < 16; i++) {
        const angle = i * 2.39996,
          r = 20 + Math.min(inf.time * 65, 100) * (1 + (i % 3) * 0.15);
        ctx.beginPath();
        ctx.arc(
          inf.origin.x + Math.cos(angle) * r,
          inf.origin.y + Math.sin(angle) * r,
          2.4,
          0,
          Math.PI * 2,
        );
        ctx.fillStyle = "#f1c778";
        ctx.fill();
      }
    }
  },
};
CellLoader.define([]);
