/* Compose scenario presentation without coupling the HUD to the lesson. */
const CellSessionUI = {
  bind(app) {
    CellLesson.bind(app);
  },
  refresh(app) {
    CellHud.refresh(app);
    CellLesson.reset(app);
  },
  update(app, profile, prior, priorHealth) {
    CellHud.update(app, profile, prior, priorHealth);
    CellLesson.update(app);
  },
};
CellLoader.define(["ui/hud.js", "ui/lesson.js"]);
