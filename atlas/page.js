const CellAtlasPage = {
  start() {
    const ids = [
      "atlasMode",
      "atlasRestart",
      "atlasProgress",
      "atlasPrompt",
      "atlasImage",
      "atlasChoices",
      "atlasNext",
      "atlasFeedback",
      "atlasStats",
    ];
    const app = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
    app.generation = 0;
    try {
      app.catalog = CellTypes.catalog(globalThis.CELL_CATALOG);
      app.atlasMode.addEventListener("change", () => this.restart(app));
      app.atlasRestart.addEventListener("click", () => this.restart(app));
      app.atlasNext.addEventListener("click", () => {
        if (CellAtlasQuiz.next(app.session)) this.render(app);
      });
      this.restart(app);
    } catch (e) {
      this.unavailable(
        app,
        "Каталог фотографий недоступен. Откройте полную автономную сборку CELL.",
      );
    }
  },
  name(id) {
    return CellTypes.get(id).name;
  },
  unavailable(app, message) {
    app.atlasMode.disabled = app.atlasRestart.disabled = app.atlasNext.disabled = true;
    app.atlasChoices.replaceChildren();
    app.atlasImage.hidden = true;
    app.atlasFeedback.textContent = message;
  },
  restart(app) {
    try {
      app.session = CellAtlasQuiz.create(app.catalog.groups, app.atlasMode.value);
      app.atlasMode.disabled = app.atlasRestart.disabled = false;
      this.render(app);
    } catch (e) {
      this.unavailable(app, "Каталог фотографий недоступен или повреждён.");
    }
  },
  updateStats(app) {
    const rows = Object.entries(app.session.stats).map(([id, stat]) => {
      const row = document.createElement("tr");
      row.dataset.class = id;
      for (const value of [
        this.name(id),
        stat.attempted,
        stat.attempted - stat.wrong,
        stat.wrong,
      ]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      return row;
    });
    app.atlasStats.replaceChildren(...rows);
    const all = Object.values(app.session.stats);
    const attempted = all.reduce((a, b) => a + b.attempted, 0);
    const wrong = all.reduce((a, b) => a + b.wrong, 0);
    return { attempted, correct: attempted - wrong };
  },
  image(img, row, kind) {
    img.src = kind === "sprite" ? row.spritePath : row.photoPath;
    return img.decode();
  },
  makeButton(app, c, i, reverse, loads) {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.choice = c.id;
    button.disabled = true;
    if (reverse) {
      const img = document.createElement("img");
      img.alt = "Вариант " + (i + 1);
      const label = document.createElement("span");
      label.textContent = "Вариант " + (i + 1);
      button.append(img, label);
      loads.push(this.image(img, c.row, "photo"));
    } else button.textContent = this.name(c.cellType);
    button.addEventListener("click", () => this.answer(app, c.id));
    return button;
  },
  async render(app) {
    const generation = ++app.generation,
      session = app.session,
      q = CellAtlasQuiz.current(session);
    app.atlasChoices.replaceChildren();
    app.atlasNext.disabled = true;
    app.atlasImage.hidden = true;
    const stats = this.updateStats(app);
    app.atlasProgress.textContent = session.done
      ? "Сессия завершена"
      : "Вопрос " + (session.index + 1) + " / " + session.questions.length;
    if (!q) {
      app.atlasPrompt.textContent = "Результат: " + stats.correct + " / " + stats.attempted;
      app.atlasFeedback.textContent = "Начните новую сессию или смените режим.";
      return;
    }
    app.atlasFeedback.textContent = "Загрузка задания…";
    const reverse = session.mode === "reverse",
      loads = [];
    app.atlasChoices.classList.toggle("reverse", reverse);
    app.atlasPrompt.textContent = reverse
      ? "Найдите клетку: " + this.name(q.target.cellType)
      : "Как называется эта клетка?";
    if (!reverse) {
      app.atlasImage.hidden = false;
      loads.push(this.image(app.atlasImage, q.target, session.mode));
    }
    const buttons = q.choices.map((c, i) => this.makeButton(app, c, i, reverse, loads));
    app.atlasChoices.append(...buttons);
    try {
      await Promise.all(loads);
      if (generation !== app.generation) return;
      for (const button of buttons) button.disabled = false;
      app.atlasFeedback.textContent = "Выберите один вариант.";
    } catch (e) {
      if (generation === app.generation)
        app.atlasFeedback.textContent =
          "Не удалось открыть изображение. Начните заново или проверьте файлы сборки.";
    }
  },
  answer(app, id) {
    if (!CellAtlasQuiz.choose(app.session, id)) return;
    const q = CellAtlasQuiz.current(app.session);
    for (const button of app.atlasChoices.querySelectorAll("button")) {
      button.disabled = true;
      const choice = q.choices.find((c) => c.id === button.dataset.choice);
      if (choice.id === q.correct) button.classList.add("correct");
      else if (choice.id === id) button.classList.add("wrong");
      if (app.session.mode === "reverse")
        button.querySelector("span").textContent = this.name(choice.cellType);
    }
    app.atlasFeedback.textContent =
      (id === q.correct ? "Верно. " : "Неверно. ") +
      "Ответ по разметке датасета: " +
      this.name(q.target.cellType) +
      ".";
    app.atlasNext.textContent =
      app.session.index + 1 === app.session.questions.length ? "Итог" : "Следующий вопрос";
    app.atlasNext.disabled = false;
    this.updateStats(app);
  },
};
CellLoader.define(["cell-types.js", "cell-catalog-data.js", "atlas/quiz.js"]);
