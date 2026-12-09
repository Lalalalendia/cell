const CellApp = {
  start() {
    const ids = [
      "field",
      "cameraMode",
      "viewInfo",
      "score",
      "clock",
      "cool",
      "status",
      "auto",
      "classSelect",
      "specimenSelect",
      "catalogStatus",
      "spriteInput",
      "spriteStatus",
      "engulf",
      "degranulate",
      "histamine",
      "monoAction",
      "lymphAction",
      "lymphRole",
    ];
    const app = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
    app.canvas = app.field;
    app.ctx = app.canvas.getContext("2d");
    app.narrowView = matchMedia("(max-width: 600px)");
    app.viewCamera = CellCamera.view("auto", app.narrowView.matches, { x: 120, y: 270 });
    Object.assign(app, {
      sim: CellSimulation.create(),
      keys: new Set(),
      held: false,
      pulse: false,
      last: null,
      sprite: null,
      spriteGeneration: 0,
      activeSpecimen: null,
      runtimeCatalog: null,
      backdrops: CellScene.backdrops(),
    });
    app.profile = () => CellTypes.BEHAVIORS[app.sim.state.behavior];
    app.reset = (type, role) => this.reset(app, type, role);
    this.observe(app);
    CellInput.bind(app);
    CellLesson.bind(app);
    CellCatalogUI.bind(app);
    CellHud.refresh(app);
    CellCatalogUI.init(app);
    requestAnimationFrame((now) => this.frame(app, now));
  },
  observe(app) {
    // Existing browser proof API; runtime modules communicate via app, never these globals.
    const keys = ["sim", "sprite", "viewCamera", "activeSpecimen", "runtimeCatalog", "canvas"];
    for (const key of keys) {
      Object.defineProperty(globalThis, key, { configurable: true, get: () => app[key] });
    }
  },
  reset(
    app,
    type = app.sim.state.cellType,
    role = type === app.sim.state.cellType ? app.sim.state.lymph?.role : undefined,
  ) {
    app.sim = CellSimulation.create({ cellType: type, lymphRole: role });
    CellLesson.reset(app);
    app.keys.clear();
    app.held = false;
    app.pulse = false;
    app.auto.setAttribute("aria-pressed", "false");
    app.auto.textContent = "Хемотаксис: выкл.";
    CellHud.refresh(app);
  },
  frame(app, now) {
    const dt = app.last === null ? 0 : Math.min((now - app.last) / 1000, 0.05);
    app.last = now;
    const prior = app.sim.state.eaten,
      priorHealth = app.sim.state.parasite?.health,
      profile = app.profile();
    app.sim.step(dt, CellInput.read(app, profile));
    if (dt > 0) app.pulse = false;
    CellHud.update(app, profile, prior, priorHealth);
    CellLesson.update(app);
    CellScene.draw(app, now / 1000, profile);
    requestAnimationFrame((t) => this.frame(app, t));
  },
};
CellLoader.define([
  "cell-types.js",
  "cell-camera.js",
  "game/engine.js",
  "render/scene.js",
  "ui/catalog.js",
  "ui/input.js",
  "ui/hud.js",
  "ui/lesson.js",
]);
