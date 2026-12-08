/* Classic-script dependency loader. Local file:// works without a bundler. */
const CellLoader = {
  definitions: new Map(),
  pending: new Map(),
  valid(path) {
    return typeof path === "string" && /^(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]+\.js$/.test(path);
  },
  define(deps) {
    const path = document.currentScript?.dataset.cellModule;
    if (!this.valid(path) || !Array.isArray(deps) || deps.some((d) => !this.valid(d))) {
      throw Error("Invalid local module declaration");
    }
    if (this.definitions.has(path)) throw Error("Duplicate module: " + path);
    this.definitions.set(path, deps);
  },
  load(path) {
    if (!this.valid(path)) return Promise.reject(Error("Invalid local module path"));
    if (!this.pending.has(path)) this.pending.set(path, this.loadOne(path));
    return this.pending.get(path);
  },
  async loadOne(path) {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = path;
      script.dataset.cellModule = path;
      script.onload = resolve;
      script.onerror = () => reject(Error("Cannot load module: " + path));
      document.head.appendChild(script);
    });
    await Promise.all((this.definitions.get(path) || []).map((dep) => this.load(dep)));
  },
};
