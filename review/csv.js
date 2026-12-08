/* Strict UTF-8 CSV transport for full review worksheets. */
const CellReviewCSV = {
  MAX_BYTES: 2000000,
  bounded(text) {
    if (typeof text !== "string" || new TextEncoder().encode(text).length > this.MAX_BYTES)
      throw Error("CSV exceeds size limit");
    return text.replace(/^\uFEFF/, "");
  },
  quoted(text, start) {
    let value = "";
    for (let i = start + 1; i < text.length; i++) {
      const ch = text[i];
      if (ch !== '"') {
        value += ch;
      } else if (text[i + 1] === '"') {
        value += '"';
        i++;
      } else {
        const end = i + 1;
        if (end < text.length && !",\r\n".includes(text[end]))
          throw Error("Invalid character after CSV quote");
        return [value, end];
      }
    }
    throw Error("Unterminated CSV quote");
  },
  cell(text, start) {
    if (text[start] === '"') return this.quoted(text, start);
    let end = start;
    while (end < text.length && !",\r\n".includes(text[end])) {
      if (text[end] === '"') throw Error("Unexpected CSV quote");
      end++;
    }
    return [text.slice(start, end), end];
  },
  parse(input) {
    const text = this.bounded(input);
    const rows = [];
    let row = [];
    let pos = 0;
    while (pos < text.length) {
      const [value, end] = this.cell(text, pos);
      row.push(value);
      if (text[end] === ",") {
        pos = end + 1;
        if (pos === text.length) {
          row.push("");
          rows.push(row);
        }
      } else {
        rows.push(row);
        row = [];
        pos = end + (text[end] === "\r" && text[end + 1] === "\n" ? 2 : 1);
      }
    }
    return rows;
  },
  encode(fields, rows) {
    const quote = (value) => '"' + String(value).replaceAll('"', '""') + '"';
    const lines = [fields, ...rows.map((row) => fields.map((key) => row[key]))];
    const output = "\uFEFF" + lines.map((row) => row.map(quote).join(",")).join("\r\n") + "\r\n";
    this.bounded(output);
    return output;
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellReviewCSV;
