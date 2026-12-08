/* Per-catalog, per-mode learning history. No network, DOM or server. */
const CellAtlasHistory = {
  modes: Object.freeze(["photo", "sprite", "reverse"]),
  key(catalogId) {
    if (!/^[a-f0-9]{64}$/.test(catalogId)) throw Error("Invalid catalog identity");
    return "cell.atlas.history.v1:" + catalogId;
  },
  empty(catalogId) {
    this.key(catalogId);
    return {
      schema: 1,
      catalogId,
      modes: Object.fromEntries(this.modes.map((mode) => [mode, {}])),
    };
  },
  validStat(stat) {
    return (
      stat &&
      Number.isSafeInteger(stat.attempted) &&
      stat.attempted > 0 &&
      stat.attempted <= 1000000000 &&
      Number.isSafeInteger(stat.wrong) &&
      stat.wrong >= 0 &&
      stat.wrong <= stat.attempted &&
      typeof stat.pending === "boolean" &&
      (!stat.pending || stat.wrong > 0)
    );
  },
  decode(raw, catalogId, groups) {
    const history = this.empty(catalogId);
    if (raw === null) return history;
    if (typeof raw !== "string" || raw.length > 2000000) throw Error("Invalid history size");
    const saved = JSON.parse(raw);
    if (saved?.schema !== 1 || saved.catalogId !== catalogId)
      throw Error("Invalid history identity");
    const known = new Set(
      Object.values(groups)
        .flat()
        .map((row) => row.photoSha256),
    );
    for (const mode of this.modes) {
      const entries = saved.modes?.[mode];
      if (!entries || typeof entries !== "object" || Array.isArray(entries))
        throw Error("Invalid history mode");
      for (const [hash, stat] of Object.entries(entries)) {
        if (!known.has(hash) || !this.validStat(stat)) throw Error("Invalid history entry");
        history.modes[mode][hash] = {
          attempted: stat.attempted,
          wrong: stat.wrong,
          pending: stat.pending,
        };
      }
    }
    return history;
  },
  open(storage, catalogId, groups, previous = null) {
    const history = this.empty(catalogId);
    if (!storage) return { history, status: "unavailable" };
    let raw;
    try {
      raw = storage.getItem(this.key(catalogId));
    } catch {
      return { history, status: "unavailable" };
    }
    try {
      if (raw === null && previous && previous !== catalogId)
        return this.migrate(storage, catalogId, groups, previous, history);
      return { history: this.decode(raw, catalogId, groups), status: "ready" };
    } catch {
      return { history, status: "invalid" };
    }
  },
  migrate(storage, catalogId, groups, previous, empty) {
    const raw = storage.getItem(this.key(previous));
    if (raw === null) return { history: empty, status: "ready" };
    const history = this.decode(raw, previous, groups);
    history.catalogId = catalogId;
    return { history, status: this.save(storage, history) ? "migrated" : "unavailable" };
  },
  save(storage, history) {
    try {
      storage.setItem(this.key(history.catalogId), JSON.stringify(history));
      return true;
    } catch {
      return false;
    }
  },
  record(history, mode, row, correct) {
    const hash = row.photoSha256;
    if (!this.modes.includes(mode) || !/^[a-f0-9]{64}$/.test(hash) || typeof correct !== "boolean")
      throw Error("Invalid answer record");
    const entries = history.modes[mode];
    const stat = entries[hash] || { attempted: 0, wrong: 0, pending: false };
    if (stat.attempted < 1000000000) {
      stat.attempted++;
      if (!correct) stat.wrong++;
    }
    stat.pending = !correct;
    entries[hash] = stat;
  },
  summary(history, mode, groups) {
    const entries = history.modes[mode];
    return Object.fromEntries(
      Object.entries(groups).map(([id, rows]) => {
        const stat = { attempted: 0, wrong: 0, pending: 0 };
        for (const row of rows) {
          const value = entries[row.photoSha256];
          if (!value) continue;
          stat.attempted += value.attempted;
          stat.wrong += value.wrong;
          stat.pending += Number(value.pending);
        }
        return [id, stat];
      }),
    );
  },
  missed(history, mode, rows) {
    return rows.filter((row) => history.modes[mode][row.photoSha256]?.pending);
  },
  weakest(history, mode, groups) {
    const scores = Object.entries(this.summary(history, mode, groups)).filter(
      ([, stat]) => stat.wrong > 0,
    );
    scores.sort(
      ([a, x], [b, y]) =>
        y.wrong / y.attempted - x.wrong / x.attempted || y.wrong - x.wrong || a.localeCompare(b),
    );
    return scores[0]?.[0] || null;
  },
  mixedTargets(groups, weak, history, mode, shuffle) {
    const rows = groups[weak];
    const missed = this.missed(history, mode, rows);
    const preferred = shuffle(missed).concat(shuffle(rows.filter((row) => !missed.includes(row))));
    const selected = preferred.slice(0, 4);
    const others = Object.entries(groups).filter(([id]) => id !== weak);
    for (const [, group] of others) selected.push(shuffle(group)[0]);
    const pool = shuffle(others.flatMap(([, group]) => group)).filter(
      (row) => !selected.includes(row),
    );
    selected.push(...pool.slice(0, Math.max(0, 10 - selected.length)));
    return selected;
  },
  targets(groups, history, mode, strategy, shuffle) {
    if (strategy === "balanced") return null;
    if (strategy === "review")
      return shuffle(this.missed(history, mode, Object.values(groups).flat())).slice(0, 10);
    if (strategy !== "weak") throw Error("Unknown training strategy");
    const weak = this.weakest(history, mode, groups);
    return weak ? this.mixedTargets(groups, weak, history, mode, shuffle) : null;
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellAtlasHistory;
