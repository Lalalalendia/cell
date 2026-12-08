const CellInput = {
  dirs: new Set([
    "arrowup",
    "arrowdown",
    "arrowleft",
    "arrowright",
    "w",
    "a",
    "s",
    "d",
    "ц",
    "ф",
    "ы",
    "в",
  ]),
  clear(app) {
    app.keys.clear();
    app.held = false;
    app.pulse = false;
    app.last = null;
  },
  target(app, e) {
    const r = app.canvas.getBoundingClientRect();
    app.sim.state.target = CellCamera.pointer(app.viewCamera, r, e.clientX, e.clientY);
  },
  keydown(app, e) {
    const k = e.key.toLowerCase();
    if (
      e.target instanceof HTMLElement &&
      (e.target.matches("input,textarea,select") || e.target.isContentEditable)
    )
      return;
    if (k === " " && e.target instanceof HTMLButtonElement) return;
    if (this.dirs.has(k) || k === " ") {
      e.preventDefault();
      app.keys.add(k);
      if (k === " " && !e.repeat) app.pulse = true;
      if (this.dirs.has(k)) app.sim.state.target = null;
    }
  },
  bindAction(app, button, capability, hold = false) {
    button.addEventListener("click", () => {
      if (app.profile()[capability]) app.pulse = true;
    });
    if (hold)
      button.addEventListener("pointerdown", () => {
        if (app.profile()[capability]) {
          app.held = true;
          app.pulse = true;
        }
      });
  },
  bind(app) {
    const { canvas, auto, engulf, degranulate, histamine, monoAction, lymphAction, lymphRole } =
      app;
    document.getElementById("reset").addEventListener("click", () => app.reset());
    auto.addEventListener("click", () => {
      if (!app.profile().chemotaxis) return;
      app.sim.state.auto = !app.sim.state.auto;
      app.sim.state.target = null;
      auto.setAttribute("aria-pressed", String(app.sim.state.auto));
      auto.textContent = "Хемотаксис: " + (app.sim.state.auto ? "вкл." : "выкл.");
    });
    this.bindAction(app, engulf, "engulf", true);
    this.bindAction(app, degranulate, "degranulate", true);
    this.bindAction(app, histamine, "histamine");
    this.bindAction(app, monoAction, "monocyte");
    this.bindAction(app, lymphAction, "lymphocyte");
    lymphRole.addEventListener("change", () => {
      if (app.sim.state.cellType === "lymphocyte") app.reset("lymphocyte", lymphRole.value);
    });
    window.addEventListener("pointerup", () => (app.held = false));
    window.addEventListener("pointercancel", () => (app.held = false));
    canvas.addEventListener("pointerdown", (e) => {
      canvas.focus({ preventScroll: true });
      this.target(app, e);
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (canvas.hasPointerCapture(e.pointerId)) this.target(app, e);
    });
    window.addEventListener("keydown", (e) => this.keydown(app, e));
    window.addEventListener("keyup", (e) => app.keys.delete(e.key.toLowerCase()));
    window.addEventListener("blur", () => this.clear(app));
    document.addEventListener("visibilitychange", () => this.clear(app));
  },
  read(app, profile) {
    const down = (...k) => k.some((x) => app.keys.has(x));
    const x = Number(down("arrowright", "d", "в")) - Number(down("arrowleft", "a", "ф")),
      y = Number(down("arrowdown", "s", "ы")) - Number(down("arrowup", "w", "ц"));
    const action = app.held || app.pulse || app.keys.has(" ");
    return {
      x,
      y,
      engulf: profile.engulf && action,
      degranulate: profile.degranulate && action,
      histamine: profile.histamine && action,
      monocyte: profile.monocyte && app.pulse,
      lymphocyte: profile.lymphocyte && app.pulse,
    };
  },
};
CellLoader.define(["cell-camera.js"]);
