const { test } = require("node:test");
const assert = require("node:assert/strict");
const q = require("../atlas/quiz.js");
const t = require("../cell-types.js");
function groups(size = 3) {
  return Object.fromEntries(
    Object.keys(t.CLASSES).map((id, i) => [
      id,
      Array.from({ length: size }, (_, j) => {
        const hash = String(i * size + j + 1).padStart(64, "0");
        return {
          id: id + j,
          cellType: id,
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
function rng() {
  let seed = 17;
  return () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
}
for (const mode of q.modes)
  test("balanced unique questions: " + mode, () => {
    const s = q.create(groups(), mode, rng());
    assert.equal(s.questions.length, 10);
    assert.equal(new Set(s.questions.map((x) => x.target.id)).size, 10);
    for (const id of Object.keys(s.stats))
      assert.equal(s.questions.filter((x) => x.target.cellType === id).length, 2);
    for (const x of s.questions) {
      assert.equal(x.choices.length, 5);
      assert.equal(new Set(x.choices.map((c) => c.cellType)).size, 5);
      assert.equal(x.choices.find((c) => c.id === x.correct).cellType, x.target.cellType);
    }
  });
test("exactly one response per question and guarded advance", () => {
  const s = q.create(groups(), "photo", rng()),
    first = q.current(s);
  assert.equal(q.next(s), false);
  assert.equal(q.choose(s, "invalid"), false);
  const wrong = first.choices.find((c) => c.id !== first.correct).id;
  assert.equal(q.choose(s, wrong), true);
  assert.equal(q.choose(s, first.correct), false);
  assert.deepEqual(s.stats[first.target.cellType], { attempted: 1, wrong: 1 });
  assert.equal(q.next(s), true);
  while (!s.done) {
    assert.ok(q.choose(s, q.current(s).correct));
    assert.ok(q.next(s));
  }
  assert.equal(q.current(s), null);
  assert.equal(q.choose(s, "invalid"), false);
  assert.equal(q.next(s), false);
  assert.equal(
    Object.values(s.stats).reduce((a, b) => a + b.attempted, 0),
    10,
  );
  assert.equal(
    Object.values(s.stats).reduce((a, b) => a + b.wrong, 0),
    1,
  );
});
test("new mode resets score and preserves original catalog", () => {
  const g = groups(),
    before = JSON.stringify(g),
    a = q.create(g, "photo", rng());
  q.choose(a, q.current(a).correct);
  const b = q.create(g, "reverse", rng());
  assert.equal(b.index, 0);
  assert.equal(b.answer, null);
  assert.ok(Object.values(b.stats).every((s) => s.attempted === 0 && s.wrong === 0));
  assert.equal(JSON.stringify(g), before);
});
test("bad mode, path, budget or repeated photograph fails closed", () => {
  assert.throws(() => q.create(groups(), "unknown"));
  for (const mutate of [
    (g) => (g.neutrophil[0].photoPath = "../evil.jpg"),
    (g) => (g.neutrophil[0].photoBytes = 512001),
    (g) => (g.neutrophil[0].photoWidth = 0),
    (g) => (g.neutrophil[1] = { ...g.neutrophil[0], id: "different" }),
  ]) {
    const g = groups();
    mutate(g);
    assert.throws(() => q.create(g, "photo"));
  }
});

test("balanced reserve is disjoint and never changes the original catalog", () => {
  const g = groups(30);
  const original = JSON.stringify(g);
  const pools = q.partition(g);
  assert.equal(pools.reserve, 6);
  for (const id of Object.keys(g)) {
    assert.equal(pools.practice[id].length, 24);
    assert.equal(pools.control[id].length, 6);
    assert.deepEqual([...pools.practice[id], ...pools.control[id]], g[id]);
  }
  const reserve = new Set(Object.values(pools.control).flat());
  for (const mode of q.modes) {
    const session = q.create(pools.practice, mode, rng());
    for (const question of session.questions) {
      assert.ok(!reserve.has(question.target));
      for (const choice of question.choices) assert.ok(!reserve.has(choice.row));
    }
  }
  const control = q.create(pools.control, "photo", rng());
  assert.equal(control.questions.length, 10);
  assert.ok(control.questions.every((question) => reserve.has(question.target)));
  assert.equal(JSON.stringify(g), original);
});

test("small reviewed catalogs keep all training rows and cross-pool duplicates fail closed", () => {
  for (const size of [1, 2, 9]) {
    const g = groups(size);
    const pools = q.partition(g);
    assert.equal(pools.reserve, 0);
    assert.equal(pools.control, null);
    assert.deepEqual(pools.practice, g);
  }
  const g = groups(30);
  g.neutrophil[29] = { ...g.neutrophil[0], id: "duplicate" };
  assert.throws(() => q.partition(g));
});
