const CellRenderLymphocyte = {
  draw(ctx, s, profile) {
    const ly = s.lymph;
    ctx.save();
    ctx.font = "15px system-ui";
    ctx.textAlign = "center";
    ctx.fillStyle = "#d3e5e3";
    if (ly.role === "b") this.drawB(ctx, ly, profile);
    else this.drawTargets(ctx, ly);
    ctx.restore();
  },
  drawB(ctx, ly, profile) {
    const z = ly.activation;
    const g = ctx.createRadialGradient(z.x, z.y, 0, z.x, z.y, 72);
    g.addColorStop(0, "rgba(108,192,171,.32)");
    g.addColorStop(1, "rgba(108,192,171,0)");
    ctx.fillStyle = g;
    ctx.fillRect(z.x - 72, z.y - 72, 144, 144);
    ctx.beginPath();
    ctx.arc(z.x, z.y, z.r, 0, Math.PI * 2);
    ctx.strokeStyle = "#8cd2ba";
    ctx.stroke();
    ctx.fillStyle = "#c1e8d8";
    ctx.fillText("Антиген A + помощь T-хелпера", z.x, z.y - 58);
    function drawAntibody(x, y) {
      ctx.beginPath();
      ctx.moveTo(x, y + 9);
      ctx.lineTo(x, y);
      ctx.lineTo(x - 7, y - 8);
      ctx.moveTo(x, y);
      ctx.lineTo(x + 7, y - 8);
      ctx.strokeStyle = "#f0da9a";
      ctx.lineWidth = 2.5;
      ctx.stroke();
    }
    for (const a of ly.antigens) {
      ctx.beginPath();
      if (a.kind === "A") ctx.arc(a.x, a.y, 14, 0, Math.PI * 2);
      else ctx.rect(a.x - 12, a.y - 12, 24, 24);
      ctx.fillStyle = a.kind === "A" ? "#9ab5d5" : "#c699be";
      ctx.fill();
      ctx.fillStyle = "#edf3f4";
      ctx.fillText("Антиген " + a.kind, a.x, a.y - 24);
      if (a.bound) {
        drawAntibody(a.x, a.y + 20);
        ctx.fillText("Связан", a.x, a.y + 44);
      } else if (ly.stage === "binding" && a.kind === "A") {
        const f = ly.timer / profile.bindingSeconds;
        drawAntibody(ly.origin.x + (a.x - ly.origin.x) * f, ly.origin.y + (a.y - ly.origin.y) * f);
      }
    }
  },
  drawTargets(ctx, ly) {
    ctx.fillText(
      ly.role === "cd8"
        ? "Правило модели: пептид A + достаточный MHC I"
        : "Правило модели: сниженный MHC I + сигнал стресса",
      480,
      40,
    );
    for (const d of ly.targets) {
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.fillStyle = d.apoptotic ? "#746c7c" : "#a9b5b4";
      ctx.fill();
      ctx.strokeStyle = d.apoptotic ? "#c5a3c4" : "#d3d9d4";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.beginPath();
      ctx.ellipse(d.x - 3, d.y, 13, 16, -0.4, 0, Math.PI * 2);
      ctx.fillStyle = "#777b99";
      ctx.fill();
      if (d.apoptotic) {
        ctx.beginPath();
        ctx.moveTo(d.x - 15, d.y - 14);
        ctx.lineTo(d.x + 13, d.y + 13);
        ctx.moveTo(d.x + 13, d.y - 14);
        ctx.lineTo(d.x - 15, d.y + 13);
        ctx.strokeStyle = "#f0bdd6";
        ctx.stroke();
      }
      ctx.fillStyle = "#e3ecec";
      ctx.fillText("MHC I: " + (d.mhc === "normal" ? "норма" : "снижен"), d.x, d.y - 42);
      ctx.fillText(
        "Пептид: " +
          (d.peptide === "none" ? "нет A/B" : d.peptide) +
          " · стресс: " +
          (d.stress ? "да" : "нет"),
        d.x,
        d.y + 51,
      );
      if (d.apoptotic) ctx.fillText("Апоптоз (условно)", d.x, d.y + 70);
    }
  },
};
CellLoader.define([]);
