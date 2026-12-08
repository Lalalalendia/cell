const CellHud = {
  labels: {
    lymphocyte: [
      "Результат:",
      "Готовность / прогресс",
      "Выполните задачу выбранной учебной роли.",
      "Игровое поле: учебная роль лимфоцита",
      " Пробел — действие роли. Сравните условия распознавания B, CD8⁺ T и NK.",
    ],
    monocyte: [
      "Этап:",
      "Готовность / прогресс",
      "Подведите моноцит к отмеченному участку эндотелия.",
      "Игровое поле: моноцит, сосуд и ткань",
      " Пробел — действие текущего этапа. Сначала диапедез, затем тканевые сигналы и фагоцитоз остатков.",
    ],
    basophil: [
      "Выход маркеров:",
      "Готовность к высвобождению",
      "Подведите сенсибилизированный базофил к аллергену.",
      "Игровое поле: базофил, аллерген и стенка сосуда",
      " Пробел — однократное высвобождение гистамина в зоне аллергена. Наблюдайте изменение проницаемости.",
    ],
    eosinophil: [
      "Повреждение:",
      "Готовность к дегрануляции",
      "Подойдите к поверхности гельминта и выпустите гранулярные белки.",
      "Игровое поле: эозинофил и гельминт",
      " Дегрануляция действует только вблизи поверхности. Четыре условные порции.",
    ],
    neutrophil: [
      "Поглощено:",
      "Готовность к фагоцитозу",
      "Приблизьтесь к бактерии и нажмите «Фагоцитоз».",
      "Игровое поле: нейтрофил и бактерии",
      " Пробел — фагоцитоз. Хемотаксис — условное автоматическое движение к ближайшей бактерии.",
    ],
    preview: [
      "Поглощено:",
      "Готовность к фагоцитозу",
      "Режим просмотра: перемещайте клетку. Её специальные способности ещё не реализованы.",
      "Поле просмотра: ",
      "",
    ],
  },
  refresh(app) {
    const {
      sim,
      auto,
      engulf,
      degranulate,
      histamine,
      monoAction,
      lymphAction,
      lymphRole,
      canvas,
      status,
    } = app;
    const cell = CellTypes.get(sim.state.cellType),
      b = CellTypes.BEHAVIORS[cell.behavior];
    document.getElementById("activeClass").textContent = cell.name;
    document.getElementById("classFacts").textContent =
      cell.diameterUm.join("–") + " мкм (типичный диапазон). " + cell.description;
    document.getElementById("hud").hidden = !b.scenario;
    auto.hidden = auto.disabled = !b.chemotaxis;
    engulf.hidden = engulf.disabled = !b.engulf;
    degranulate.hidden = degranulate.disabled = !b.degranulate;
    histamine.hidden = histamine.disabled = !b.histamine;
    monoAction.hidden = monoAction.disabled = !b.monocyte;
    monoAction.textContent = "Диапедез (пробел)";
    document.getElementById("monoModelNote").hidden = true;
    lymphAction.hidden = lymphAction.disabled = !b.lymphocyte;
    document.getElementById("lymphRolePanel").hidden = !b.lymphocyte;
    document.getElementById("lymphNote").hidden = !b.lymphocyte;
    if (b.lymphocyte) {
      lymphRole.value = sim.state.lymph.role;
      document.getElementById("classFacts").textContent +=
        " " + CellTypes.getLymphRole(sim.state.lymph.role).description;
    }
    document.getElementById("appearance").hidden = cell.id !== "neutrophil";
    const [score, cool, message, aria, help] = this.labels[cell.behavior];
    document.getElementById("scoreLabel").textContent = score;
    document.getElementById("coolLabel").textContent = cool;
    status.textContent = message;
    canvas.setAttribute("aria-label", cell.behavior === "preview" ? aria + cell.name : aria);
    document.getElementById("movementHelp").textContent =
      "WASD / стрелки или нажатие на поле — движение. Для клавиатуры сначала выберите игровое поле." +
      help;
  },
  score(s) {
    if (s.lymph) {
      const ly = s.lymph;
      if (ly.role !== "b") return ly.recognized + " / 1";
      return ly.stage === "activation"
        ? "Активация"
        : ly.stage === "differentiating"
          ? "Дифференцировка"
          : "Связано антигенов A: " + ly.bound + "/2";
    }
    if (s.migration)
      return {
        blood: "1/3 · сосуд",
        crossing: "1/3 · диапедез",
        tissue: "2/3 · ткань",
        differentiating: "2/3 · дифференцировка",
        macrophage: "3/3 · остатки " + s.migration.cleared + "/3",
      }[s.migration.stage];
    if (s.inflammation) return s.inflammation.escaped + " / " + s.inflammation.tracers.length;
    if (s.parasite) return 100 - s.parasite.health + " / 100 · порций: " + s.parasite.bursts;
    return s.eaten + " / " + s.targetCount;
  },
  progress(s, b) {
    if (s.lymph)
      return s.lymph.stage === "differentiating"
        ? s.lymph.timer / b.differentiationSeconds
        : s.lymph.stage === "binding"
          ? s.lymph.timer / b.bindingSeconds
          : s.done
            ? 0
            : 1;
    if (s.migration)
      return s.migration.stage === "crossing"
        ? s.migration.timer / b.crossingSeconds
        : s.migration.stage === "differentiating"
          ? s.migration.timer / b.differentiationSeconds
          : s.migration.stage === "macrophage"
            ? 1 - s.player.cooldown / b.cooldown
            : 1;
    if (s.inflammation) return s.inflammation.released ? 0 : 1;
    return b.cooldown ? 1 - s.player.cooldown / b.cooldown : 1;
  },
  lymphMessage(s, ly) {
    return s.done
      ? ly.role === "b"
        ? "Антитела связали два антигена A, антиген B остался несвязанным. Это не уничтожение антигена."
        : "Распознана подходящая клетка-мишень; показан условный апоптоз."
      : ly.stage === "differentiating"
        ? "Условная дифференцировка после активации."
        : ly.stage === "binding"
          ? "Антитела связывают соответствующий антиген."
          : ly.feedback ||
            (ly.role === "b"
              ? ly.stage === "activation"
                ? "Подойдите к зоне антигена A и помощи T-хелпера."
                : "Запустите секрецию антител A."
              : "Подойдите к клетке и проверьте условие " +
                (ly.role === "cd8" ? "пептид A + MHC I." : "низкий MHC I + стресс."));
  },
  monoMessage(sim, s, m) {
    return s.done
      ? "Все три условных остатка поглощены. Сценарий завершён."
      : m.stage === "blood"
        ? sim.canMonoAction()
          ? "Участок эндотелия достигнут. Нажмите «Диапедез»."
          : "Подведите моноцит к отмеченному участку эндотелия."
        : m.stage === "crossing"
          ? "Условное прохождение через эндотелий."
          : m.stage === "tissue"
            ? sim.canMonoAction()
              ? "Зона тканевых сигналов достигнута. Начните дифференцировку."
              : "Подведите клетку к зоне тканевых сигналов."
            : m.stage === "differentiating"
              ? "Условная дифференцировка; реальный процесс занимает гораздо больше времени."
              : sim.canMonoAction()
                ? "Клеточный остаток рядом. Нажмите «Поглотить остаток»."
                : "Макрофаг: приблизьтесь к клеточному остатку.";
  },
  updateLymph(app, s) {
    const { lymphAction, status } = app;
    const ly = s.lymph,
      role = CellTypes.getLymphRole(ly.role),
      plasma = ly.role === "b" && (ly.stage === "plasma" || ly.stage === "binding");
    lymphAction.disabled = s.done || ly.stage === "differentiating" || ly.stage === "binding";
    const title = plasma ? "Плазматическая клетка (схема)" : "Лимфоцит · роль " + role.name;
    const label =
      ly.role === "b"
        ? {
            activation: "Активировать (пробел)",
            differentiating: "Дифференцировка…",
            plasma: "Секреция антител (пробел)",
            binding: "Связывание…",
          }[ly.stage]
        : "Проверить клетку (пробел)";
    if (lymphAction.textContent !== label) lymphAction.textContent = label;
    if (document.getElementById("activeClass").textContent !== title)
      document.getElementById("activeClass").textContent = title;
    const note =
      "Фотография размечена только как лимфоцит; подтип не установлен. " +
      (plasma ? "Показана схема плазматической клетки." : "Роль выбрана для учебного сценария.");
    if (document.getElementById("lymphNote").textContent !== note)
      document.getElementById("lymphNote").textContent = note;
    const message = this.lymphMessage(s, ly);
    if (status.textContent !== message) status.textContent = message;
  },
  updateMono(app, s) {
    const { monoAction, status, sim } = app;
    const m = s.migration;
    monoAction.disabled = s.done || m.stage === "crossing" || m.stage === "differentiating";
    const actionText = {
      blood: "Диапедез (пробел)",
      crossing: "Диапедез…",
      tissue: "Дифференцировка (пробел)",
      differentiating: "Дифференцировка…",
      macrophage: "Поглотить остаток (пробел)",
    }[m.stage];
    if (monoAction.textContent !== actionText) monoAction.textContent = actionText;
    const title = m.stage === "macrophage" ? "Макрофаг (схема)" : "Моноцит";
    if (document.getElementById("activeClass").textContent !== title)
      document.getElementById("activeClass").textContent = title;
    document.getElementById("monoModelNote").hidden = m.stage !== "macrophage";
    const message = this.monoMessage(sim, s, m);
    if (status.textContent !== message) status.textContent = message;
  },
  updateBaso(app, s) {
    const { histamine, status, sim } = app;
    const inf = s.inflammation;
    histamine.disabled = inf.released;
    const message = s.done
      ? "Наблюдение завершено: проницаемость повышена. Это пример воспалительной реакции, не лечебная цель."
      : inf.released
        ? "Гистамин высвобождён. Наблюдайте выход условных маркеров."
        : sim.canReleaseHistamine()
          ? "Аллерген в зоне активации. Нажмите «Высвободить гистамин»."
          : "Подведите сенсибилизированный базофил к аллергену.";
    if (status.textContent !== message) status.textContent = message;
  },
  update(app, profile, prior, priorHealth) {
    const { sim, score, clock, cool, status } = app,
      s = sim.state;
    score.textContent = this.score(s);
    clock.textContent = Math.floor(s.elapsed) + " с";
    cool.value = this.progress(s, profile);
    if (s.lymph) this.updateLymph(app, s);
    else if (s.migration) this.updateMono(app, s);
    else if (s.inflammation) this.updateBaso(app, s);
    else if (s.done)
      status.textContent = s.parasite
        ? "Условная цель по повреждению достигнута. Это не доказательство гибели паразита."
        : "Все 12 бактерий поглощены. Сценарий завершён.";
    else if (s.parasite) {
      const message =
        s.parasite.health !== priorHealth || s.parasite.flash > 0
          ? "Гранулярные белки высвобождены."
          : s.player.cooldown > 0
            ? "Восстановление способности."
            : sim.inContact()
              ? "Поверхность в зоне действия. Нажмите «Дегрануляция»."
              : "Приблизьтесь к поверхности гельминта.";
      if (status.textContent !== message) status.textContent = message;
    } else if (s.eaten !== prior)
      status.textContent = "Бактерия поглощена. Идёт условное переваривание.";
  },
};
CellLoader.define(["cell-types.js"]);
