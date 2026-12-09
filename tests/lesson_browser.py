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
            page.locator("#lesson").screenshot(path=str(output / f"learn02-{role}.png"))
        next_button.click()
    expect(panel.locator("#lessonPrompt")).to_have_text("Результат: 1 / 2")
    expect(next_button).to_be_hidden()
    assert page.evaluate("JSON.stringify(sim.state)") == before
    print(f"PROOF LEARN02-{role.upper()} 2/2; explicit answers; score 1/2", flush=True)
