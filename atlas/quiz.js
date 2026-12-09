/* Pure quiz logic; no DOM, storage or game dependencies. */
const CellAtlasQuiz = {
  modes: Object.freeze(["photo", "sprite", "reverse"]),
  validPhoto(s) {
    return (
      /^[a-f0-9]{64}$/.test(s.photoSha256) &&
      ["jpg", "png"].some((ext) => s.photoPath === "assets/photos/" + s.photoSha256 + "." + ext) &&
      Number.isInteger(s.photoBytes) &&
      s.photoBytes > 0 &&
      s.photoBytes <= 512000 &&
      Number.isInteger(s.photoWidth) &&
      Number.isInteger(s.photoHeight) &&
      s.photoWidth > 0 &&
      s.photoWidth <= 2048 &&
      s.photoHeight > 0 &&
      s.photoHeight <= 2048
    );
  },
  shuffle(items, random) {
    const out = [...items];
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(random() * (i + 1));
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  },
  question(groups, target, mode, random) {
    const classes = Object.keys(groups);
    if (mode !== "reverse") {
      return {
        target,
        choices: this.shuffle(
          classes.map((id) => ({ id, cellType: id })),
          random,
        ),
        correct: target.cellType,
      };
    }
    const rows = classes.map((id) =>
      id === target.cellType ? target : this.shuffle(groups[id], random)[0],
    );
    return {
      target,
      choices: this.shuffle(
        rows.map((row) => ({ id: row.id, cellType: row.cellType, row })),
        random,
      ),
      correct: target.id,
    };
  },
  validateGroups(groups) {
    const classes = Object.keys(groups);
    if (
      classes.length !== 5 ||
      classes.some(
        (id) =>
          !groups[id].length || groups[id].some((s) => s.cellType !== id || !this.validPhoto(s)),
      )
    )
      throw Error("Missing or invalid photo catalog");
    const all = Object.values(groups).flat();
    if (
      new Set(all.map((s) => s.id)).size !== all.length ||
      new Set(all.map((s) => s.photoSha256)).size !== all.length
    )
      throw Error("Duplicate quiz specimens");
    return { classes, all };
  },
  partition(groups) {
    const { classes } = this.validateGroups(groups);
    const smallest = Math.min(...classes.map((id) => groups[id].length));
    const reserve = smallest >= 10 ? Math.floor(smallest / 5) : 0;
    const practice = {};
    const control = {};
    for (const id of classes) {
      const rows = groups[id];
      practice[id] = rows.slice(0, rows.length - reserve);
      control[id] = rows.slice(rows.length - reserve);
    }
    return { practice, control: reserve ? control : null, reserve };
  },
  create(groups, mode, random = Math.random, selected = null) {
    if (!this.modes.includes(mode)) throw Error("Unknown quiz mode");
    const { classes, all } = this.validateGroups(groups);
    const n = Math.min(2, ...classes.map((id) => groups[id].length));
    const targets = this.selectTargets(groups, all, n, selected, random);
    return {
      mode,
      questions: targets.map((row) => this.question(groups, row, mode, random)),
      index: 0,
      answer: null,
      done: targets.length === 0,
      stats: Object.fromEntries(classes.map((id) => [id, { attempted: 0, wrong: 0 }])),
    };
  },
  selectTargets(groups, all, n, selected, random) {
    if (selected === null)
      return this.shuffle(
        Object.keys(groups).flatMap((id) => this.shuffle(groups[id], random).slice(0, n)),
        random,
      );
    if (
      !Array.isArray(selected) ||
      selected.length > 10 ||
      new Set(selected).size !== selected.length ||
      selected.some((row) => !all.includes(row))
    )
      throw Error("Invalid selected targets");
    return this.shuffle(selected, random);
  },
  current(session) {
    return session.done ? null : session.questions[session.index];
  },
  choose(session, id) {
    const q = this.current(session);
    if (!q || session.answer !== null || !q.choices.some((c) => c.id === id)) return false;
    session.answer = id;
    const stat = session.stats[q.target.cellType];
    stat.attempted++;
    if (id !== q.correct) stat.wrong++;
    return true;
  },
  next(session) {
    if (session.done || session.answer === null) return false;
    session.index++;
    session.answer = null;
    session.done = session.index === session.questions.length;
    return true;
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellAtlasQuiz;
