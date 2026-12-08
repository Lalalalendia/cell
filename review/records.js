/* Pure review worksheet rules. Nothing is approved by default. */
const CellReviewRecords = {
  fields: Object.freeze([
    "catalog_sha256",
    "id",
    "dataset_class",
    "cohort",
    "priority_reasons",
    "photo",
    "mask",
    "sprite",
    "photo_sha256",
    "mask_sha256",
    "sprite_sha256",
    "nucleus_fraction",
    "foreground_pixels",
    "largest_component_fraction",
    "technical_status",
    "expert_status",
    "reviewer",
    "label_assessment",
    "mask_assessment",
    "decision",
    "notes",
  ]),
  editable: Object.freeze([
    "expert_status",
    "reviewer",
    "label_assessment",
    "mask_assessment",
    "decision",
    "notes",
  ]),
  classes: Object.freeze({
    neutrophil: "Нейтрофил",
    eosinophil: "Эозинофил",
    basophil: "Базофил",
    lymphocyte: "Лимфоцит",
    monocyte: "Моноцит",
  }),
  hash(value) {
    return typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
  },
  path(value) {
    return (
      typeof value === "string" &&
      /^[A-Za-z0-9_./-]+$/.test(value) &&
      value.split("/").every((part) => part && part !== "." && part !== "..")
    );
  },
  blank() {
    return Object.fromEntries(
      this.editable.map((key) => [key, key === "expert_status" ? "pending" : ""]),
    );
  },
  sameFields(fields) {
    return (
      Array.isArray(fields) &&
      fields.length === this.fields.length &&
      new Set(fields).size === fields.length &&
      this.fields.every((key) => fields.includes(key))
    );
  },
  normalize(values) {
    const out = Object.fromEntries(
      this.editable.map((key) => [key, String(values[key] ?? "").trim()]),
    );
    // Avoid spreadsheet formulas in human-entered free text; keep the exact saved value otherwise.
    for (const [key, limit] of [
      ["reviewer", 150],
      ["notes", 2000],
    ]) {
      if (
        out[key].length > limit ||
        /^[=+@-]/.test(out[key]) ||
        /[\u0000-\u0008\u000B\u000C\u000E-\u001F]/.test(out[key])
      )
        throw Error("Недопустимый текст или формула в поле " + key);
    }
    this.status(out);
    return out;
  },
  status(row) {
    if (row.expert_status === "pending") {
      if (this.editable.slice(1).some((key) => row[key]))
        throw Error("Черновая строка содержит заключение");
      return "pending";
    }
    if (row.expert_status !== "reviewed" || !row.reviewer) throw Error("Укажите проверяющего");
    if (!["agree", "disagree", "uncertain"].includes(row.label_assessment))
      throw Error("Оцените разметку");
    if (!["adequate", "needs_correction", "uncertain"].includes(row.mask_assessment))
      throw Error("Оцените маску");
    if (row.decision === "accept") {
      if (row.label_assessment !== "agree" || row.mask_assessment !== "adequate")
        throw Error("Принятие требует согласия с классом и адекватной маски");
      return "accepted";
    }
    if (!["reject", "uncertain"].includes(row.decision) || !row.notes)
      throw Error("Для отклонения или сомнения укажите причину");
    return row.decision === "reject" ? "rejected" : "uncertain";
  },
  validateBase(row, sourceHash) {
    if (
      !row ||
      !this.sameFields(Object.keys(row)) ||
      this.fields.some((key) => typeof row[key] !== "string")
    )
      throw Error("Invalid review row");
    if (
      row.catalog_sha256 !== sourceHash ||
      !/^[A-Za-z0-9_-]+$/.test(row.id) ||
      !Object.hasOwn(this.classes, row.dataset_class) ||
      row.technical_status !== "technical_pass"
    )
      throw Error("Invalid specimen identity");
    for (const key of ["photo", "mask", "sprite"]) {
      if (!this.path(row[key]) || !this.hash(row[key + "_sha256"]))
        throw Error("Invalid image identity");
    }
    if (this.status(this.normalize(row)) !== "pending") throw Error("Template must be pending");
  },
  create(data) {
    if (
      !data ||
      data.schema !== 1 ||
      !this.hash(data.catalogSha256) ||
      !this.sameFields(data.fields) ||
      !Array.isArray(data.rows) ||
      !data.rows.length ||
      data.rows.length > 500
    )
      throw Error("Invalid review template");
    const base = new Map();
    for (const row of data.rows) {
      this.validateBase(row, data.catalogSha256);
      if (base.has(row.id)) throw Error("Duplicate review specimen");
      base.set(row.id, Object.freeze({ ...row }));
    }
    return { sourceHash: data.catalogSha256, base, current: new Map(base) };
  },
  merge(base, values) {
    return Object.freeze({ ...base, ...this.normalize(values) });
  },
  save(state, id, values) {
    if (!state.base.has(id)) throw Error("Unknown specimen");
    const row = this.merge(state.base.get(id), values);
    state.current.set(id, row);
    return row;
  },
  importRows(state, table) {
    const [fields, ...rows] = table;
    if (!this.sameFields(fields) || rows.length !== state.base.size)
      throw Error("CSV: неполный или неверный набор");
    const next = new Map();
    for (const cells of rows) {
      if (cells.length !== fields.length) throw Error("CSV: неверное число столбцов");
      const row = Object.fromEntries(fields.map((key, i) => [key, cells[i]]));
      const base = state.base.get(row.id);
      if (!base || next.has(row.id)) throw Error("CSV: неизвестный или повторный экземпляр");
      for (const key of this.fields) {
        if (!this.editable.includes(key) && row[key] !== base[key])
          throw Error("CSV: изменён исходный каталог");
      }
      next.set(row.id, this.merge(base, row));
    }
    state.current = next;
  },
  rows(state) {
    return [...state.base.keys()].map((id) => state.current.get(id));
  },
  filter(state, cell, status) {
    return this.rows(state).filter((row) => {
      if (cell !== "all" && row.dataset_class !== cell) return false;
      if (status === "priority") return !!row.priority_reasons && this.status(row) === "pending";
      return status === "all" || this.status(row) === status;
    });
  },
  counts(state) {
    const counts = { pending: 0, accepted: 0, rejected: 0, uncertain: 0 };
    for (const row of state.current.values()) counts[this.status(row)]++;
    return counts;
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellReviewRecords;
