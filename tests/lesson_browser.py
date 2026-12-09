"""Exercise function checks after actual, normally completed game scenarios."""

from playwright.sync_api import expect

ANSWERS = {
    "neutrophil": (
        {
            "Какое действие нейтрофила показано в сценарии?": "Фагоцитоз бактерий",
            "Бактерия оказалась рядом с нейтрофилом. Какой процесс моделирует её поглощение?": "Фагоцитоз",
        },
        {
            "Что означает хемотаксис в игре?": "Движение к химическому сигналу",
            "При включённом хемотаксисе нейтрофил движется к ближайшей бактерии. Какой процесс это упрощает?": "Условное движение по химическому сигналу",
        },
    ),
    "eosinophil": (
        {
            "Какое действие эозинофила моделирует игра?": "Высвобождение гранулярных белков",
            "Эозинофил приблизился к поверхности гельминта. Какое действие соответствует этому учебному сценарию?": "Высвободить гранулярные белки",
        },
        {
            "Доказывает ли заполненная шкала повреждения гибель гельминта?": "Нет, это условная цель игры",
            "В игре выполнены четыре высвобождения гранулярных белков. Как следует понимать число четыре?": "Это условное число действий в сценарии",
        },
    ),
    "basophil": (
        {
            "Какой эффект показан после высвобождения гистамина?": "Увеличение проницаемости сосудистой стенки",
            "Сенсибилизированный базофил высвободил гистамин. Что иллюстрирует появление дополнительных маркеров за стенкой сосуда?": "Условное увеличение проницаемости",
        },
        {
            "Что обозначают голубые маркеры?": "Условный дополнительный выход жидкости",
            "Игровая цель базофила выполнена. Можно ли считать усиление сосудистой проницаемости лечебным результатом?": "Нет, это демонстрация воспалительной реакции",
        },
    ),
    "monocyte": (
        {
            "Какая последовательность показана в сценарии?": "Диапедез → тканевые сигналы → дифференцировка",
            "Моноцит завершил диапедез в игровом сценарии. Какой следующий этап предшествует поглощению остатков макрофагом?": "Тканевые сигналы и дифференцировка",
        },
        {
            "Обязательно ли все моноциты становятся макрофагами?": "Нет",
            "После дифференцировки на поле появилась модель макрофага. Является ли она фотографией нового состояния исходной клетки?": "Нет, это схема макрофага",
        },
    ),
    "b": (
        {
            "Что делают антитела в завершённом B-сценарии?": "Специфически связывают соответствующий антиген",
            "Антитела в B-сценарии связали антиген A, но не антиген B. Какой принцип это демонстрирует?": "Специфичность связывания антигена",
        },
        {
            "Установлена ли B-принадлежность исходной фотографии?": "Нет, это учебная роль",
            "Вы переключили учебную роль лимфоцита с NK на B, не меняя фотографию. Что можно заключить о снимке?": "Подтип по снимку не установлен",
        },
    ),
    "cd8": (
        {
            "Что требуется для распознавания мишени в CD8-сценарии?": "Соответствующий пептид в комплексе с MHC I",
            "Какая из трёх мишеней соответствует условию учебной роли активированной CD8⁺ T-клетки?": "Мишень с соответствующим пептидом на MHC I",
        },
        {
            "Достаточно ли одного низкого MHC I для ответа CD8 в этой модели?": "Нет, нужно соответствующее распознавание",
            "При проверке CD8 мишень только с низким MHC I осталась сохранённой. Почему?": "В модели не выполнено условие специфического распознавания",
        },
    ),
    "nk": (
        {
            "Какое сочетание сигналов используется для NK в игре?": "Ослабление торможения и активирующий сигнал стресса",
            "Какую мишень NK распознаёт в предусмотренном учебном примере?": "Мишень с низким MHC I и сигналом стресса",
        },
        {
            "Достаточно ли только низкого MHC I для ответа NK в данном сценарии?": "Нет, в модели нужен также сигнал стресса",
            "В NK-сценарии мишень с низким MHC I без сигнала стресса осталась сохранённой. Какой вывод корректен?": "В этой модели одного ослабления торможения недостаточно",
        },
    ),
}


