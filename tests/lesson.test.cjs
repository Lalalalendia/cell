const { test } = require("node:test");
const assert = require("node:assert/strict");
const lesson = require("../ui/lesson.js");

const roles = ["neutrophil", "eosinophil", "basophil", "monocyte", "b", "cd8", "nk"];
const completed = (key) =>
  ["b", "cd8", "nk"].includes(key)
    ? { done: true, cellType: "lymphocyte", lymph: { role: key } }
    : { done: true, cellType: key };

test("seven roles have two objectives with two distinct alternatives each", () => {
  assert.deepEqual(Object.keys(lesson.bank), roles);
  const prompts = new Set();
  for (const key of roles) {
    assert.equal(lesson.bank[key].length, 2);
    for (const topic of lesson.bank[key]) assert.equal(topic.length, 2);
    for (const [prompt, choices, correct, reason] of lesson.bank[key].flat()) {
      assert.ok(prompt && reason && !prompts.has(prompt));
      prompts.add(prompt);
      assert.equal(new Set(choices).size, 3);
      assert.ok(Number.isInteger(correct) && correct >= 0 && correct < choices.length);
    }
  }
  assert.equal(prompts.size, 28);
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

test("each session samples both objectives and preserves the correct answer text", () => {
  for (const key of roles) {
    const seen = new Set();
    const before = JSON.stringify(lesson.bank[key]);
    for (const value of [0, 0.999999]) {
      const session = lesson.create(completed(key), () => value);
      assert.equal(session.questions.length, 2);
      for (const [i, question] of session.questions.entries()) {
        const original = lesson.bank[key][i][value === 0 ? 0 : 1];
        assert.equal(question[0], original[0]);
        assert.equal(question[1][question[2]], original[1][original[2]]);
        assert.deepEqual([...question[1]].sort(), [...original[1]].sort());
        seen.add(question[0]);
      }
    }
    assert.equal(seen.size, 4);
    assert.equal(JSON.stringify(lesson.bank[key]), before);
  }
});

test("all six choice permutations keep the correct index and explanation", () => {
  for (const key of roles) {
    for (const original of lesson.bank[key].flat()) {
      const permutations = new Set();
      for (const a of [0.1, 0.5, 0.9]) {
        for (const b of [0.1, 0.9]) {
          const values = [a, b];
          const shuffled = lesson.shuffleChoices(original, () => values.shift());
          assert.equal(shuffled[1][shuffled[2]], original[1][original[2]]);
          assert.equal(shuffled[3], original[3]);
          permutations.add(JSON.stringify(shuffled[1]));
        }
      }
      assert.equal(permutations.size, 6);
    }
  }
});
