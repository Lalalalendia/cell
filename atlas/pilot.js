/* A single in-memory pre/practice/post pilot. Not a validated educational study. */
const CellAtlasPilot = {
  labels: ["До обучения", "Обучение", "После обучения"],
  available(pools) {
    return pools.reserve >= 4 && !!pools.control;
  },
  create(pools, random = Math.random) {
    if (!this.available(pools)) throw Error("Insufficient control reserve");
    const quiz =
      typeof module !== "undefined" && module.exports ? require("./quiz.js") : CellAtlasQuiz;
    const reserve = Object.values(pools.control).map((rows) => quiz.shuffle(rows, random));
    const before = quiz.create(pools.control, "photo", random, reserve.flatMap((rows) => rows.slice(0, 2)));
    const practice = quiz.create(pools.practice, "photo", random);
    const after = quiz.create(pools.control, "photo", random, reserve.flatMap((rows) => rows.slice(2, 4)));
    const sessions = [before, practice, after];
    const targets = sessions.flatMap((session) => session.questions.map((q) => q.target));
    if (
      sessions.some((session) => session.questions.length !== 10) ||
      new Set(targets.map((row) => row.id)).size !== 30 ||
      new Set(targets.map((row) => row.photoSha256)).size !== 30
    )
      throw Error("Pilot targets must be disjoint and balanced");
    return { sessions, phase: 0 };
  },
  current(pilot) {
    return pilot.sessions[pilot.phase];
  },
  advance(pilot) {
    if (!this.current(pilot).done || pilot.phase >= 2) return false;
    pilot.phase++;
    return true;
  },
  score(session) {
    return Object.values(session.stats).reduce((total, stat) => total + stat.attempted - stat.wrong, 0);
  },
  result(pilot) {
    if (pilot.phase !== 2 || !this.current(pilot).done) return null;
    const before = this.score(pilot.sessions[0]);
    const after = this.score(pilot.sessions[2]);
    return { before, after, delta: (after - before) * 10 };
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellAtlasPilot;
else CellLoader.define(["atlas/quiz.js"]);