def verify_lesson(page, output, role):
    panel = page.locator("#lesson")
    expect(panel).to_be_visible()
    assert page.evaluate("sim.state.done")
    before = page.evaluate("JSON.stringify(sim.state)")
    choices = panel.locator("#lessonChoices button")
    progress = panel.locator("#lessonProgress")
    feedback = panel.locator("#lessonFeedback")
    next_button = panel.locator("#lessonNext")
    cells = history_cells(page, role)
    completed = int(cells.nth(1).text_content())
    correct_total = int(cells.nth(2).text_content().split(" / ")[0])
    for i, objective in enumerate(ANSWERS[role]):
        expect(progress).to_have_text(f"Вопрос {i + 1} / 2")
        expect(next_button).to_be_disabled()
        expect(feedback).to_be_empty()
        expect(choices).to_have_count(3)
        prompt = panel.locator("#lessonPrompt").inner_text()
        labels = choices.all_text_contents()
        assert prompt in objective, prompt
        correct = labels.index(objective[prompt])
        chosen = (correct + 1) % 3 if i == 0 else correct
        choices.nth(chosen).click()
        expect(feedback).to_contain_text("Неверно." if i == 0 else "Верно.")
        expect(feedback).to_contain_text("Правильный ответ:")
        expect(panel.locator("button.correct")).to_have_text(objective[prompt])
        expect(panel.locator("#lessonChoices button:disabled")).to_have_count(3)
        if i == 0:
            expect(cells.nth(1)).to_have_text(str(completed))
            page.locator("#lesson").screenshot(path=str(output / f"learn02-{role}.png"))
        next_button.click()
    expect(panel.locator("#lessonPrompt")).to_have_text("Результат: 1 / 2")
    expect(next_button).to_be_hidden()
    expect(cells.nth(1)).to_have_text(str(completed + 1))
    expect(cells.nth(2)).to_have_text(f"{correct_total + 1} / {2 * (completed + 1)}")
    expect(page.locator("#lessonHistoryStatus")).to_have_attribute(
        "data-state", "saved"
    )
    assert page.evaluate("JSON.stringify(sim.state)") == before
    print(f"PROOF LEARN02-{role.upper()} 2/2; explicit answers; score 1/2", flush=True)


def history_cells(page, role):
    return page.locator(f'#lessonHistoryRows tr[data-role="{role}"] td')


def verify_history_after_reload(page, output, completed_roles):
    page.reload()
    status = page.locator("#lessonHistoryStatus")
    expect(status).to_have_attribute("data-state", "ready")
    expect(page.locator("#lesson")).to_be_hidden()
    for role in ANSWERS:
        expected = int(role in completed_roles)
        cells = history_cells(page, role)
        expect(cells.nth(1)).to_have_text(str(expected))
        expect(cells.nth(2)).to_have_text(f"{expected} / {2 * expected}")
    page.locator("#lessonHistory summary").click()
    page.screenshot(path=str(output / "learn03-history.png"), full_page=True)
    clear = page.locator("#lessonHistoryClear")
    page.once("dialog", lambda dialog: dialog.dismiss())
    clear.click()
    expect(history_cells(page, completed_roles[0]).nth(1)).to_have_text("1")
    page.once("dialog", lambda dialog: dialog.accept())
    clear.click()
    expect(status).to_have_attribute("data-state", "saved")
    page.reload()
    expect(status).to_have_attribute("data-state", "ready")
    for role in ANSWERS:
        expect(history_cells(page, role).nth(1)).to_have_text("0")
        expect(history_cells(page, role).nth(2)).to_have_text("0 / 0")
    print(
        f"PROOF LEARN03-HISTORY {len(completed_roles)} roles; reload, cancel, clear, reload",
        flush=True,
    )
