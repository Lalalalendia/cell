/* Questions check the accepted scenario concepts, not clinical competence. */
const CellLesson = {
  bank: {
    neutrophil: [
      [
        "Какое действие нейтрофила показано в сценарии?",
        ["Связывание антигена антителом", "Фагоцитоз бактерий", "Выброс гистамина"],
        1,
        "Нейтрофил поглощает микроорганизмы. Их внутриклеточное уничтожение игра показывает лишь условно.",
      ],
      [
        "Что означает хемотаксис в игре?",
        ["Движение к химическому сигналу", "Образование антител", "Дифференцировку в макрофаг"],
        0,
        "Хемотаксис связан с направленным движением по химическому сигналу. Скорость и алгоритм движения в игре упрощены.",
      ],
    ],
    eosinophil: [
      [
        "Какое действие эозинофила моделирует игра?",
        ["Секрецию антител", "Поглощение целого гельминта", "Высвобождение гранулярных белков"],
        2,
        "Гранулярные белки эозинофила могут повреждать поверхность гельминта.",
      ],
      [
        "Доказывает ли заполненная шкала повреждения гибель гельминта?",
        ["Да, всегда", "Нет, это условная цель игры", "Да, если использованы четыре порции"],
        1,
        "Четыре порции и шкала повреждения — правила сценария, не реальная дозировка и не доказательство гибели паразита.",
      ],
    ],
    basophil: [
      [
        "Какой эффект показан после высвобождения гистамина?",
        [
          "Увеличение проницаемости сосудистой стенки",
          "Связывание антигена антителами",
          "Фагоцитоз бактерий",
        ],
        0,
        "В сценарии сенсибилизированный базофил высвобождает гистамин, а маркеры показывают условное увеличение проницаемости.",
      ],
      [
        "Что обозначают голубые маркеры?",
        [
          "Отдельные молекулы гистамина",
          "Размножившиеся базофилы",
          "Условный дополнительный выход жидкости",
        ],
        2,
        "Маркеры не являются клетками или молекулами в реальном масштабе. Усиление воспаления не является лечебной целью.",
      ],
    ],
    monocyte: [
      [
        "Какая последовательность показана в сценарии?",
        [
          "Секреция антител → фагоцитоз",
          "Диапедез → тканевые сигналы → дифференцировка",
          "Гистамин → связывание антигена",
        ],
        1,
        "Моноцит проходит через эндотелий, получает тканевые сигналы и в этой учебной модели дифференцируется в макрофаг.",
      ],
      [
        "Обязательно ли все моноциты становятся макрофагами?",
        ["Нет", "Да", "Да, если завершён диапедез"],
        0,
        "Показан один из возможных путей. Не все моноциты становятся макрофагами; не все макрофаги происходят из циркулирующих моноцитов.",
      ],
    ],
    b: [
      [
        "Что делают антитела в завершённом B-сценарии?",
        [
          "Поглощают бактерии",
          "Уничтожают любой антиген",
          "Специфически связывают соответствующий антиген",
        ],
        2,
        "В игре антитела связывают антиген A, а антиген B остаётся несвязанным. Само связывание не означает уничтожение.",
      ],
      [
        "Установлена ли B-принадлежность исходной фотографии?",
        ["Да, поскольку выбрана роль B", "Нет, это учебная роль", "Да, по результату связывания"],
        1,
        "Фотография размечена только как лимфоцит. B-роль и схема плазматической клетки не являются заключением по снимку.",
      ],
    ],
    cd8: [
      [
        "Что требуется для распознавания мишени в CD8-сценарии?",
        [
          "Соответствующий пептид в комплексе с MHC I",
          "Только низкий MHC I",
          "Любой антиген вне клетки",
        ],
        0,
        "В сценарии уже активированная CD8⁺ T-клетка распознаёт соответствующий пептид в комплексе с MHC I.",
      ],
      [
        "Достаточно ли одного низкого MHC I для ответа CD8 в этой модели?",
        ["Да, всегда", "Да, при контакте", "Нет, нужно соответствующее распознавание"],
        2,
        "Мишень только с низким MHC I в сценарии не удовлетворяет условию распознавания CD8.",
      ],
    ],
    nk: [
      [
        "Какое сочетание сигналов используется для NK в игре?",
        [
          "Соответствующий пептид и MHC I",
          "Ослабление торможения и активирующий сигнал стресса",
          "Связывание антигена антителом",
        ],
        1,
        "Показан упрощённый баланс тормозных и активирующих сигналов, а не универсальное правило работы NK.",
      ],
      [
        "Достаточно ли только низкого MHC I для ответа NK в данном сценарии?",
        [
          "Нет, в модели нужен также сигнал стресса",
          "Да, всегда",
          "Да, если клетка находится рядом",
        ],
        0,
        "Мишень только с низким MHC I остаётся сохранённой. В реальности активация NK зависит от множества сигналов.",
      ],
    ],
  },
  create(state) {
    if (!state.done) return null;
    const key = state.lymph?.role || state.cellType;
    if (!Object.hasOwn(this.bank, key)) return null;
    return { key, questions: this.bank[key], index: 0, answer: null, score: 0 };
  },
  current(session) {
    return session.questions[session.index] || null;
  },
  choose(session, index) {
    const question = this.current(session);
    if (!question || session.answer !== null || !Number.isInteger(index)) return false;
    if (index < 0 || index >= question[1].length) return false;
    session.answer = index;
    if (index === question[2]) session.score++;
    return true;
  },
  next(session) {
    if (!this.current(session) || session.answer === null) return false;
    session.index++;
    session.answer = null;
    return true;
  },
  bind(app) {
    app.lessonView = Object.fromEntries(
      [
        "lesson",
        "lessonProgress",
        "lessonPrompt",
        "lessonChoices",
        "lessonFeedback",
        "lessonNext",
      ].map((id) => [id, document.getElementById(id)]),
    );
    app.lessonView.lessonNext.addEventListener("click", () => {
      if (app.lesson && this.next(app.lesson)) this.render(app);
    });
    this.initHistory(app);
    this.reset(app);
  },
  initHistory(app) {
    const ids = ["lessonHistoryRows", "lessonHistoryStatus", "lessonHistoryClear"];
    for (const id of ids) app.lessonView[id] = document.getElementById(id);
    try {
      app.lessonStorage = globalThis.localStorage;
    } catch {
      app.lessonStorage = null;
    }
    app.lessonProgress = CellLessonHistory.open(app.lessonStorage);
    app.lessonView.lessonHistoryClear.addEventListener("click", () => {
      if (!window.confirm("Удалить только историю проверки функций клеток?")) return;
      app.lessonProgress.history = CellLessonHistory.empty();
      this.saveHistory(app);
    });
    this.renderHistory(app);
  },
  saveHistory(app) {
    app.lessonProgress.status = CellLessonHistory.save(
      app.lessonStorage,
      app.lessonProgress.history,
    );
    this.renderHistory(app);
  },
  renderHistory(app) {
    const { history, status } = app.lessonProgress;
    const view = app.lessonView;
    const messages = {
      ready: "История функций сохраняется в этом браузере.",
      saved: "История функций сохранена.",
      invalid: "История повреждена или несовместима; начата новая.",
      unavailable: "Сохранение недоступно. Результаты действуют до закрытия страницы.",
      full: "Достигнут предел счётчика для роли.",
    };
    view.lessonHistoryStatus.dataset.state = status;
    view.lessonHistoryStatus.textContent = messages[status];
    view.lessonHistoryRows.replaceChildren(
      ...Object.entries(CellLessonHistory.names).map(([role, name]) => {
        const row = document.createElement("tr");
        const stat = history.roles[role];
        row.dataset.role = role;
        for (const value of [name, stat.completed, stat.correct + " / " + 2 * stat.completed]) {
          const cell = document.createElement("td");
          cell.textContent = value;
          row.append(cell);
        }
        return row;
      }),
    );
  },
  recordResult(app) {
    const { key, score } = app.lesson;
    if (CellLessonHistory.record(app.lessonProgress.history, key, score)) this.saveHistory(app);
    else {
      app.lessonProgress.status = "full";
      this.renderHistory(app);
    }
  },
  reset(app) {
    app.lesson = null;
    app.lessonView.lesson.hidden = true;
    app.lessonView.lessonChoices.replaceChildren();
    app.lessonView.lessonFeedback.textContent = "";
    app.lessonView.lessonNext.disabled = true;
  },
  update(app) {
    if (app.lesson || !app.sim.state.done) return;
    app.lesson = this.create(app.sim.state);
    if (!app.lesson) return;
    this.render(app);
    app.lessonView.lesson.hidden = false;
  },
  render(app) {
    const session = app.lesson;
    const view = app.lessonView;
    const question = this.current(session);
    view.lessonChoices.replaceChildren();
    view.lessonFeedback.textContent = "";
    view.lessonNext.hidden = !question;
    view.lessonNext.disabled = true;
    if (!question) {
      view.lessonProgress.textContent = "Проверка завершена";
      view.lessonPrompt.textContent =
        "Результат: " + session.score + " / " + session.questions.length;
      view.lessonFeedback.textContent =
        "Это проверка содержания сценария, а не медицинской компетенции.";
      return;
    }
    view.lessonProgress.textContent =
      "Вопрос " + (session.index + 1) + " / " + session.questions.length;
    view.lessonPrompt.textContent = question[0];
    view.lessonNext.textContent =
      session.index + 1 === session.questions.length ? "Итог" : "Следующий вопрос";
    view.lessonChoices.replaceChildren(
      ...question[1].map((text, index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = text;
        button.addEventListener("click", () => this.answer(app, index));
        return button;
      }),
    );
  },
  answer(app, index) {
    if (!app.lesson || !this.choose(app.lesson, index)) return;
    const question = this.current(app.lesson);
    const view = app.lessonView;
    for (const [i, button] of [...view.lessonChoices.querySelectorAll("button")].entries()) {
      button.disabled = true;
      if (i === question[2]) button.classList.add("correct");
      else if (i === index) button.classList.add("wrong");
    }
    view.lessonFeedback.textContent =
      (index === question[2] ? "Верно. " : "Неверно. ") +
      "Правильный ответ: " +
      question[1][question[2]] +
      ". " +
      question[3];
    view.lessonNext.disabled = false;
    if (app.lesson.index + 1 === app.lesson.questions.length) this.recordResult(app);
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellLesson;
else CellLoader.define(["ui/lesson-history.js"]);
