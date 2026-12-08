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
      "atlasTraining",
      "atlasHistory",
      "atlasStorage",
      "atlasHistoryReset",
      "atlasExplanation",
      "atlasReviewStatus",
      "atlasFeatures",
      "atlasContrast",
    ];
    const app = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
    app.generation = 0;
    try {
      app.catalog = CellTypes.catalog(globalThis.CELL_CATALOG);
      app.catalogId =
        app.catalog.expertReview === "imported"
          ? globalThis.CELL_CATALOG.historyCatalogSha256
          : globalThis.CELL_CATALOG.sourceCatalogSha256;
      app.atlasReviewStatus.textContent = CellTypes.reviewText(app.catalog.expertReview);
      app.atlasReviewStatus.dataset.mode = app.catalog.expertReview;
      try {
        app.storage = globalThis.localStorage;
      } catch {
        app.storage = null;
      }
      app.progress = CellAtlasHistory.open(
        app.storage,
        app.catalogId,
        app.catalog.groups,
        globalThis.CELL_CATALOG.compatibleHistoryCatalog,
      );
      app.atlasTraining.addEventListener("change", () => this.restart(app));
      app.atlasHistoryReset.addEventListener("click", () => this.resetHistory(app));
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
    app.atlasTraining.disabled = app.atlasHistoryReset.disabled = true;
    app.atlasChoices.replaceChildren();
    app.atlasImage.hidden = true;
    this.clearExplanation(app);
    app.atlasFeedback.textContent = message;
  },
  restart(app) {
    try {
      const mode = app.atlasMode.value;
      const selected = CellAtlasHistory.targets(
        app.catalog.groups,
        app.progress.history,
        mode,
        app.atlasTraining.value,
        (rows) => CellAtlasQuiz.shuffle(rows, Math.random),
      );
      app.session = CellAtlasQuiz.create(app.catalog.groups, mode, Math.random, selected);
      app.atlasMode.disabled = app.atlasRestart.disabled = false;
      app.atlasTraining.disabled = app.atlasHistoryReset.disabled = false;
      this.updateHistory(app);
      this.render(app);
    } catch (e) {
      this.unavailable(app, "Каталог фотографий недоступен или повреждён.");
    }
  },
  saveHistory(app) {
    app.progress.status = CellAtlasHistory.save(app.storage, app.progress.history)
      ? "saved"
      : "unavailable";
    this.updateHistory(app);
  },
  resetHistory(app) {
    if (!window.confirm("Удалить историю всех трёх режимов для этого каталога?")) return;
    app.progress.history = CellAtlasHistory.empty(app.catalogId);
    this.saveHistory(app);
    app.atlasTraining.value = "balanced";
    this.restart(app);
  },
  updateHistory(app) {
    const stats = CellAtlasHistory.summary(
      app.progress.history,
      app.atlasMode.value,
      app.catalog.groups,
    );
    const rows = Object.entries(stats).map(([id, stat]) => {
      const row = document.createElement("tr");
      row.dataset.class = id;
      for (const value of [this.name(id), stat.attempted, stat.wrong, stat.pending]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      return row;
    });
    app.atlasHistory.replaceChildren(...rows);
    const messages = {
      ready: "Локальное хранилище доступно. История сохраняется после ответа.",
      saved: "История сохранена в этом браузере.",
      migrated: "История прежнего каталога перенесена в расширенный каталог.",
      invalid: "История повреждена или несовместима; начата новая.",
      unavailable: "Сохранение недоступно. История действует только до закрытия страницы.",
    };
    app.atlasStorage.dataset.state = app.progress.status;
    app.atlasStorage.textContent = messages[app.progress.status];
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
  clearExplanation(app) {
    app.atlasExplanation.hidden = true;
    app.atlasFeatures.replaceChildren();
    app.atlasContrast.replaceChildren();
    app.atlasContrast.hidden = true;
  },
  features(profile) {
    const list = document.createElement("dl");
    for (const [label, value] of [
      ["Ядро", profile.nucleus],
      ["Цитоплазма и гранулы", profile.cytoplasm],
      ["На что смотреть", profile.clue],
      ["Важная оговорка", profile.caution],
    ]) {
      const term = document.createElement("dt");
      term.textContent = label;
      const description = document.createElement("dd");
      description.textContent = value;
      list.append(term, description);
    }
    return list;
  },
  explain(app, q, id) {
    const chosen = q.choices.find((c) => c.id === id).cellType;
    const result = CellAtlasMorphology.explain(q.target.cellType, chosen);
    const heading = document.createElement("h3");
    heading.textContent = this.name(q.target.cellType);
    app.atlasFeatures.replaceChildren(heading, this.features(result.expected));
    if (result.contrast) {
      const contrastHeading = document.createElement("h3");
      contrastHeading.textContent = "Вы выбрали: " + this.name(chosen);
      app.atlasContrast.replaceChildren(contrastHeading, this.features(result.contrast));
      app.atlasContrast.hidden = false;
    }
    app.atlasExplanation.hidden = false;
  },
  async render(app) {
    const generation = ++app.generation,
      session = app.session,
      q = CellAtlasQuiz.current(session);
    app.atlasChoices.replaceChildren();
    this.clearExplanation(app);
    app.atlasNext.disabled = true;
    app.atlasImage.hidden = true;
    const stats = this.updateStats(app);
    app.atlasProgress.textContent = session.done
      ? "Сессия завершена"
      : "Вопрос " + (session.index + 1) + " / " + session.questions.length;
    if (!q) {
      app.atlasPrompt.textContent = session.questions.length
        ? "Результат: " + stats.correct + " / " + stats.attempted
        : "Нет ошибок для повторения";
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
    CellAtlasHistory.record(app.progress.history, app.session.mode, q.target, id === q.correct);
    this.saveHistory(app);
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
      (app.catalog.expertReview === "imported"
        ? "Ответ по импортированному заключению: "
        : "Ответ по разметке датасета: ") +
      this.name(q.target.cellType) +
      ".";
    app.atlasNext.textContent =
      app.session.index + 1 === app.session.questions.length ? "Итог" : "Следующий вопрос";
    app.atlasNext.disabled = false;
    this.explain(app, q, id);
    this.updateStats(app);
  },
};
CellLoader.define([
  "cell-types.js",
  "cell-catalog-data.js",
  "atlas/quiz.js",
  "atlas/history.js",
  "atlas/morphology.js",
]);
