const { test } = require("node:test");
const assert = require("node:assert/strict");
const morphology = require("../atlas/morphology.js");
const types = require("../cell-types.js");

test("all five dataset classes have four educational fields", () => {
  assert.deepEqual(Object.keys(morphology.profiles).sort(), Object.keys(types.CLASSES).sort());
  for (const profile of Object.values(morphology.profiles)) {
    assert.deepEqual(Object.keys(profile).sort(), ["caution", "clue", "cytoplasm", "nucleus"]);
    for (const value of Object.values(profile))
      assert.ok(typeof value === "string" && value.length > 10);
  }
});
test("all 25 class pairs select the correct explanation and contrast", () => {
  for (const expected of Object.keys(types.CLASSES)) {
    for (const chosen of Object.keys(types.CLASSES)) {
      const result = morphology.explain(expected, chosen);
      assert.equal(result.expected, morphology.profiles[expected]);
      assert.equal(result.contrast, expected === chosen ? null : morphology.profiles[chosen]);
    }
  }
});
test("unknown and inherited class names cannot select an explanation", () => {
  for (const invalid of ["unknown", "toString", "__proto__", null]) {
    assert.throws(() => morphology.explain("neutrophil", invalid));
    assert.throws(() => morphology.explain(invalid, "neutrophil"));
  }
});
