const CellRenderEosinophil = {
  draw(ctx, s, p) {
    const w = s.parasite;
    ctx.save();
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.beginPath();
    w.points.forEach((v, i) => (i ? ctx.lineTo(v.x, v.y) : ctx.moveTo(v.x, v.y)));
    ctx.strokeStyle = "#694b37";
    ctx.lineWidth = w.radius * 2 + 5;
    ctx.stroke();
    ctx.strokeStyle = w.flash > 0 ? "#ec9d77" : "#cead79";
    ctx.lineWidth = w.radius * 2;
    ctx.stroke();
    ctx.strokeStyle = "#e7c994";
    ctx.lineWidth = 4;
    ctx.stroke();
    for (const v of w.points) {
      ctx.fillStyle = "#755837";
      ctx.beginPath();
      ctx.arc(v.x, v.y, 4, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.fillStyle = "#e9e5d7";
    ctx.font = "16px system-ui";
    ctx.textAlign = "center";
    ctx.fillText("Условная модель гельминта", 745, 136);
    ctx.fillStyle = "#19282d";
    ctx.fillRect(655, 145, 180, 12);
    ctx.fillStyle = "#bd9865";
    ctx.fillRect(655, 145, (180 * w.health) / 100, 12);
    ctx.font = "13px system-ui";
    ctx.fillStyle = "#edf3f4";
    ctx.fillText("Целостность " + w.health + "%", 745, 175);
    if (w.hit && w.flash > 0) {
      for (let i = 0; i < 16; i++) {
        const f = (i + 1) / 17,
          j = Math.sin(i * 2.7) * 7;
        ctx.beginPath();
        ctx.arc(p.x + (w.hit.x - p.x) * f + j, p.y + (w.hit.y - p.y) * f - j, 2.4, 0, Math.PI * 2);
        ctx.fillStyle = "#ffc49c";
        ctx.fill();
      }
    }
    ctx.restore();
  },
};
CellLoader.define([]);
