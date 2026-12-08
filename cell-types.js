/* Class facts, gameplay behavior and visual specimens are independent. */
"use strict";
{
  const root = typeof globalThis === "undefined" ? this : globalThis;
  const SIZE_SOURCE = "https://doi.org/10.1111/ijlh.12327";
  const FUNCTION_SOURCE = "https://www.ncbi.nlm.nih.gov/books/NBK563148/";
  const definitions = [
    [
      "neutrophil",
      "Нейтрофил",
      [10, 14],
      12,
      "Фагоцитоз микроорганизмов; врождённый иммунный ответ.",
      "neutrophil",
    ],
    [
      "eosinophil",
      "Эозинофил",
      [12, 17],
      14.5,
      "Участие в защите от гельминтов и аллергическом воспалении. Гранулярные белки могут повреждать поверхность паразита.",
      "eosinophil",
    ],
    [
      "basophil",
      "Базофил",
      [10, 16],
      13,
      "IgE-зависимая и другие формы активации; высвобождение гистамина и других медиаторов воспаления.",
      "basophil",
    ],
    [
      "lymphocyte",
      "Лимфоцит",
      [10, 16],
      13,
      "Иммунный ответ зависит от подтипа. Выберите учебную роль B, CD8⁺ T или NK; фотографии не типированы.",
      "lymphocyte",
    ],
    [
      "monocyte",
      "Моноцит",
      [15, 22],
      18.5,
      "Фагоцитоз; миграция в ткани и возможная дифференцировка в макрофаги или другие моноцит-производные клетки.",
      "monocyte",
    ],
  ];
  const CLASSES = Object.freeze(
    Object.fromEntries(
      definitions.map(([id, name, diameterUm, displayDiameterUm, description, behavior]) => [
        id,
        Object.freeze({
          id,
          name,
          diameterUm: Object.freeze(diameterUm),
          displayDiameterUm,
          description,
          behavior,
          gameRadius: 2 * displayDiameterUm,
        }),
      ]),
    ),
  );
  const BEHAVIORS = Object.freeze({
    neutrophil: Object.freeze({
      scenario: true,
      targetCount: 12,
      speed: 125,
      digestionSpeed: 82,
      engulf: true,
      chemotaxis: true,
      cooldown: 0.65,
      digestion: 0.8,
      engulfMargin: 15,
    }),
    eosinophil: Object.freeze({
      scenario: true,
      targetCount: 0,
      speed: 115,
      digestionSpeed: 115,
      engulf: false,
      chemotaxis: false,
      degranulate: true,
      cooldown: 1.2,
      digestion: 0,
      engulfMargin: 0,
      contactMargin: 10,
      burstDamage: 25,
      bursts: 4,
    }),
    basophil: Object.freeze({
      scenario: true,
      targetCount: 0,
      speed: 110,
      digestionSpeed: 110,
      engulf: false,
      chemotaxis: false,
      histamine: true,
      cooldown: 0,
      digestion: 0,
      engulfMargin: 0,
      activationMargin: 18,
      observationSeconds: 3,
    }),
    monocyte: Object.freeze({
      scenario: true,
      targetCount: 0,
      speed: 105,
      digestionSpeed: 75,
      engulf: false,
      chemotaxis: false,
      monocyte: true,
      cooldown: 0.7,
      digestion: 0.6,
      engulfMargin: 0,
      crossingSeconds: 1.2,
      differentiationSeconds: 2.5,
      macrophageRadius: 44,
      debrisMargin: 12,
    }),
    lymphocyte: Object.freeze({
      scenario: true,
      targetCount: 0,
      speed: 120,
      digestionSpeed: 120,
      engulf: false,
      chemotaxis: false,
      lymphocyte: true,
      cooldown: 0,
      digestion: 0,
      engulfMargin: 0,
      differentiationSeconds: 1.6,
      bindingSeconds: 1.2,
      plasmaRadius: 32,
      contactMargin: 10,
    }),
    preview: Object.freeze({
      scenario: false,
      targetCount: 0,
      speed: 125,
      digestionSpeed: 125,
      engulf: false,
      chemotaxis: false,
      cooldown: 0,
      digestion: 0,
      engulfMargin: 0,
    }),
  });
  const LYMPH_ROLES = Object.freeze({
    b: Object.freeze({
      id: "b",
      name: "B-клетка",
      description:
        "Специфическое связывание антигена; помощь T-клетки условно предоставлена; дифференцировка и секреция антител.",
    }),
    cd8: Object.freeze({
      id: "cd8",
      name: "CD8⁺ T-клетка",
      description:
        "Активированная цитотоксическая T-клетка распознаёт соответствующий пептид в комплексе с MHC I.",
    }),
    nk: Object.freeze({
      id: "nk",
      name: "NK-клетка",
      description:
        "Условный баланс сигналов: ослабление торможения через MHC I и наличие активирующего сигнала стресса.",
    }),
  });
  function getLymphRole(id) {
    if (!Object.hasOwn(LYMPH_ROLES, id)) throw Error("Unknown lymphocyte role: " + id);
    return LYMPH_ROLES[id];
  }
  function get(id) {
    if (!Object.hasOwn(CLASSES, id)) throw Error("Unknown cell class: " + id);
    return CLASSES[id];
  }
  function validIdentity(s, seen, hashes) {
    return (
      /^[A-Za-z0-9_-]+$/.test(s.id) &&
      !seen.has(s.id) &&
      /^[a-f0-9]{64}$/.test(s.sha256) &&
      !hashes.has(s.sha256)
    );
  }
  function validDimensions(s) {
    return (
      Number.isInteger(s.width) &&
      Number.isInteger(s.height) &&
      s.width >= 1 &&
      s.height >= 1 &&
      s.width <= 2048 &&
      s.height <= 2048
    );
  }
  function validTexture(s) {
    return (
      s.spritePath === "assets/models/" + s.cellType + "/" + s.sha256 + ".png" &&
      Number.isInteger(s.spriteBytes) &&
      s.spriteBytes > 0 &&
      s.spriteBytes <= 512000 &&
      !Object.hasOwn(s, "dataUrl")
    );
  }
  function validNucleus(s) {
    return Number.isFinite(s.nucleusFraction) && s.nucleusFraction > 0 && s.nucleusFraction < 1;
  }
  function reviewMode(data) {
    const mode = data.expertReview ?? "pending";
    if (mode === "pending") return mode;
    if (
      mode !== "imported" ||
      ![data.sourceCatalogSha256, data.reviewSha256, data.historyCatalogSha256].every(
        (hash) => typeof hash === "string" && /^[a-f0-9]{64}$/.test(hash),
      ) ||
      data.historyCatalogSha256 === data.sourceCatalogSha256 ||
      data.compatibleHistoryCatalog
    )
      throw Error("Invalid imported review metadata");
    return mode;
  }
  function reviewText(mode) {
    return mode === "imported"
      ? "Набор по импортированным заключениям; квалификация проверяющего независимо не подтверждена."
      : "Экспериментальный набор: морфологическая экспертиза ожидается.";
  }
  function catalog(data) {
    if (
      !data ||
      data.schema !== 2 ||
      !Array.isArray(data.samples) ||
      !data.samples.length ||
      data.samples.length > 500
    )
      throw Error("Invalid runtime catalog");
    const seen = new Set(),
      hashes = new Set(),
      groups = Object.fromEntries(Object.keys(CLASSES).map((k) => [k, []]));
    for (const s of data.samples) {
      get(s.cellType);
      if (
        !validIdentity(s, seen, hashes) ||
        !validDimensions(s) ||
        !validTexture(s) ||
        !validNucleus(s)
      )
        throw Error("Invalid or duplicate specimen: " + s.id);
      seen.add(s.id);
      hashes.add(s.sha256);
      groups[s.cellType].push(Object.freeze({ ...s }));
    }
    const size = groups.neutrophil.length;
    if (!size || Object.values(groups).some((g) => g.length !== size))
      throw Error("Unbalanced catalog");
    for (const g of Object.values(groups)) Object.freeze(g);
    return Object.freeze({
      groups: Object.freeze(groups),
      count: data.samples.length,
      perClass: size,
      expertReview: reviewMode(data),
    });
  }
  const api = {
    CLASSES,
    BEHAVIORS,
    LYMPH_ROLES,
    SIZE_SOURCE,
    FUNCTION_SOURCE,
    get,
    getLymphRole,
    reviewText,
    catalog,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.CellTypes = api;
}
