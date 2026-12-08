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
  nearest(p, candidates) {
    return candidates.reduce(
      (best, t) =>
        !best || Math.hypot(t.x - p.x, t.y - p.y) < Math.hypot(best.x - p.x, best.y - p.y)
          ? t
          : best,
      null,
    );
  },
  nearestPathPoint(p, points) {
    const projections = [];
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1],
        b = points[i],
        dx = b.x - a.x,
        dy = b.y - a.y;
      const t = Math.max(
        0,
        Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1)),
      );
      projections.push({ x: a.x + dx * t, y: a.y + dy * t });
    }
    return this.nearest(p, projections);
  },
  migrationGoal(s) {
    const m = s.migration;
    if (m.stage === "blood")
      return { target: { x: m.gateX, y: m.wall - s.player.r }, label: "участок эндотелия" };
    if (m.stage === "tissue")
      return { target: m.signal, label: "тканевый сигнал", radius: m.signal.r };
    if (m.stage === "macrophage")
      return { target: this.nearest(s.player, m.debris), label: "клеточные остатки", radius: 12 };
    return null;
  },
  lymphGoal(s, v) {
    const ly = s.lymph;
    if (ly.role === "b")
      return ly.stage === "activation"
        ? { target: ly.activation, label: "зона активации", radius: ly.activation.r }
        : null;
    // All candidate cells are eligible for guidance; never use their recognition markers.
    const offscreen = ly.targets.filter(
      (t) => !t.apoptotic && CellCamera.edgeMarker(v, s.player, t, t.r),
    );
    const target = this.nearest(s.player, offscreen);
    return target ? { target, label: "клетки для проверки", radius: target.r } : null;
  },
  goal(s, v) {
    if (s.done || !v.close) return null;
    if (s.lymph) return this.lymphGoal(s, v);
    if (s.migration) return this.migrationGoal(s);
    if (s.inflammation)
      return s.inflammation.released
        ? null
        : {
            target: s.inflammation.allergen,
            label: "аллерген",
            radius: s.inflammation.allergen.radius,
          };
    if (s.parasite)
      return {
        target: this.nearestPathPoint(s.player, s.parasite.points),
        label: "гельминт",
        radius: s.parasite.radius,
      };
    return { target: this.nearest(s.player, s.bacteria), label: "бактерия", radius: 8 };
  },
  guide(s, v) {
    const goal = this.goal(s, v);
    if (!goal) return null;
    const marker = CellCamera.edgeMarker(v, s.player, goal.target, goal.radius);
    return marker ? { ...marker, label: goal.label } : null;
  },
  drawGuide(ctx, marker) {
    ctx.save();
    ctx.translate(marker.x, marker.y);
    ctx.beginPath();
    ctx.arc(0, 0, 24, 0, Math.PI * 2);
    ctx.fillStyle = "#101d24ee";
    ctx.fill();
    ctx.strokeStyle = "#f4d28a";
    ctx.lineWidth = 2;
    ctx.stroke();
    ctx.rotate(marker.angle);
    ctx.beginPath();
    ctx.moveTo(15, 0);
    ctx.lineTo(-8, -11);
    ctx.lineTo(-4, 0);
    ctx.lineTo(-8, 11);
    ctx.closePath();
    ctx.fillStyle = "#f4d28a";
    ctx.fill();
    ctx.restore();
  },
  prepareView(app) {
    const { canvas, sim, cameraMode, viewInfo, narrowView } = app,
      s = sim.state;
    const v = (app.viewCamera = CellCamera.view(cameraMode.value, narrowView.matches, s.player));
    if (canvas.width !== v.width || canvas.height !== v.height) {
      canvas.width = v.width;
      canvas.height = v.height;
    }
    const guide = this.guide(s, v);
    const info = guide
      ? "За экраном: " + guide.label
      : v.close
        ? "Крупный план · камера следует за клеткой"
        : "Всё поле · исходный масштаб";
    const guideLabel = guide?.label || "";
    if (viewInfo.dataset.guide !== guideLabel) viewInfo.dataset.guide = guideLabel;
    if (viewInfo.textContent !== info) viewInfo.textContent = info;
    return { v, guide };
  },
  draw(app, t, profile) {
    const { canvas, ctx, sim, sprite, backdrops } = app,
      s = sim.state,
      p = s.player;
    const { v, guide } = this.prepareView(app);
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
    if (guide) this.drawGuide(ctx, guide);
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
