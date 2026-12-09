/* Reference view; reuses the accepted class descriptions, not game state. */
const CellAtlasReference = {
  scenarios: Object.freeze({
    neutrophil: ["Подойти к бактерии и поглотить её; использовать условный хемотаксис."],
    eosinophil: ["Вблизи поверхности гельминта высвободить гранулярные белки."],
    basophil: [
      "Подойти к аллергену, высвободить гистамин и наблюдать проницаемость стенки сосуда.",
    ],
    monocyte: [
      "Пройти через эндотелий, получить тканевый сигнал, затем в роли макрофага поглотить клеточные остатки.",
    ],
    lymphocyte: [
      "B-клетка: активация, дифференцировка и связывание соответствующих антигенов антителами.",
      "CD8⁺ T-клетка: распознавание подходящего пептида в комплексе с MHC I.",
      "NK-клетка: распознавание условного сочетания ослабленного торможения и сигнала стресса.",
    ],
  }),
  limitations: Object.freeze({
    neutrophil:
      "Скорость, дальность и время поглощения условны; внутриклеточное уничтожение не моделируется полностью.",
    eosinophil:
      "Шкала повреждения и число порций условны; достижение цели не доказывает гибель паразита.",
    basophil:
      "Клетка уже сенсибилизирована; маркеры показывают условный дополнительный выход жидкости.",
    monocyte: "Показан один из возможных путей моноцита; не все моноциты становятся макрофагами.",
    lymphocyte:
      "Снимок не типирован как B, CD8 или NK. Роли и плазматическая клетка — учебные модели.",
  }),
  start() {
    const ids = [
      "refClass",
      "refSpecimen",
      "refPrev",
      "refNext",
      "refName",
      "refStatus",
      "refReviewStatus",
      "refImages",
      "refMetadata",
      "refSize",
      "refNucleus",
      "refCytoplasm",
      "refClue",
      "refCaution",
      "refFunction",
      "refRoles",
      "refGameCaution",
    ];
    const app = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));
    app.generation = 0;
    app.catalog = null;
    try {
      const catalog = CellTypes.catalog(globalThis.CELL_CATALOG);
      const rows = Object.values(catalog.groups).flat();
      if (!rows.every((row) => CellAtlasQuiz.validPhoto(row)))
        throw Error("Invalid photo metadata");
      if (new Set(rows.map((row) => row.photoSha256)).size !== rows.length)
        throw Error("Duplicate photos");
      app.catalog = catalog;
      app.refReviewStatus.textContent = CellTypes.reviewText(catalog.expertReview);
      app.refReviewStatus.dataset.mode = catalog.expertReview;
    } catch {
      // The textual reference stays usable in a source checkout.
    }
    for (const cell of Object.values(CellTypes.CLASSES))
      app.refClass.add(new Option(cell.name, cell.id));
    app.refClass.disabled = false;
    app.refClass.addEventListener("change", () => this.selectClass(app));
    app.refSpecimen.addEventListener("change", () => this.selectSpecimen(app));
    app.refPrev.addEventListener("click", () => this.move(app, -1));
    app.refNext.addEventListener("click", () => this.move(app, 1));
    this.selectClass(app);
  },
  describe(app, id) {
    const cell = CellTypes.get(id);
    const profile = CellAtlasMorphology.profiles[id];
    app.refName.textContent = cell.name;
    app.refSize.textContent = cell.diameterUm.join("–") + " мкм (ориентир для класса)";
    for (const [key, field] of [
      ["nucleus", "refNucleus"],
      ["cytoplasm", "refCytoplasm"],
      ["clue", "refClue"],
      ["caution", "refCaution"],
    ])
      app[field].textContent = profile[key];
    app.refFunction.textContent = cell.description;
    app.refGameCaution.textContent = this.limitations[id];
  },
  renderRoles(app, row = null) {
    const id = app.refClass.value;
    const roles = id === "lymphocyte" ? ["b", "cd8", "nk"] : [];
    app.refRoles.replaceChildren(
      ...this.scenarios[id].map((text, i) => {
        const li = document.createElement("li");
        li.textContent = text;
        if (row) {
          const params = new URLSearchParams({ cell: id, specimen: row.id });
          if (roles[i]) params.set("role", roles[i]);
          const link = document.createElement("a");
          link.className = "scenario-link";
          link.href = "index.html#" + params.toString();
          link.textContent = roles[i]
            ? "Играть: " + CellTypes.getLymphRole(roles[i]).name
            : "Играть этой клеткой";
          li.append(link);
        }
        return li;
      }),
    );
  },
  selectClass(app) {
    this.describe(app, app.refClass.value);
    app.refSpecimen.replaceChildren();
    const rows = app.catalog?.groups[app.refClass.value] || [];
    for (const [i, row] of rows.entries()) {
      app.refSpecimen.add(new Option(i + 1 + " / " + rows.length + " · " + row.id, row.id));
    }
    app.refSpecimen.disabled = rows.length === 0;
    this.selectSpecimen(app);
  },
  move(app, delta) {
    const next = app.refSpecimen.selectedIndex + delta;
    if (next < 0 || next >= app.refSpecimen.options.length) return;
    app.refSpecimen.selectedIndex = next;
    this.selectSpecimen(app);
  },
  figure(path, title) {
    const figure = document.createElement("figure");
    const img = document.createElement("img");
    img.alt = title;
    img.src = path;
    const caption = document.createElement("figcaption");
    caption.textContent = title;
    figure.append(img, caption);
    return { figure, img };
  },
  async selectSpecimen(app) {
    const generation = ++app.generation;
    const rows = app.catalog?.groups[app.refClass.value] || [];
    const index = app.refSpecimen.selectedIndex;
    const row = rows[index];
    app.refImages.hidden = true;
    this.renderRoles(app);
    app.refImages.replaceChildren();
    app.refMetadata.textContent = "";
    app.refPrev.disabled = !row || index === 0;
    app.refNext.disabled = !row || index === rows.length - 1;
    if (!row) {
      app.refStatus.textContent = "Фотографии недоступны. Откройте полную автономную сборку.";
      app.refStatus.dataset.state = "unavailable";
      return;
    }
    app.refStatus.textContent = "Загрузка изображений…";
    app.refStatus.dataset.state = "loading";
    const photo = this.figure(row.photoPath, "Исходная фотография");
    const sprite = this.figure(row.spritePath, "Выделенная модель");
    try {
      await Promise.all([photo.img.decode(), sprite.img.decode()]);
      if (generation !== app.generation) return;
      if (
        photo.img.naturalWidth !== row.photoWidth ||
        photo.img.naturalHeight !== row.photoHeight ||
        sprite.img.naturalWidth !== row.width ||
        sprite.img.naturalHeight !== row.height
      )
        throw Error("Image dimensions mismatch");
      app.refImages.replaceChildren(photo.figure, sprite.figure);
      app.refImages.hidden = false;
      this.renderRoles(app, row);
      app.refMetadata.textContent =
        "Экземпляр " +
        row.id +
        " · фото " +
        row.photoWidth +
        " × " +
        row.photoHeight +
        " px · модель " +
        row.width +
        " × " +
        row.height +
        " px · доля ядра по маске " +
        Math.round(row.nucleusFraction * 100) +
        "%";
      app.refStatus.textContent = "Экземпляр " + (index + 1) + " из " + rows.length;
      app.refStatus.dataset.state = "ready";
    } catch {
      if (generation !== app.generation) return;
      app.refStatus.textContent = "Не удалось открыть пару изображений. Выберите другой экземпляр.";
      app.refStatus.dataset.state = "error";
    }
  },
};
CellLoader.define([
  "cell-types.js",
  "cell-catalog-data.js",
  "atlas/quiz.js",
  "atlas/morphology.js",
]);
