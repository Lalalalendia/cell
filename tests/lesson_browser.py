"""Exercise function checks after actual, normally completed game scenarios."""

from playwright.sync_api import expect

ANSWERS = {
    "neutrophil": (1, 0),
    "eosinophil": (2, 1),
    "basophil": (0, 2),
    "monocyte": (1, 0),
    "b": (2, 1),
    "cd8": (0, 2),
    "nk": (1, 0),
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
    for i, correct in enumerate(ANSWERS[role]):
        expect(progress).to_have_text(f"Вопрос {i + 1} / 2")
        expect(next_button).to_be_disabled()
        expect(feedback).to_be_empty()
        expect(choices).to_have_count(3)
        chosen = (correct + 1) % 3 if i == 0 else correct
        choices.nth(chosen).click()
        expect(feedback).to_contain_text("Неверно." if i == 0 else "Верно.")
        expect(feedback).to_contain_text("Правильный ответ:")
        expect(panel.locator("button.correct")).to_have_count(1)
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
