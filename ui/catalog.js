const CellCatalogUI = {
  bind(app) {
    const { spriteInput, classSelect, specimenSelect } = app;
    spriteInput.addEventListener("change", () => this.importFile(app));
    document.getElementById("clearSprite").addEventListener("click", () => this.clear(app));
    classSelect.addEventListener("change", () => {
      if (!app.runtimeCatalog) return;
      const type = classSelect.value,
        id = app.runtimeCatalog.groups[type][0].id;
      this.show(app, type, id);
      this.select(app, type, id);
    });
    specimenSelect.addEventListener("change", () => {
      const type = classSelect.value,
        id = specimenSelect.value;
      if (id) this.select(app, type, id);
      else if (type === "neutrophil" && app.sim.state.cellType === "neutrophil") this.clear(app);
    });
  },
  async importFile(app) {
    if (app.sim.state.cellType !== "neutrophil") return;
    const { spriteInput, spriteStatus } = app,
      generation = ++app.spriteGeneration,
      file = spriteInput.files[0];
    if (!file) return;
    if (file.type !== "image/png" || file.size > 8 * 1024 * 1024) {
      spriteStatus.textContent = "Нужен PNG до 8 МБ.";
      return;
    }
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      if (generation !== app.spriteGeneration) return;
      this.validateImage(img);
      app.sprite = img;
      app.activeSpecimen = null;
      this.sync(app);
      spriteStatus.textContent =
        "Загружена модель: " + file.name + " (тип внешнего PNG не проверен)";
    } catch (e) {
      if (generation === app.spriteGeneration) spriteStatus.textContent = "Ошибка: " + e.message;
    } finally {
      URL.revokeObjectURL(url);
    }
  },
  validateImage(img) {
    if (
      !img.naturalWidth ||
      !img.naturalHeight ||
      img.naturalWidth > 2048 ||
      img.naturalHeight > 2048
    )
      throw Error("Неверные размеры PNG.");
    const c = document.createElement("canvas");
    c.width = img.naturalWidth;
    c.height = img.naturalHeight;
    const g = c.getContext("2d");
    g.drawImage(img, 0, 0);
    const data = g.getImageData(0, 0, c.width, c.height).data;
    let transparent = false,
      visible = false;
    for (let i = 3; i < data.length; i += 4) {
      if (data[i] === 0) transparent = true;
      if (data[i] > 0) visible = true;
      if (transparent && visible) break;
    }
    if (!transparent || !visible) throw Error("PNG должен содержать и клетку, и прозрачный фон.");
  },
  clear(app) {
    if (app.sim.state.cellType !== "neutrophil") return;
    app.spriteGeneration++;
    app.sprite = null;
    app.activeSpecimen = null;
    app.spriteInput.value = "";
    this.sync(app);
    app.spriteStatus.textContent = "Используется схема.";
  },
  show(app, type, selected) {
    const { specimenSelect, runtimeCatalog } = app;
    specimenSelect.replaceChildren();
    if (type === "neutrophil") specimenSelect.add(new Option("Схема / свой PNG", ""));
    for (const s of runtimeCatalog.groups[type]) specimenSelect.add(new Option(s.id, s.id));
    specimenSelect.value =
      selected || (type === "neutrophil" ? "" : runtimeCatalog.groups[type][0].id);
  },
  sync(app) {
    if (!app.runtimeCatalog) return;
    app.classSelect.value = app.sim.state.cellType;
    this.show(app, app.sim.state.cellType, app.activeSpecimen);
  },
  async select(app, type, id, role) {
    if (!app.runtimeCatalog) return;
    const generation = ++app.spriteGeneration;
    const sample = app.runtimeCatalog.groups[type].find((s) => s.id === id);
    if (!sample) {
      this.sync(app);
      return;
    }
    app.spriteStatus.textContent = "Загрузка модели: " + sample.id;
    try {
      const image = new Image();
      image.src = new URL(sample.spritePath, document.baseURI).href;
      await image.decode();
      if (generation !== app.spriteGeneration) return;
      if (image.naturalWidth !== sample.width || image.naturalHeight !== sample.height)
        throw Error("Размер модели не совпадает с каталогом");
      if (type !== app.sim.state.cellType || (role && role !== app.sim.state.lymph?.role))
        app.reset(type, role);
      app.sprite = image;
      app.activeSpecimen = sample.id;
      app.spriteInput.value = "";
      this.sync(app);
      app.spriteStatus.textContent =
        "Модель: " +
        sample.id +
        " · WBCAtt+ · доля ядра в площади клетки: " +
        Math.round(sample.nucleusFraction * 100) +
        "%";
    } catch (e) {
      if (generation === app.spriteGeneration) {
        this.sync(app);
        app.spriteStatus.textContent = "Ошибка модели: " + e.message;
      }
    }
  },
  launch(app, hash) {
    const groups = app.runtimeCatalog.groups;
    const fallback = { type: "neutrophil", id: groups.neutrophil[0].id };
    if (!hash) return fallback;
    const params = new URLSearchParams(hash.slice(1));
    const type = params.get("cell"),
      id = params.get("specimen"),
      role = params.get("role");
    const validRole =
      type === "lymphocyte"
        ? Object.hasOwn(CellTypes.LYMPH_ROLES, role)
        : !params.has("role");
    const count = type === "lymphocyte" ? 3 : 2;
    if (
      Object.hasOwn(groups, type) &&
      validRole &&
      [...params.keys()].length === count &&
      groups[type].some((sample) => sample.id === id)
    )
      return { type, id, role: role || undefined };
    app.catalogStatus.textContent += " Некорректная ссылка на сценарий: открыт стандартный.";
    return fallback;
  },
  init(app) {
    if (!globalThis.CELL_CATALOG) {
      if (location.hash) app.spriteStatus.textContent = "Для ссылки на сценарий нужна полная сборка.";
      return;
    }
    const { classSelect, specimenSelect, catalogStatus } = app;
    try {
      app.runtimeCatalog = CellTypes.catalog(globalThis.CELL_CATALOG);
      classSelect.replaceChildren();
      for (const c of Object.values(CellTypes.CLASSES)) classSelect.add(new Option(c.name, c.id));
      classSelect.disabled = specimenSelect.disabled = false;
      catalogStatus.textContent =
        "Каталог: " +
        app.runtimeCatalog.count +
        " моделей, по " +
        app.runtimeCatalog.perClass +
        " на тип. " +
        CellTypes.reviewText(app.runtimeCatalog.expertReview) +
        " Источник и лицензии — ATTRIBUTION.txt.";
      this.sync(app);
      const selected = this.launch(app, location.hash);
      this.select(app, selected.type, selected.id, selected.role);
    } catch (e) {
      app.runtimeCatalog = null;
      classSelect.disabled = specimenSelect.disabled = true;
      catalogStatus.textContent = "Ошибка каталога: " + e.message;
    }
  },
};
CellLoader.define(["cell-types.js", "cell-catalog-data.js"]);
