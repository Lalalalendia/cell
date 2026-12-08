const { test } = require("node:test");
const assert = require("node:assert/strict");
const h = require("../atlas/history.js");
const q = require("../atlas/quiz.js");
const identity = "a".repeat(64);
const ids = ["neutrophil", "eosinophil", "basophil", "lymphocyte", "monocyte"];
function groups() {
  return Object.fromEntries(
    ids.map((cellType, i) => [
      cellType,
      Array.from({ length: 20 }, (_, j) => {
        const hash = (i * 20 + j + 1).toString(16).padStart(64, "0");
        return {
          id: cellType + j,
          cellType,
          photoSha256: hash,
          photoPath: "assets/photos/" + hash + ".jpg",
          photoBytes: 120,
          photoWidth: 100,
          photoHeight: 100,
        };
      }),
    ]),
  );
}
function memory() {
  const values = new Map();
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
}
const same = (rows) => [...rows];
test("history survives reload and isolates modes and catalog identities", () => {
  const g = groups();
  const storage = memory();
  const state = h.open(storage, identity, g);
  assert.equal(state.status, "ready");
  h.record(state.history, "photo", g.neutrophil[0], false);
  h.record(state.history, "sprite", g.neutrophil[0], true);
  assert.ok(h.save(storage, state.history));
  const saved = h.open(storage, identity, g).history;
  assert.deepEqual(saved, state.history);
  assert.deepEqual(h.summary(saved, "photo", g).neutrophil, {
    attempted: 1,
    wrong: 1,
    pending: 1,
  });
  assert.equal(h.summary(saved, "sprite", g).neutrophil.wrong, 0);
  assert.equal(h.summary(saved, "reverse", g).neutrophil.attempted, 0);
  assert.equal(
    h.summary(h.open(storage, "b".repeat(64), g).history, "photo", g).neutrophil.attempted,
    0,
  );
});
test("review includes only pending specimens in selected mode and clears on success", () => {
  const g = groups();
  const state = h.empty(identity);
  h.record(state, "photo", g.neutrophil[0], false);
  h.record(state, "photo", g.basophil[1], false);
  h.record(state, "sprite", g.monocyte[0], false);
  assert.deepEqual(h.targets(g, state, "photo", "review", same), [g.neutrophil[0], g.basophil[1]]);
  h.record(state, "photo", g.neutrophil[0], true);
  assert.deepEqual(h.targets(g, state, "photo", "review", same), [g.basophil[1]]);
  assert.deepEqual(h.summary(state, "photo", g).neutrophil, { attempted: 2, wrong: 1, pending: 0 });
  h.record(state, "photo", g.basophil[1], true);
  const empty = q.create(g, "photo", () => 0.5, h.targets(g, state, "photo", "review", same));
  assert.equal(empty.done, true);
  assert.equal(q.current(empty), null);
  assert.equal(q.choose(empty, "neutrophil"), false);
});
test("review is limited to ten distinct pending rows", () => {
  const g = groups();
  const state = h.empty(identity);
  for (const row of g.neutrophil) h.record(state, "reverse", row, false);
  const rows = h.targets(g, state, "reverse", "review", same);
  assert.equal(rows.length, 10);
  assert.equal(new Set(rows.map((row) => row.id)).size, 10);
  assert.equal(q.create(g, "reverse", () => 0.5, rows).questions.length, 10);
});
test("weak training uses error rate but keeps all five classes", () => {
  const g = groups();
  const state = h.empty(identity);
  assert.equal(h.targets(g, state, "photo", "weak", same), null);
  for (const row of g.neutrophil.slice(0, 10)) h.record(state, "photo", row, true);
  h.record(state, "photo", g.neutrophil[0], false);
  h.record(state, "photo", g.basophil[9], false);
  assert.equal(h.weakest(state, "photo", g), "basophil");
  const targets = h.targets(g, state, "photo", "weak", same);
  assert.equal(targets.length, 10);
  assert.equal(targets.filter((r) => r.cellType === "basophil").length, 4);
  assert.ok(targets.includes(g.basophil[9]));
  assert.equal(new Set(targets.map((r) => r.cellType)).size, 5);
  assert.equal(new Set(targets.map((r) => r.id)).size, 10);
});
test("corrupt and unknown history entries fail safely; blocked storage is nonfatal", () => {
  const g = groups();
  const storage = memory();
  for (const raw of [
    "{",
    '{"schema":2}',
    JSON.stringify({ ...h.empty(identity), modes: { photo: [] } }),
  ]) {
    storage.setItem(h.key(identity), raw);
    assert.equal(h.open(storage, identity, g).status, "invalid");
  }
  const state = h.empty(identity);
  state.modes.photo["c".repeat(64)] = { attempted: 1, wrong: 1, pending: true };
  h.save(storage, state);
  assert.equal(h.open(storage, identity, g).status, "invalid");
  delete state.modes.photo["c".repeat(64)];
  state.modes.photo[g.neutrophil[0].photoSha256] = { attempted: 1, wrong: 2, pending: true };
  h.save(storage, state);
  assert.equal(h.open(storage, identity, g).status, "invalid");
  assert.equal(h.open(null, identity, g).status, "unavailable");
  assert.equal(h.save(null, h.empty(identity)), false);
});
test("selected targets reject foreign objects and duplicates", () => {
  const g = groups();
  assert.throws(() => q.create(g, "photo", () => 0.5, [g.neutrophil[0], g.neutrophil[0]]));
  assert.throws(() => q.create(g, "photo", () => 0.5, [{ ...g.neutrophil[0] }]));
});

