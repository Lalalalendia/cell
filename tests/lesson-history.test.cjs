const { test } = require("node:test");
const assert = require("node:assert/strict");
const h = require("../ui/lesson-history.js");

const storage = () => {
  const values = new Map();
  return {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
  };
};

test("completed function checks accumulate independently for all seven roles", () => {
  const store = storage();
  const data = h.open(store).history;
  for (const role of Object.keys(h.names)) {
    assert.equal(h.record(data, role, 0), true);
    assert.equal(h.record(data, role, 2), true);
    assert.deepEqual(data.roles[role], { completed: 2, correct: 2 });
  }
  h.record(data, "nk", 1);
  assert.deepEqual(data.roles.nk, { completed: 3, correct: 3 });
  assert.equal(h.save(store, data), "saved");
  assert.deepEqual(h.open(store), { history: data, status: "ready" });
});

test("unknown roles, noninteger scores and out of range values cannot be recorded", () => {
  const data = h.empty();
  for (const [role, score] of [
    ["__proto__", 1],
    ["lymphocyte", 2],
    ["nk", -1],
    ["nk", 3],
    ["nk", 0.5],
    ["nk", "1"],
  ])
    assert.throws(() => h.record(data, role, score));
  assert.deepEqual(data, h.empty());
});

test("invalid saved history is isolated from other keys and never interpreted as a score", () => {
  const store = storage();
  store.setItem("cell.atlas.history.v1:fixture", "untouched");
  for (const mutate of [
    (x) => (x.schema = 2),
    (x) => delete x.roles.b,
    (x) => (x.roles.extra = { completed: 0, correct: 0 }),
    (x) => (x.roles.nk.correct = 1),
    (x) => (x.roles.nk.completed = -1),
    (x) => (x.roles.nk.completed = h.limit + 1),
  ]) {
    const data = h.empty();
    mutate(data);
    store.setItem(h.key, JSON.stringify(data));
    assert.deepEqual(h.open(store), { history: h.empty(), status: "invalid" });
  }
  store.setItem(h.key, "{broken");
  assert.equal(h.open(store).status, "invalid");
  store.setItem(h.key, "x".repeat(4097));
  assert.equal(h.open(store).status, "invalid");
  h.save(store, h.empty());
  assert.equal(store.getItem("cell.atlas.history.v1:fixture"), "untouched");
  assert.equal(h.open(store).status, "ready");
});

test("blocked storage is nonfatal and in-memory progress remains available", () => {
  const blocked = {
    getItem() {
      throw Error("blocked");
    },
    setItem() {
      throw Error("blocked");
    },
  };
  const result = h.open(blocked);
  assert.equal(result.status, "unavailable");
  h.record(result.history, "b", 1);
  assert.equal(h.save(blocked, result.history), "unavailable");
  assert.deepEqual(result.history.roles.b, { completed: 1, correct: 1 });
  assert.equal(h.open(null).status, "unavailable");
});

test("counter saturation does not overflow or change the denominator", () => {
  const data = h.empty();
  data.roles.cd8 = { completed: h.limit, correct: 2 * h.limit };
  assert.equal(h.record(data, "cd8", 2), false);
  assert.equal(data.roles.cd8.completed, h.limit);
  assert.equal(data.roles.cd8.correct, 2 * h.limit);
});
