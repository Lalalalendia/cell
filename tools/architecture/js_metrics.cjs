/* Static metrics for classic scripts, Node scripts and inline HTML scripts. */
const fs = require("node:fs");
const acorn = require("acorn");
const prettier = require("prettier");

const FUNCTION = new Set(["FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression"]);
const DECISION = new Set([
  "IfStatement",
  "ConditionalExpression",
  "ForStatement",
  "ForInStatement",
  "ForOfStatement",
  "WhileStatement",
  "DoWhileStatement",
  "CatchClause",
  "LogicalExpression",
]);

function walk(node, visit) {
  if (!node || typeof node.type !== "string" || visit(node) === false) return;
  for (const value of Object.values(node)) {
    if (Array.isArray(value)) {
      for (const child of value) walk(child, visit);
    } else {
      walk(value, visit);
    }
  }
}

function complexity(fn) {
  let total = 1;
  walk(fn, (node) => {
    if (node !== fn && FUNCTION.has(node.type)) return false;
    if (DECISION.has(node.type) || (node.type === "SwitchCase" && node.test)) total++;
  });
  return total;
}

function parse(code) {
  const options = { ecmaVersion: "latest", locations: true, allowHashBang: true };
  try {
    return acorn.parse(code, { ...options, sourceType: "script" });
  } catch {
    return acorn.parse(code, { ...options, sourceType: "module" });
  }
}

function literalImport(node, result) {
  if (!node) return;
  if (typeof node.value === "string") result.imports.add(node.value);
  else result.dynamicImports++;
}

function scanLoaderCall(node, result) {
  if (
    node.type !== "CallExpression" ||
    node.callee.type !== "MemberExpression" ||
    node.callee.object.name !== "CellLoader"
  )
    return;
  const name = node.callee.property.name;
  if (name !== "load" && name !== "define") return;
  const arg = node.arguments[0],
    items = name === "define" ? arg?.elements : [arg];
  if (!Array.isArray(items)) {
    result.dynamicImports++;
    return;
  }
  for (const item of items) {
    if (typeof item?.value !== "string") result.dynamicImports++;
    else result.imports.add("cell-root:" + item.value);
  }
}

function scanNode(node, result, offset) {
  scanLoaderCall(node, result);
  if (FUNCTION.has(node.type)) {
    result.functions.push({
      line: node.loc.start.line + offset,
      lines: node.loc.end.line - node.loc.start.line + 1,
      complexity: complexity(node),
    });
  }
  if (node.type === "Identifier") result.refs.add(node.name);
  if (
    node.type === "MemberExpression" &&
    node.computed &&
    typeof node.property.value === "string"
  ) {
    result.refs.add(node.property.value);
  }
  if (
    [
      "ImportDeclaration",
      "ExportNamedDeclaration",
      "ExportAllDeclaration",
      "ImportExpression",
    ].includes(node.type)
  ) {
    literalImport(node.source, result);
  }
  if (
    node.type === "CallExpression" &&
    node.callee.type === "Identifier" &&
    node.callee.name === "require"
  ) {
    literalImport(node.arguments[0], result);
  }
}

function scanHtml(source, result) {
  for (const match of source.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi)) {
    const src = match[1].match(/\bsrc\s*=\s*["']([^"']+)["']/i);
    if (src) {
      result.imports.add("./" + src[1].replace(/^\.\//, ""));
    } else if (match[2].trim()) {
      const offset =
        source.slice(0, match.index + match[0].indexOf(">") + 1).split("\n").length - 1;
      walk(parse(match[2]), (node) => scanNode(node, result, offset));
    }
  }
  for (const match of source.matchAll(/<link\b[^>]*\bhref\s*=\s*["']([^"']+\.css)["'][^>]*>/gi)) {
    result.imports.add("./" + match[1].replace(/^\.\//, ""));
  }
}

async function measure(path, source) {
  const normalized = await prettier.format(source, { filepath: path, printWidth: 100 });
  const result = {
    lines: normalized.trimEnd().split("\n").length,
    formatted: source === normalized,
    functions: [],
    refs: new Set(),
    imports: new Set(),
    dynamicImports: 0,
  };
  if (path.endsWith(".html")) scanHtml(normalized, result);
  else if (path.endsWith(".css")) {
    for (const match of normalized.matchAll(/@import\s+(?:url\(\s*)?["']([^"']+)["']/g)) {
      result.imports.add("./" + match[1].replace(/^\.\//, ""));
    }
  } else walk(parse(normalized), (node) => scanNode(node, result, 0));
  return { ...result, refs: [...result.refs], imports: [...result.imports], normalized };
}

async function main() {
  const files = JSON.parse(fs.readFileSync(0, "utf8"));
  const result = {};
  for (const file of files) result[file] = await measure(file, fs.readFileSync(file, "utf8"));
  process.stdout.write(JSON.stringify(result));
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
}
module.exports = { measure };