test("verified expansion copies compatible history once without altering old records", () => {
  const g = groups();
  const storage = memory();
  const old = h.empty(identity);
  h.record(old, "photo", g.neutrophil[0], false);
  h.record(old, "sprite", g.eosinophil[1], true);
  h.save(storage, old);
  const oldRaw = storage.getItem(h.key(identity));
  const nextId = "b".repeat(64);
  const migrated = h.open(storage, nextId, g, identity);
  assert.equal(migrated.status, "migrated");
  assert.equal(migrated.history.catalogId, nextId);
  assert.deepEqual(migrated.history.modes, old.modes);
  assert.equal(storage.getItem(h.key(identity)), oldRaw);
  h.record(migrated.history, "photo", g.neutrophil[0], true);
  h.save(storage, migrated.history);
  assert.equal(
    h.open(storage, nextId, g, identity).history.modes.photo[g.neutrophil[0].photoSha256].pending,
    false,
  );
  h.save(storage, h.empty(nextId));
  assert.deepEqual(h.open(storage, nextId, g, identity).history, h.empty(nextId));
});
test("migration rejects incompatible rows and never overwrites existing history", () => {
  const g = groups();
  const storage = memory();
  const old = h.empty(identity);
  old.modes.photo["f".repeat(64)] = { attempted: 1, wrong: 1, pending: true };
  h.save(storage, old);
  const nextId = "b".repeat(64);
  assert.equal(h.open(storage, nextId, g, identity).status, "invalid");
  assert.equal(storage.getItem(h.key(nextId)), null);
  const current = h.empty(nextId);
  h.record(current, "photo", g.monocyte[0], true);
  h.save(storage, current);
  assert.deepEqual(h.open(storage, nextId, g, identity).history, current);
});
test("migration remains usable if writing the new key is blocked", () => {
  const g = groups();
  const old = h.empty(identity);
  h.record(old, "photo", g.neutrophil[0], false);
  const storage = {
    getItem: (key) => (key === h.key(identity) ? JSON.stringify(old) : null),
    setItem: () => {
      throw Error("blocked");
    },
  };
  const migrated = h.open(storage, "b".repeat(64), g, identity);
  assert.equal(migrated.status, "unavailable");
  assert.deepEqual(migrated.history.modes, old.modes);
});
