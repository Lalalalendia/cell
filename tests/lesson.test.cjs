const { test } = require("node:test");
const assert = require("node:assert/strict");
const lesson = require("../ui/lesson.js");

const roles = ["neutrophil", "eosinophil", "basophil", "monocyte", "b", "cd8", "nk"];
const completed = (key) =>
  ["b", "cd8", "nk"].includes(key)
    ? { done: true, cellType: "lymphocyte", lymph: { role: key } }
    : { done: true, cellType: key };

test("seven roles each have two distinct, answerable questions", () => {
  assert.deepEqual(Object.keys(lesson.bank), roles);
  const prompts = new Set();
  for (const key of roles) {
    const session = lesson.create(completed(key));
    assert.equal(session.questions.length, 2);
    for (const [prompt, choices, correct, reason] of session.questions) {
      assert.ok(prompt && reason && !prompts.has(prompt));
      prompts.add(prompt);
      assert.equal(new Set(choices).size, 3);
      assert.ok(Number.isInteger(correct) && correct >= 0 && correct < choices.length);
    }
  }
  assert.equal(prompts.size, 14);
});

test("incomplete or unknown scenario cannot start a function check", () => {
  assert.equal(lesson.create({ ...completed("b"), done: false }), null);
  assert.equal(lesson.create(completed("__proto__")), null);
  assert.equal(lesson.create({ done: true, cellType: "lymphocyte" }), null);
});

test("all seven roles score once per explicit answer and restart cleanly", () => {
  for (const key of roles) {
    const s = lesson.create(completed(key));
    assert.equal(lesson.next(s), false);
    assert.equal(lesson.choose(s, -1), false);
    assert.equal(lesson.choose(s, "0"), false);
    const correct = lesson.current(s)[2];
    assert.equal(lesson.choose(s, (correct + 1) % 3), true);
    assert.equal(s.score, 0);
    assert.equal(lesson.choose(s, correct), false);
    assert.equal(lesson.next(s), true);
    assert.equal(lesson.choose(s, lesson.current(s)[2]), true);
    assert.equal(s.score, 1);
    assert.equal(lesson.next(s), true);
    assert.equal(lesson.current(s), null);
    assert.equal(lesson.choose(s, 0), false);
    assert.equal(lesson.next(s), false);
    assert.equal(lesson.create(completed(key)).score, 0);
  }
});
