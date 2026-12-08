const { test } = require("node:test");
const assert = require("node:assert/strict");
const csv = require("../review/csv.js");
const records = require("../review/records.js");

function fixture() {
  const digest = "a".repeat(64);
  const rows = Object.keys(records.classes).map((cell, i) => ({
    ...Object.fromEntries(records.fields.map((key) => [key, ""])),
    ...records.blank(),
    catalog_sha256: digest,
    id: "specimen_" + i,
    dataset_class: cell,
    technical_status: "technical_pass",
    photo: "source/" + i + ".jpg",
    mask: "source/" + i + "_mask.png",
    sprite: "models/" + i + ".png",
    photo_sha256: digest,
    mask_sha256: digest,
    sprite_sha256: digest,
    priority_reasons: i === 0 ? "new_specimen" : "",
  }));
  return records.create({ schema: 1, catalogSha256: digest, fields: records.fields, rows });
}
const accepted = {
  expert_status: "reviewed",
  reviewer: "Тест, проверяющий",
  label_assessment: "agree",
  mask_assessment: "adequate",
  decision: "accept",
  notes: 'Строка "один",\nСтрока два',
};

test("CSV parses BOM, escaped quotes, line breaks and trailing empty fields", () => {
  const row = { a: 'тест, "кавычки"\r\nстрока', b: "", c: "x" };
  assert.deepEqual(csv.parse(csv.encode(["a", "b", "c"], [row])), [
    ["a", "b", "c"],
    [row.a, "", "x"],
  ]);
  assert.deepEqual(csv.parse("a,b,\r\n1,2,"), [
    ["a", "b", ""],
    ["1", "2", ""],
  ]);
  for (const bad of ['"a', '"a"x,b', 'ab"c', "a," + "x".repeat(csv.MAX_BYTES)])
    assert.throws(() => csv.parse(bad));
});
test("all rows start pending; only explicit consistent decisions change counts", () => {
  const s = fixture();
  assert.deepEqual(records.counts(s), { pending: 5, accepted: 0, rejected: 0, uncertain: 0 });
  assert.equal(records.filter(s, "all", "priority").length, 1);
  records.save(s, "specimen_0", accepted);
  assert.equal(records.counts(s).accepted, 1);
  assert.equal(records.filter(s, "all", "priority").length, 0);
  records.save(s, "specimen_0", records.blank());
  assert.equal(records.counts(s).pending, 5);
  for (const values of [
    { ...accepted, reviewer: "" },
    { ...accepted, label_assessment: "disagree" },
    { ...accepted, mask_assessment: "needs_correction" },
    { ...accepted, decision: "reject", notes: "" },
    { ...accepted, reviewer: "=FORMULA()" },
    { ...accepted, notes: "\t+formula" },
    { ...accepted, expert_status: "pending" },
    { ...accepted, notes: "x".repeat(2001) },
  ])
    assert.throws(() => records.save(s, "specimen_0", values));
  assert.equal(records.counts(s).pending, 5);
});
test("complete CSV roundtrip retains identities, reviewer and multiline notes", () => {
  const s = fixture();
  records.save(s, "specimen_0", accepted);
  const next = fixture();
  records.importRows(next, csv.parse(csv.encode(records.fields, records.rows(s))));
  assert.deepEqual(records.rows(next), records.rows(s));
  assert.equal(records.filter(next, "neutrophil", "accepted").length, 1);
});
test("CSV import is atomic and refuses altered identities or incomplete worksheets", () => {
  const s = fixture();
  records.save(s, "specimen_0", accepted);
  const original = records.rows(s);
  for (const field of [
    "catalog_sha256",
    "id",
    "dataset_class",
    "mask",
    "photo_sha256",
    "priority_reasons",
  ]) {
    const rows = records.rows(s).map((row, i) => (i === 1 ? { ...row, [field]: "changed" } : row));
    assert.throws(() => records.importRows(s, csv.parse(csv.encode(records.fields, rows))));
    assert.deepEqual(records.rows(s), original);
  }
  assert.throws(() =>
    records.importRows(s, csv.parse(csv.encode(records.fields, original.slice(1)))),
  );
  assert.throws(() =>
    records.importRows(
      s,
      csv.parse(csv.encode(records.fields, [original[0], ...original.slice(0, -1)])),
    ),
  );
  assert.deepEqual(records.rows(s), original);
});
test("unsafe paths and preaccepted data are never template inputs", () => {
  const s = fixture();
  for (const path of ["../a.png", "https://example.com/a.png", "/a.png", "a//b.png", "a%2fb.png"])
    assert.throws(() => records.validateBase({ ...records.rows(s)[0], mask: path }, s.sourceHash));
  assert.throws(() => records.validateBase({ ...records.rows(s)[0], ...accepted }, s.sourceHash));
});
