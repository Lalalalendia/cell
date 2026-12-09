/* Local function-question history, independent of atlas specimen history. */
const CellLessonHistory = {
  key: "cell.lesson.history.v1",
  limit: 1000000,
  names: Object.freeze({
    neutrophil: "Нейтрофил",
    eosinophil: "Эозинофил",
    basophil: "Базофил",
    monocyte: "Моноцит",
    b: "B-клетка",
    cd8: "CD8⁺ T-клетка",
    nk: "NK-клетка",
  }),
  empty() {
    return {
      schema: 1,
      roles: Object.fromEntries(
        Object.keys(this.names).map((role) => [role, { completed: 0, correct: 0 }]),
      ),
    };
  },
  validStat(stat) {
    return (
      stat &&
      Number.isSafeInteger(stat.completed) &&
      stat.completed >= 0 &&
      stat.completed <= this.limit &&
      Number.isSafeInteger(stat.correct) &&
      stat.correct >= 0 &&
      stat.correct <= 2 * stat.completed
    );
  },
  decode(raw) {
    const history = this.empty();
    if (raw === null) return history;
    if (typeof raw !== "string" || raw.length > 4096) throw Error("Invalid lesson history");
    const saved = JSON.parse(raw);
    if (saved?.schema !== 1 || !saved.roles || Object.keys(saved.roles).length !== 7)
      throw Error("Invalid lesson history schema");
    for (const role of Object.keys(this.names)) {
      if (!Object.hasOwn(saved.roles, role) || !this.validStat(saved.roles[role]))
        throw Error("Invalid lesson history entry");
      const { completed, correct } = saved.roles[role];
      history.roles[role] = { completed, correct };
    }
    return history;
  },
  open(storage) {
    let raw;
    try {
      raw = storage.getItem(this.key);
    } catch {
      return { history: this.empty(), status: "unavailable" };
    }
    try {
      return { history: this.decode(raw), status: "ready" };
    } catch {
      return { history: this.empty(), status: "invalid" };
    }
  },
  save(storage, history) {
    try {
      storage.setItem(this.key, JSON.stringify(history));
      return "saved";
    } catch {
      return "unavailable";
    }
  },
  record(history, role, score) {
    if (!Object.hasOwn(this.names, role) || !Number.isInteger(score) || score < 0 || score > 2)
      throw Error("Invalid lesson result");
    const stat = history.roles[role];
    if (stat.completed === this.limit) return false;
    stat.completed++;
    stat.correct += score;
    return true;
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellLessonHistory;
else CellLoader.define([]);
