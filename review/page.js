const CellReviewPage = {
  start() {
    const ids = [
      "reviewCounts",
      "reviewScope",
      "reviewCatalog",
      "reviewStorage",
      "reviewClass",
      "reviewFilter",
      "reviewSpecimen",
      "reviewPrev",
      "reviewNext",
      "reviewExport",
      "reviewImport",
      "reviewName",
      "reviewImageStatus",
      "reviewImages",
      "reviewMetrics",
      "reviewForm",
      "reviewFields",
      "reviewSave",
      "reviewDiscard",
      "reviewClear",
      "reviewMessage",
      "reviewer",
      "label_assessment",
      "mask_assessment",
      "decision",
      "notes",
    ];
    const app = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
    try {
      app.state = CellReviewRecords.create(globalThis.CELL_REVIEW_DATA);
      app.key = "cell.review.v1:" + app.state.sourceHash;
      if ([...app.state.base.values()].every((row) => row.cohort === "control")) {
        document.title = "CELL — проверка контрольных кандидатов";
        app.reviewScope.textContent =
          "Контрольные кандидаты. Отдельно от игры. Проверка человеком, не диагностика. Метрики не являются заключением.";
        app.reviewScope.dataset.scope = "control";
      }
      app.generation = 0;
      app.dirty = false;
      app.loaded = false;
      app.busy = false;
      this.restore(app);
      app.reviewCatalog.textContent = "SHA-256 каталога: " + app.state.sourceHash;
      for (const [id, name] of Object.entries(CellReviewRecords.classes))
        app.reviewClass.add(new Option(name, id));
      this.bind(app);
      this.queue(app);
    } catch (e) {
      app.reviewCounts.textContent =
        "Каталог проверки недоступен. Распакуйте полный архив кабинета.";
      app.reviewMessage.textContent = e.message;
    }
  },
  bind(app) {
    for (const key of ["reviewClass", "reviewFilter"])
      app[key].addEventListener("change", () => this.queue(app));
    app.reviewSpecimen.addEventListener("change", () => this.show(app));
    app.reviewPrev.addEventListener("click", () => this.move(app, -1));
    app.reviewNext.addEventListener("click", () => this.move(app, 1));
    app.reviewForm.addEventListener("input", () => {
      app.dirty = true;
      app.reviewMessage.textContent = "Сохраните заключение или отмените правки.";
      this.controls(app);
    });
    app.reviewForm.addEventListener("submit", (event) => {
      event.preventDefault();
      this.commit(app);
    });
    app.reviewDiscard.addEventListener("click", () => this.fill(app, this.row(app)));
    app.reviewClear.addEventListener("click", () => {
      if (app.loaded && window.confirm("Снять сохранённое заключение для этого экземпляра?")) {
        this.change(app, CellReviewRecords.blank());
      }
    });
    app.reviewExport.addEventListener("click", () => this.export(app));
    app.reviewImport.addEventListener("change", () => this.import(app));
    window.addEventListener("beforeunload", (event) => {
      if (app.dirty) event.preventDefault();
    });
  },
  restore(app) {
    try {
      const raw = localStorage.getItem(app.key);
      if (raw !== null) CellReviewRecords.importRows(app.state, CellReviewCSV.parse(raw));
      app.reviewStorage.textContent =
        raw === null ? "Локальное хранилище доступно." : "Локальная история восстановлена.";
    } catch {
      app.reviewStorage.textContent =
        "Не удалось восстановить историю. Используйте экспортированный CSV.";
    }
  },
  persist(app) {
    try {
      localStorage.setItem(app.key, this.serialize(app));
      app.reviewStorage.textContent = "Сохранено в браузере. Экспортируйте резервный CSV.";
    } catch {
      app.reviewStorage.textContent =
        "Хранилище недоступно: экспортируйте CSV до закрытия страницы.";
    }
  },
  serialize(app) {
    return CellReviewCSV.encode(CellReviewRecords.fields, CellReviewRecords.rows(app.state));
  },
  row(app) {
    return app.state.current.get(app.reviewSpecimen.value);
  },
  queue(app, selected = app.reviewSpecimen.value) {
    app.list = CellReviewRecords.filter(app.state, app.reviewClass.value, app.reviewFilter.value);
    app.reviewSpecimen.replaceChildren();
    for (const row of app.list)
      app.reviewSpecimen.add(
        new Option(CellReviewRecords.classes[row.dataset_class] + " · " + row.id, row.id),
      );
    if (app.list.some((row) => row.id === selected)) app.reviewSpecimen.value = selected;
    const c = CellReviewRecords.counts(app.state);
    app.reviewCounts.textContent =
      "Всего " +
      app.state.base.size +
      " · ожидают " +
      c.pending +
      " · приняты " +
      c.accepted +
      " · отклонены " +
      c.rejected +
      " · сомнение " +
      c.uncertain;
    this.show(app);
  },
  controls(app) {
    const locked = app.dirty || app.busy;
    for (const key of ["reviewClass", "reviewFilter", "reviewExport", "reviewImport"])
      app[key].disabled = locked;
    const index = app.reviewSpecimen.selectedIndex;
    app.reviewSpecimen.disabled = locked || !app.list.length;
    app.reviewPrev.disabled = locked || index <= 0;
    app.reviewNext.disabled = locked || index < 0 || index >= app.list.length - 1;
    app.reviewFields.disabled = !app.loaded || app.busy;
    app.reviewDiscard.disabled = !app.dirty;
    app.reviewClear.disabled = app.dirty || this.row(app)?.expert_status !== "reviewed";
  },
  move(app, delta) {
    app.reviewSpecimen.selectedIndex += delta;
    this.show(app);
  },
  fill(app, row) {
    for (const key of CellReviewRecords.editable.slice(1)) app[key].value = row?.[key] || "";
    app.dirty = false;
    app.reviewMessage.textContent = "";
    this.controls(app);
  },
  metrics(app, row) {
    const items = [
      ["Статус", CellReviewRecords.status(row)],
      ["Приоритеты", row.priority_reasons || "нет"],
      ["Доля ядра по маске", row.nucleus_fraction],
      ["Площадь клетки, пикселей", row.foreground_pixels],
      ["Доля крупнейшей компоненты", row.largest_component_fraction],
      ["Техническая проверка", row.technical_status],
    ];
    app.reviewMetrics.replaceChildren(
      ...items.flatMap(([label, value]) => {
        const dt = document.createElement("dt"),
          dd = document.createElement("dd");
        dt.textContent = label;
        dd.textContent = value;
        return [dt, dd];
      }),
    );
  },
  figure(path, title, preview = null) {
    const fig = document.createElement("figure");
    const img = document.createElement("img");
    const caption = document.createElement("figcaption");
    const link = document.createElement("a");
    const url = "../" + path;
    img.src = preview || url;
    img.alt = title;
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener";
    link.textContent = title + " — оригинальный размер";
    caption.append(link);
    fig.append(img, caption);
    return { fig, img };
  },
  async show(app) {
    const generation = ++app.generation;
    app.loaded = false;
    const row = this.row(app);
    app.reviewImages.replaceChildren();
    app.reviewMetrics.replaceChildren();
    this.fill(app, row);
    if (!row) {
      app.reviewName.textContent = "Нет экземпляров в очереди";
      app.reviewImageStatus.textContent = "";
      app.reviewImageStatus.dataset.state = "empty";
      return;
    }
    app.reviewName.textContent = CellReviewRecords.classes[row.dataset_class] + " · " + row.id;
    this.metrics(app, row);
    app.reviewImageStatus.textContent = "Загрузка трёх изображений…";
    app.reviewImageStatus.dataset.state = "loading";
    const pictures = [
      this.figure(row.photo, "Фотография"),
      this.figure(
        row.mask,
        "Исходная маска (цветное представление)",
        "masks/" + row.mask_sha256 + ".png",
      ),
      this.figure(row.sprite, "Выделенная модель"),
    ];
    try {
      const rawMask = new Image();
      rawMask.src = "../" + row.mask;
      await Promise.all([...pictures.map(({ img }) => img.decode()), rawMask.decode()]);
      if (generation !== app.generation) return;
      if (
        pictures
          .slice(0, 2)
          .some(
            ({ img }) =>
              img.naturalWidth !== rawMask.naturalWidth ||
              img.naturalHeight !== rawMask.naturalHeight,
          )
      )
        throw Error("Image dimensions mismatch");
      app.reviewImages.replaceChildren(...pictures.map(({ fig }) => fig));
      app.loaded = true;
      app.reviewImageStatus.textContent = "Все три изображения загружены.";
      app.reviewImageStatus.dataset.state = "ready";
    } catch {
      if (generation !== app.generation) return;
      app.reviewImageStatus.textContent =
        "Не удалось загрузить пару или маску. Заключение заблокировано.";
      app.reviewImageStatus.dataset.state = "error";
    }
    this.controls(app);
  },
  commit(app) {
    if (!app.loaded || app.busy) return;
    const values = { expert_status: "reviewed" };
    for (const key of CellReviewRecords.editable.slice(1)) values[key] = app[key].value;
    try {
      this.change(app, values);
    } catch (e) {
      app.reviewMessage.textContent = e.message;
    }
  },
  change(app, values) {
    const id = app.reviewSpecimen.value;
    const previous = this.row(app);
    CellReviewRecords.save(app.state, id, values);
    // Keep an oversized worksheet out of persistent storage and exported files.
    try {
      this.serialize(app);
    } catch (e) {
      app.state.current.set(id, previous);
      throw e;
    }
    this.persist(app);
    this.queue(app, id);
    app.reviewMessage.textContent = "Заключение сохранено.";
  },
  export(app) {
    if (app.dirty || app.busy) return;
    try {
      const url = URL.createObjectURL(
        new Blob([this.serialize(app)], { type: "text/csv;charset=utf-8" }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = "REVIEW-" + app.state.sourceHash.slice(0, 12) + ".csv";
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      app.reviewMessage.textContent = e.message;
    }
  },
  async import(app) {
    const file = app.reviewImport.files[0];
    app.reviewImport.value = "";
    if (!file || app.dirty || app.busy) return;
    if (!window.confirm("Заменить текущие заключения содержимым CSV?")) return;
    app.busy = true;
    this.controls(app);
    try {
      if (file.size > CellReviewCSV.MAX_BYTES) throw Error("CSV превышает допустимый размер");
      CellReviewRecords.importRows(
        app.state,
        CellReviewCSV.parse(
          new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()),
        ),
      );
      this.persist(app);
      app.busy = false;
      this.queue(app);
      app.reviewMessage.textContent = "CSV импортирован.";
    } catch (e) {
      app.reviewMessage.textContent = "Импорт отклонён: " + e.message;
      app.busy = false;
      this.controls(app);
    }
  },
};
CellReviewPage.start();
