const { test } = require("node:test");
const assert = require("node:assert/strict");
const t = require("../cell-types.js");
const samples = () =>
  Object.keys(t.CLASSES).map((cellType, i) => ({
    cellType,
    id: "specimen_" + i,
    sha256: String(i + 1).repeat(64),
    width: 100,
    height: 90,
    nucleusFraction: 0.4,
    spritePath: `assets/models/${cellType}/${String(i + 1).repeat(64)}.png`,
    spriteBytes: 1234,
  }));
test("five classes and separate gameplay definitions", () => {
  assert.equal(Object.keys(t.CLASSES).length, 5);
  assert.equal(t.get("neutrophil").behavior, "neutrophil");
  assert.equal(t.get("lymphocyte").behavior, "lymphocyte");
  assert.equal(t.BEHAVIORS.preview.engulf, false);
  assert.equal(t.BEHAVIORS.preview.chemotaxis, false);
});
test("catalog groups and class facts are immutable", () => {
  const c = t.catalog({ schema: 2, samples: samples() });
  assert.equal(c.count, 5);
  assert.equal(c.perClass, 1);
  assert.ok(Object.isFrozen(c.groups.neutrophil));
  assert.ok(Object.isFrozen(t.get("neutrophil").diameterUm));
});
test("catalog rejects duplicate, unknown and unbalanced records", () => {
  for (const change of [
    (s) => (s[1].id = s[0].id),
    (s) => (s[1].sha256 = s[0].sha256),
    (s) => (s[1].cellType = "unknown"),
    (s) => s.pop(),
    (s) => (s[0].spritePath = "https://example.com/image.png"),
    (s) => (s[0].spritePath = "../image.png"),
    (s) => (s[0].spritePath = "assets/models/neutrophil/other.png"),
    (s) => (s[0].spriteBytes = 512001),
    (s) => (s[0].spriteBytes = 0),
    (s) => (s[0].dataUrl = "data:image/png;base64,AAAA"),
    (s) => (s[0].width = 0),
  ]) {
    const rows = samples();
    change(rows);
    assert.throws(() => t.catalog({ schema: 2, samples: rows }));
  }
});

test("eosinophil action is separate and finite", () => {
  const b = t.BEHAVIORS[t.get("eosinophil").behavior];
  assert.equal(b.degranulate, true);
  assert.equal(b.engulf, false);
  assert.equal(b.chemotaxis, false);
  assert.equal(b.burstDamage * b.bursts, 100);
  assert.notEqual(b, t.BEHAVIORS.neutrophil);
});

test("basophil has a separate histamine observation profile", () => {
  const b = t.BEHAVIORS[t.get("basophil").behavior];
  assert.equal(b.histamine, true);
  assert.equal(b.engulf, false);
  assert.equal(b.chemotaxis, false);
  assert.ok(!b.degranulate);
  assert.ok(b.observationSeconds > 0);
  assert.notEqual(b, t.BEHAVIORS.eosinophil);
});

test("monocyte profile defines a distinct staged scenario", () => {
  const b = t.BEHAVIORS[t.get("monocyte").behavior];
  assert.equal(b.monocyte, true);
  assert.equal(b.engulf, false);
  assert.ok(b.crossingSeconds > 0 && b.differentiationSeconds > b.crossingSeconds);
  assert.ok(b.macrophageRadius > t.get("monocyte").gameRadius);
  assert.notEqual(b, t.BEHAVIORS.neutrophil);
});

test("three immutable functional roles share only the generic lymphocyte class", () => {
  assert.equal(Object.keys(t.CLASSES).length, 5);
  assert.deepEqual(Object.keys(t.LYMPH_ROLES), ["b", "cd8", "nk"]);
  assert.ok(Object.isFrozen(t.LYMPH_ROLES) && Object.isFrozen(t.getLymphRole("b")));
  assert.throws(() => t.getLymphRole("cd4"), /Unknown lymphocyte role/);
  assert.equal(t.BEHAVIORS.lymphocyte.engulf, false);
  assert.equal(t.BEHAVIORS.lymphocyte.lymphocyte, true);
});

test("schema 2 rejects old inline catalogs and accepts exact texture budget", () => {
  const rows = samples();
  assert.throws(() => t.catalog({ schema: 1, samples: rows }), /Invalid runtime catalog/);
  rows[0].spriteBytes = 512000;
  assert.equal(t.catalog({ schema: 2, samples: rows }).count, 5);
});

test("review metadata never defaults to imported or shares experimental history", () => {
  const data = { schema: 2, samples: samples() };
  assert.equal(t.catalog(data).expertReview, "pending");
  assert.throws(() => t.catalog({ ...data, expertReview: "approved" }));
  const imported = {
    ...data,
    expertReview: "imported",
    sourceCatalogSha256: "a".repeat(64),
    reviewSha256: "b".repeat(64),
    historyCatalogSha256: "c".repeat(64),
  };
  assert.equal(t.catalog(imported).expertReview, "imported");
  assert.throws(() =>
    t.catalog({ ...imported, historyCatalogSha256: imported.sourceCatalogSha256 }),
  );
  assert.throws(() => t.catalog({ ...imported, reviewSha256: "invalid" }));
  assert.throws(() => t.catalog({ ...imported, compatibleHistoryCatalog: "d".repeat(64) }));
});
