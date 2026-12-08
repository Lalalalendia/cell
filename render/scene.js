const CellScene = {
  backdrops() {
    const tissueRBC = CellCamera.backdrop(32021, 35, { x: 0, y: 0, width: 960, height: 540 }),
      monoRBC = CellCamera.backdrop(32022, 24, { x: 0, y: 110, width: 960, height: 180 }),
      basoRBC = CellCamera.backdrop(32023, 23, { x: 0, y: 160, width: 960, height: 220 });
    return { tissueRBC, monoRBC, basoRBC };
  },
  drawRBC(ctx, list) {
    for (const d of list) {
      ctx.save();
      ctx.translate(d.x, d.y);
      ctx.rotate(d.tilt);
      ctx.beginPath();
      ctx.ellipse(0, 0, d.radius, d.radius * d.aspect, 0, 0, Math.PI * 2);
      ctx.fillStyle = d.tone < 0.5 ? "#86565d" : "#956169";
      ctx.fill();
      ctx.beginPath();
      ctx.ellipse(0, 0, d.radius * 0.47, d.radius * d.aspect * 0.43, 0, 0, Math.PI * 2);
      ctx.fillStyle = "#b17b7c";
      ctx.fill();
      ctx.restore();
    }
  },
  draw(app, t, profile) {
    const { canvas, ctx, sim, sprite, cameraMode, viewInfo, narrowView, backdrops } = app,
      s = sim.state,
      p = s.player;
    const v = (app.viewCamera = CellCamera.view(cameraMode.value, narrowView.matches, p));
    if (canvas.width !== v.width || canvas.height !== v.height) {
      canvas.width = v.width;
      canvas.height = v.height;
    }
    const info = v.close
      ? "Крупный план · камера следует за клеткой"
      : "Всё поле · исходный масштаб";
    if (viewInfo.textContent !== info) viewInfo.textContent = info;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.save();
    ctx.setTransform(v.scale, 0, 0, v.scale, -v.x * v.scale, -v.y * v.scale);
    ctx.fillStyle = "#29393d";
    ctx.fillRect(0, 0, 960, 540);
    if (!s.inflammation && !s.migration && !s.lymph) this.drawRBC(ctx, backdrops.tissueRBC);
    if (s.lymph) CellRenderLymphocyte.draw(ctx, s, profile);
    if (s.migration) CellRenderMonocyte.draw(ctx, s, this.drawRBC, backdrops.monoRBC);
    if (s.inflammation) CellRenderBasophil.draw(ctx, s, this.drawRBC, backdrops.basoRBC);
    CellRenderNeutrophil.draw(ctx, s);
    if (s.parasite) CellRenderEosinophil.draw(ctx, s, p);
    if (s.target && !s.auto) {
      ctx.beginPath();
      ctx.arc(s.target.x, s.target.y, 6, 0, Math.PI * 2);
      ctx.strokeStyle = "#e2edda88";
      ctx.stroke();
    }
    CellRenderPlayer.draw(ctx, s, sim, sprite, t, profile);
    ctx.restore();
    if (s.done && !s.inflammation && !s.migration && !s.lymph) this.drawComplete(ctx, canvas, s);
  },
  drawComplete(ctx, canvas, s) {
    ctx.fillStyle = "#101d24cc";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#e9f5dd";
    ctx.textAlign = "center";
    ctx.font = "bold 30px system-ui";
    ctx.fillText(
      s.parasite ? "Цель сценария достигнута" : "Очаг очищен",
      canvas.width / 2,
      canvas.height / 2 - 12,
      canvas.width - 30,
    );
    ctx.font = "18px system-ui";
    ctx.fillText(
      "Учебный сценарий завершён",
      canvas.width / 2,
      canvas.height / 2 + 28,
      canvas.width - 30,
    );
  },
};
CellLoader.define([
  "cell-camera.js",
  "render/player.js",
  "render/neutrophil.js",
  "render/eosinophil.js",
  "render/basophil.js",
  "render/monocyte.js",
  "render/lymphocyte.js",
]);
