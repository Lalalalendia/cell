const CellLymphocyte = {
  initialize(state, behavior, opts) {
    const role = CellTypes.getLymphRole(opts.lymphRole || "b").id;
    state.lymph = {
      role,
      stage: role === "b" ? "activation" : "effector",
      timer: 0,
      bound: 0,
      recognized: 0,
      feedback: "",
      activation: { x: 380, y: 270, r: 42 },
      origin: null,
      antigens:
        role === "b"
          ? [
              { id: "a1", x: 650, y: 170, kind: "A", bound: false },
              { id: "a2", x: 780, y: 360, kind: "A", bound: false },
              { id: "b1", x: 780, y: 170, kind: "B", bound: false },
            ]
          : [],
      targets:
        role === "b"
          ? []
          : [
              {
                id: "match",
                x: 460,
                y: 150,
                r: 30,
                mhc: "normal",
                peptide: "A",
                stress: true,
                apoptotic: false,
              },
              {
                id: "other",
                x: 760,
                y: 150,
                r: 30,
                mhc: "normal",
                peptide: "B",
                stress: true,
                apoptotic: false,
              },
              {
                id: "healthy",
                x: 610,
                y: 270,
                r: 30,
                mhc: "normal",
                peptide: "none",
                stress: false,
                apoptotic: false,
              },
              {
                id: "low-only",
                x: 460,
                y: 390,
                r: 30,
                mhc: "low",
                peptide: "none",
                stress: false,
                apoptotic: false,
              },
              {
                id: "low-stress",
                x: 760,
                y: 390,
                r: 30,
                mhc: "low",
                peptide: "none",
                stress: true,
                apoptotic: false,
              },
            ],
    };
  },
  nearLymphTarget(state, behavior) {
    const l = state.lymph,
      p = state.player;
    if (!l || l.role === "b") return null;
    const target = l.targets.reduce(
      (best, d) =>
        !best || Math.hypot(d.x - p.x, d.y - p.y) < Math.hypot(best.x - p.x, best.y - p.y)
          ? d
          : best,
      null,
    );
    return target &&
      Math.hypot(target.x - p.x, target.y - p.y) <= p.r + target.r + behavior.contactMargin
      ? target
      : null;
  },
  canLymphAction(state, behavior) {
    const l = state.lymph,
      p = state.player;
    if (!l || state.done) return false;
    if (l.role === "b")
      return (
        l.stage === "plasma" ||
        (l.stage === "activation" &&
          Math.hypot(p.x - l.activation.x, p.y - l.activation.y) <= l.activation.r)
      );
    return !!this.nearLymphTarget(state, behavior);
  },
  beforeMove(state, behavior, dt) {
    const { lymph: ly, player: p, width, height } = state,
      clamp = CellMath.clamp;
    if (ly && (ly.stage === "differentiating" || ly.stage === "binding")) {
      const differentiating = ly.stage === "differentiating",
        duration = differentiating ? behavior.differentiationSeconds : behavior.bindingSeconds;
      ly.timer = Math.min(duration, ly.timer + dt);
      p.vx = p.vy = 0;
      state.target = null;
      if (ly.timer >= duration - 1e-9) {
        ly.stage = "plasma";
        ly.timer = 0;
        if (differentiating) {
          p.r = behavior.plasmaRadius;
          p.x = clamp(p.x, p.r, width - p.r);
          p.y = clamp(p.y, p.r, height - p.r);
        } else {
          for (const antigen of ly.antigens) antigen.bound = antigen.kind === "A";
          ly.bound = ly.antigens.filter((a) => a.bound).length;
          state.done = true;
        }
      }
      return true;
    }
    return false;
  },
  collide(state) {
    const { lymph: ly, player: p, width, height } = state,
      clamp = CellMath.clamp;
    if (ly.role !== "b") {
      for (const target of ly.targets) {
        const dx = p.x - target.x,
          dy = p.y - target.y,
          d = Math.hypot(dx, dy),
          min = p.r + target.r;
        if (d < min) {
          const nx = d > 1e-8 ? dx / d : -1,
            ny = d > 1e-8 ? dy / d : 0;
          p.x = clamp(target.x + nx * min, p.r, width - p.r);
          p.y = clamp(target.y + ny * min, p.r, height - p.r);
          const inward = p.vx * nx + p.vy * ny;
          if (inward < 0) {
            p.vx -= nx * inward;
            p.vy -= ny * inward;
          }
        }
      }
    }
  },
  act(state, behavior, input) {
    const { lymph: ly, player: p } = state;
    if (behavior.lymphocyte && input.lymphocyte) {
      if (!this.canLymphAction(state, behavior))
        ly.feedback = "Действие недоступно: приблизьтесь к нужной зоне или клетке.";
      else if (ly.role === "b") {
        ly.stage = ly.stage === "activation" ? "differentiating" : "binding";
        ly.timer = 0;
        ly.feedback = "";
        p.vx = p.vy = 0;
        state.target = null;
        if (ly.stage === "binding") ly.origin = { x: p.x, y: p.y };
      } else {
        const target = this.nearLymphTarget(state, behavior);
        const match =
          ly.role === "cd8"
            ? target.mhc === "normal" && target.peptide === "A"
            : target.mhc === "low" && target.stress;
        if (match) {
          target.apoptotic = true;
          ly.recognized = 1;
          state.done = true;
          ly.feedback = "";
          p.vx = p.vy = 0;
          state.target = null;
        } else
          ly.feedback =
            ly.role === "cd8"
              ? "Нет соответствующего пептида–MHC I. Клетка сохранена."
              : "В этой модели баланс сигналов не запускает ответ. Клетка сохранена.";
      }
    }
  },
  step(state, behavior, dt, input) {
    this.collide(state);
    this.act(state, behavior, input);
  },
};
CellLoader.define(["cell-types.js", "game/math.js"]);
