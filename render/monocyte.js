const CellRenderMonocyte = {
  draw(ctx, s, drawRBC, monoRBC) {
    const m = s.migration;
    ctx.save();
    ctx.fillStyle = "#56333b";
    ctx.fillRect(0, m.top, 960, m.wall - m.top);
    drawRBC(ctx, monoRBC);
    for (const wall of [m.top, m.wall]) {
      for (let x = 0; x < 960; x += 40) {
        const gate = wall === m.wall && Math.abs(x + 20 - m.gateX) < 42;
        ctx.fillStyle = gate ? "#d7c68c" : "#b48185";
        const opened = gate && m.stage === "crossing";
        if (!opened) ctx.fillRect(x + 2, wall - 7, 36, 14);
      }
    }
    ctx.fillStyle = "#d4e5e9";
    ctx.font = "16px system-ui";
    ctx.textAlign = "left";
    ctx.fillText("Просвет сосуда", 22, 125);
    ctx.fillText("Ткань", 22, 340);
    ctx.textAlign = "center";
    ctx.fillStyle = "#e7d59f";
    ctx.fillText("Участок диапедеза", m.gateX, m.wall - 63);
    ctx.setLineDash([5, 4]);
    ctx.strokeStyle = "#e7d59f";
    ctx.strokeRect(m.gateX - 42, m.wall - 49, 84, 38);
    ctx.setLineDash([]);
    const g = ctx.createRadialGradient(m.signal.x, m.signal.y, 0, m.signal.x, m.signal.y, 70);
    g.addColorStop(0, "rgba(108,192,171,.32)");
    g.addColorStop(1, "rgba(108,192,171,0)");
    ctx.fillStyle = g;
    ctx.fillRect(m.signal.x - 70, m.signal.y - 70, 140, 140);
    ctx.beginPath();
    ctx.arc(m.signal.x, m.signal.y, m.signal.r, 0, Math.PI * 2);
    ctx.strokeStyle = "#8cd2ba";
    ctx.stroke();
    ctx.fillStyle = "#c1e8d8";
    ctx.fillText("Тканевые сигналы", m.signal.x, m.signal.y + 65);
    for (const d of m.debris) {
      ctx.beginPath();
      ctx.moveTo(d.x - 9, d.y - 5);
      ctx.lineTo(d.x + 1, d.y - 10);
      ctx.lineTo(d.x + 9, d.y + 1);
      ctx.lineTo(d.x + 3, d.y + 9);
      ctx.lineTo(d.x - 8, d.y + 5);
      ctx.closePath();
      ctx.fillStyle = "#af95b3";
      ctx.fill();
      ctx.strokeStyle = "#dcc6de";
      ctx.stroke();
    }
    ctx.textAlign = "right";
    ctx.fillStyle = "#e0cfe4";
    ctx.fillText("Клеточные остатки: " + m.debris.length, 938, 520);
    ctx.restore();
  },
};
CellLoader.define([]);
