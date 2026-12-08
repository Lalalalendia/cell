const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const root = path.resolve(__dirname, "..");
function loadGame() {
  const sandbox = { CellTypes: require("../cell-types.js"), CellLoader: { define() {} } };
  vm.createContext(sandbox);
  const registry = JSON.parse(
    fs.readFileSync(path.join(root, "architecture/modules.json"), "utf8"),
  ).modules;
  const seen = new Set(["cell-loader.js", "cell-types.js"]);
  function load(file) {
    if (seen.has(file)) return;
    for (const dep of registry[file].deps) load(dep);
    vm.runInContext(fs.readFileSync(path.join(root, file), "utf8"), sandbox, { filename: file });
    seen.add(file);
  }
  load("game/engine.js");
  sandbox.createSimulation = vm.runInContext("(opts)=>CellSimulation.create(opts)", sandbox);
  return sandbox;
}
module.exports = { loadGame };
