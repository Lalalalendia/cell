"""ATLAS-01 acceptance using actual packed images and browser controls."""

import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from tools.catalog_profile import BASELINE_SHA, CATALOG_COUNT

NAMES = {
    "neutrophil": "Нейтрофил",
    "eosinophil": "Эозинофил",
    "basophil": "Базофил",
    "lymphocyte": "Лимфоцит",
    "monocyte": "Моноцит",
}


def read_catalog(bundle):
    raw = (bundle / "cell-catalog-data.js").read_text(encoding="utf-8")
    data = json.loads(raw.split(" = ", 1)[1].strip().rstrip(";"))
    rows = data["samples"]
    assert len(rows) == CATALOG_COUNT
    for s in rows:
        photo = bundle / s["photoPath"]
        assert hashlib.sha256(photo.read_bytes()).hexdigest() == s["photoSha256"]
        assert photo.stat().st_size == s["photoBytes"]
    return rows


def question_answer(page, mode, lookup):
    choices = page.locator("#atlasChoices button")
    expect(choices).to_have_count(5)
    expect(choices.first).to_be_enabled()
    if mode == "reverse":
        name = page.locator("#atlasPrompt").inner_text().split(": ", 1)[1]
        images = choices.locator("img")
        paths = [images.nth(i).get_attribute("src") for i in range(5)]
        classes = [lookup[p]["cellType"] for p in paths]
        assert set(classes) == set(NAMES)
        assert all("Вариант" in choices.nth(i).inner_text() for i in range(5))
        cell = next(k for k, v in NAMES.items() if v == name)
        index = classes.index(cell)
        return choices.nth(index), lookup[paths[index]]["id"], cell
    path = page.locator("#atlasImage").get_attribute("src")
    row = lookup[path]
    assert path == row[("photoPath" if mode == "photo" else "spritePath")]
    expect(page.locator("#atlasImage")).to_be_visible()
    return choices.filter(has_text=NAMES[row["cellType"]]), row["id"], row["cellType"]


def verify_explanation(page, cell, wrong):
    explanation = page.locator("#atlasExplanation")
    expect(explanation).to_be_visible()
    expect(page.locator("#atlasFeatures h3")).to_have_text(NAMES[cell])
    expect(page.locator("#atlasFeatures dt")).to_have_count(4)
    expect(explanation).to_contain_text("типичные признаки класса")
    expect(explanation.locator("a")).to_have_count(2)
    if wrong:
        expect(page.locator("#atlasContrast")).to_be_visible()
        expect(page.locator("#atlasContrast dt")).to_have_count(4)
        assert (
            page.locator("#atlasContrast h3").inner_text()
            != "Вы выбрали: " + NAMES[cell]
        )
    else:
        expect(page.locator("#atlasContrast")).to_be_hidden()


def setting(page, selector):
    details = page.locator("#atlasSettings")
    if details.get_attribute("open") is None:
        details.locator("summary").click()
    return page.locator(selector)


def verify_mode(page, mode, lookup, output, reserve):
    setting(page, "#atlasMode").select_option(mode)
    setting(page, "#atlasRestart").click()
    page.locator("#atlasSettings summary").click()
    seen = set()
    stats = {k: [0, 0] for k in NAMES}
    for i in range(10):
        expect(page.locator("#atlasProgress")).to_have_text(f"Вопрос {i + 1} / 10")
        expect(page.locator("#atlasNext")).to_be_disabled()
        expect(page.locator("#atlasExplanation")).to_be_hidden()
        expect(page.locator("#atlasFeatures")).to_be_empty()
        expect(page.locator("#atlasContrast")).to_be_empty()
        correct, identifier, cell = question_answer(page, mode, lookup)
        assert identifier not in seen and identifier not in reserve
        if mode == "reverse":
            images = page.locator("#atlasChoices img")
            assert all(
                lookup[img.get_attribute("src")]["id"] not in reserve
                for img in images.all()
            )
        seen.add(identifier)
        stats[cell][0] += 1
        if i == 0:
            buttons = page.locator("#atlasChoices button")
            target_id = correct.get_attribute("data-choice")
            wrong = next(
                buttons.nth(j)
                for j in range(5)
                if buttons.nth(j).get_attribute("data-choice") != target_id
            )
            wrong.click()
            stats[cell][1] += 1
            expect(page.locator("#atlasFeedback")).to_contain_text("Неверно.")
            verify_explanation(page, cell, True)
            page.screenshot(path=str(output / f"{mode}-feedback.png"), full_page=True)
        else:
            correct.click()
            expect(page.locator("#atlasFeedback")).to_contain_text("Верно.")
            verify_explanation(page, cell, False)
        expect(page.locator("#atlasChoices button:disabled")).to_have_count(5)
        expect(page.locator("#atlasChoices .correct")).to_have_count(1)
        expect(
            page.locator("#atlasStats tr[data-class='" + cell + "'] td").nth(1)
        ).to_have_text(str(stats[cell][0]))
        expect(
            page.locator("#atlasStats tr[data-class='" + cell + "'] td").nth(3)
        ).to_have_text(str(stats[cell][1]))
        page.locator("#atlasNext").click()
    expect(page.locator("#atlasPrompt")).to_have_text("Результат: 9 / 10")
    expect(page.locator("#atlasExplanation")).to_be_hidden()
    assert all(v[0] == 2 for v in stats.values())
    print(
        f"PROOF ATLAS03-{mode.upper()} 10/10 explanations; hidden before next answer",
        flush=True,
    )
    print(
        f"PROOF ATLAS01-{mode.upper()} 10/10; 9 correct, 1 wrong; 5 balanced classes, no repeated targets",
        flush=True,
    )
    return stats


def history_total(page, column):
    return sum(
        int(text)
        for text in page.locator(
            f"#atlasHistory tr td:nth-child({column})"
        ).all_inner_texts()
    )


def verify_history(page, lookup, output):
    page.reload()
    expect(page.locator("#atlasMode")).to_be_enabled()
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "ready")
    assert history_total(page, 2) == 10
    assert history_total(page, 3) == 1
    assert history_total(page, 4) == 1
    missed_class = (
        page.locator("#atlasHistory tr")
        .filter(has=page.locator("td:nth-child(4)", has_text="1"))
        .get_attribute("data-class")
    )
    setting(page, "#atlasTraining").select_option("review")
    expect(page.locator("#atlasProgress")).to_have_text("Вопрос 1 / 1")
    correct, _, cell = question_answer(page, "photo", lookup)
    assert cell == missed_class
    correct.click()
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "saved")
    assert history_total(page, 2) == 11
    assert history_total(page, 3) == 1
    assert history_total(page, 4) == 0
    page.screenshot(path=str(output / "atlas02-review.png"), full_page=True)
    page.locator("#atlasNext").click()
    expect(page.locator("#atlasPrompt")).to_have_text("Результат: 1 / 1")
    setting(page, "#atlasRestart").click()
    expect(page.locator("#atlasPrompt")).to_have_text("Нет ошибок для повторения")
    setting(page, "#atlasMode").select_option("sprite")
    assert history_total(page, 2) == 10
    assert history_total(page, 4) == 1
    setting(page, "#atlasMode").select_option("photo")
    assert history_total(page, 2) == 11
    assert history_total(page, 4) == 0
    print(
        "PROOF ATLAS02-HISTORY reload, mode isolation, correction and empty review PASS",
        flush=True,
    )
    return missed_class


def verify_weak_training(page, lookup, weak, output):
    setting(page, "#atlasTraining").select_option("weak")
    counts = {k: 0 for k in NAMES}
    seen = set()
    for i in range(10):
        expect(page.locator("#atlasProgress")).to_have_text(f"Вопрос {i + 1} / 10")
        correct, identifier, cell = question_answer(page, "photo", lookup)
        assert identifier not in seen
        seen.add(identifier)
        counts[cell] += 1
        correct.click()
        page.locator("#atlasNext").click()
    expect(page.locator("#atlasPrompt")).to_have_text("Результат: 10 / 10")
    assert counts[weak] == 4 and all(counts.values())
    assert history_total(page, 2) == 21
    page.screenshot(path=str(output / "atlas02-weak.png"), full_page=True)
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator("#atlasHistoryReset").click()
    assert history_total(page, 2) == 0
    page.reload()
    expect(page.locator("#atlasMode")).to_be_enabled()
    assert history_total(page, 2) == 0
    setting(page, "#atlasMode").select_option("reverse")
    assert history_total(page, 2) == 0
    print(
        "PROOF ATLAS02-WEAK 10/10; 4 weak targets, all five classes; clear persists",
        flush=True,
    )
    return counts


def verify_blocked_storage(browser, bundle, lookup, output):
    page = browser.new_page(viewport={"width": 320, "height": 760})
    page.add_init_script("""Object.defineProperty(window, 'localStorage', {
      get(){throw new DOMException('Storage blocked','SecurityError')}
    });""")
    page.goto((bundle / "atlas.html").resolve().as_uri())
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "unavailable")
    correct, _, _ = question_answer(page, "photo", lookup)
    correct.click()
    assert history_total(page, 2) == 1
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "unavailable")
    page.wait_for_function("document.documentElement.scrollWidth<=window.innerWidth")
    page.screenshot(path=str(output / "atlas02-blocked-mobile.png"), full_page=True)
    page.close()
    print(
        "PROOF ATLAS02-FALLBACK blocked storage; in-memory learning and 320px layout PASS",
        flush=True,
    )


def verify_catalog_upgrade(browser, bundle, rows):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    previous = {
        "schema": 1,
        "catalogId": BASELINE_SHA,
        "modes": {
            "photo": {
                rows[0]["photoSha256"]: {"attempted": 1, "wrong": 1, "pending": True}
            },
            "sprite": {},
            "reverse": {},
        },
    }
    page.add_init_script(
        "const key = "
        + json.dumps("cell.atlas.history.v1:" + BASELINE_SHA)
        + "; if (!localStorage.getItem(key)) localStorage.setItem(key,"
        + json.dumps(json.dumps(previous))
        + ");"
    )
    page.goto((bundle / "atlas.html").resolve().as_uri())
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "migrated")
    assert history_total(page, 2) == 1
    assert history_total(page, 4) == 1
    setting(page, "#atlasTraining").select_option("review")
    expect(page.locator("#atlasProgress")).to_have_text("Вопрос 1 / 1")
    assert page.locator("#atlasImage").get_attribute("src") == rows[0]["photoPath"]
    correct, _, _ = question_answer(page, "photo", {r["photoPath"]: r for r in rows})
    correct.click()
    assert history_total(page, 2) == 2
    assert history_total(page, 4) == 0
    page.reload()
    expect(page.locator("#atlasStorage")).to_have_attribute("data-state", "ready")
    assert history_total(page, 2) == 2
    assert history_total(page, 4) == 0
    assert (
        page.evaluate(
            "(key)=>JSON.parse(localStorage.getItem(key))",
            "cell.atlas.history.v1:" + BASELINE_SHA,
        )
        == previous
    )
    page.close()
    print(
        "PROOF MODEL03-HISTORY compatible history copied once; old history intact; review corrected",
        flush=True,
    )


def reserve_ids(rows):
    by_class = {
        cell: [r["id"] for r in rows if r["cellType"] == cell] for cell in NAMES
    }
    return {identifier for group in by_class.values() for identifier in group[-6:]}


def verify_control(page, lookup, rows, output):
    reserve = reserve_ids(rows)
    assert len(reserve) == 30
    page.reload()
    expect(page.locator("#atlasTraining")).to_be_enabled()
    before = page.evaluate("JSON.stringify(Object.entries(localStorage).sort())")
    setting(page, "#atlasTraining").select_option("control")
    page.locator("#atlasSettings summary").click()
    expect(page.locator("#atlasMode")).to_be_disabled()
    expect(page.locator("#atlasHistoryPanel")).to_be_hidden()
    seen = set()
    counts = {cell: 0 for cell in NAMES}
    for i in range(10):
        expect(page.locator("#atlasProgress")).to_have_text(
            f"Контроль: вопрос {i + 1} / 10"
        )
        expect(page.locator("#atlasStatsPanel")).to_be_hidden()
        expect(page.locator("#atlasStats")).to_be_empty()
        correct, identifier, cell = question_answer(page, "photo", lookup)
        assert identifier in reserve and identifier not in seen
        seen.add(identifier)
        counts[cell] += 1
        buttons = page.locator("#atlasChoices button")
        choice = (
            correct
            if i
            else next(
                b
                for b in buttons.all()
                if b.get_attribute("data-choice")
                != correct.get_attribute("data-choice")
            )
        )
        choice.click()
        expect(page.locator("#atlasFeedback")).to_have_text("Ответ принят.")
        expect(page.locator("#atlasExplanation")).to_be_hidden()
        expect(
            page.locator("#atlasChoices .correct, #atlasChoices .wrong")
        ).to_have_count(0)
        expect(page.locator("#atlasChoices button:disabled")).to_have_count(5)
        if i == 0:
            page.screenshot(
                path=str(output / "learn05-control-blind.png"), full_page=True
            )
        page.locator("#atlasNext").click()
    assert all(n == 2 for n in counts.values())
    expect(page.locator("#atlasPrompt")).to_have_text("Результат: 9 / 10")
    expect(page.locator("#atlasStatsPanel")).to_be_visible()
    assert (
        page.evaluate("JSON.stringify(Object.entries(localStorage).sort())") == before
    )
    page.screenshot(path=str(output / "learn05-control-result.png"), full_page=True)
    setting(page, "#atlasTraining").select_option("balanced")
    expect(page.locator("#atlasMode")).to_be_enabled()
    expect(page.locator("#atlasHistoryPanel")).to_be_visible()
    print(
        "PROOF LEARN05-CONTROL 10/10 reserve only; no interim answers or history writes",
        flush=True,
    )



def verify_pilot_phase(page, lookup, reserve, seen, phase, score, output):
    counts = dict.fromkeys(NAMES, 0)
    for i in range(10):
        expect(page.locator("#atlasProgress")).to_have_text(f"{phase}: вопрос {i + 1} / 10")
        expect(page.locator("#atlasStatsPanel")).to_be_hidden()
        expect(page.locator("#atlasHistoryPanel")).to_be_hidden()
        expect(page.locator("#atlasNext")).to_be_disabled()
        correct, identifier, cell = question_answer(page, "photo", lookup)
        assert identifier not in seen
        assert (identifier in reserve) == (phase != "Обучение")
        seen.add(identifier)
        counts[cell] += 1
        wrong = i >= score
        buttons = page.locator("#atlasChoices button")
        choice = correct if not wrong else next(
            b for b in buttons.all() if b.get_attribute("data-choice") != correct.get_attribute("data-choice")
        )
        choice.click()
        if phase == "Обучение":
            verify_explanation(page, cell, wrong)
        else:
            expect(page.locator("#atlasFeedback")).to_have_text("Ответ принят.")
            expect(page.locator("#atlasExplanation")).to_be_hidden()
            expect(page.locator("#atlasChoices .correct, #atlasChoices .wrong")).to_have_count(0)
        if i == 0:
            page.screenshot(path=str(output / ("learn06-" + phase + ".png")), full_page=True)
        page.locator("#atlasNext").click()
    assert all(n == 2 for n in counts.values())


def verify_pilot(page, lookup, rows, output):
    page.reload()
    expect(page.locator("#atlasTraining")).to_be_enabled()
    before = page.evaluate("JSON.stringify(Object.entries(localStorage).sort())")
    reserve, seen = reserve_ids(rows), set()
    setting(page, "#atlasTraining").select_option("pilot")
    page.locator("#atlasSettings summary").click()
    expect(page.locator("#atlasMode")).to_be_disabled()
    for phase, score in (("До обучения", 4), ("Обучение", 6), ("После обучения", 8)):
        verify_pilot_phase(page, lookup, reserve, seen, phase, score, output)
    assert len(seen) == 30
    expect(page.locator("#atlasProgress")).to_have_text("Пилот завершён")
    expect(page.locator("#atlasPrompt")).to_have_text("До: 4 / 10 · После: 8 / 10")
    expect(page.locator("#atlasFeedback")).to_contain_text("Изменение: +40 п.п.")
    expect(page.locator("#atlasStatsPanel")).to_be_hidden()
    assert page.evaluate("JSON.stringify(Object.entries(localStorage).sort())") == before
    page.screenshot(path=str(output / "learn06-result.png"), full_page=True)
    setting(page, "#atlasRestart").click()
    expect(page.locator("#atlasProgress")).to_have_text("До обучения: вопрос 1 / 10")
    setting(page, "#atlasTraining").select_option("balanced")
    expect(page.locator("#atlasMode")).to_be_enabled()
    expect(page.locator("#atlasHistoryPanel")).to_be_visible()
    print("PROOF LEARN06-PILOT 30/30 disjoint; 4/10 -> 8/10; +40 pp synthetic answers; no history writes", flush=True)


def run(bundle, output):
    output.mkdir(parents=True, exist_ok=True)
    rows = read_catalog(bundle)
    lookup = {s[key]: s for s in rows for key in ("photoPath", "spritePath")}
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        page.goto((bundle / "atlas.html").resolve().as_uri())
        expect(page.locator("#atlasMode")).to_be_enabled()
        report = {
            mode: verify_mode(page, mode, lookup, output, reserve_ids(rows))
            for mode in ("photo", "sprite", "reverse")
        }
        setting(page, "#atlasRestart").click()
        expect(page.locator("#atlasProgress")).to_have_text("Вопрос 1 / 10")
        page.set_viewport_size({"width": 320, "height": 760})
        page.wait_for_function(
            "document.documentElement.scrollWidth<=window.innerWidth"
        )
        expect(page.locator("#atlasChoices button").first).to_be_enabled()
        page.screenshot(path=str(output / "atlas-mobile.png"), full_page=True)
        loaded = page.evaluate(
            """async paths=>{const images=paths.map(src=>{const i=new Image();i.src=src;return i;});await Promise.all(images.map(i=>i.decode()));return images.filter(i=>i.naturalWidth>0).length;}""",
            [s["photoPath"] for s in rows],
        )
        assert loaded == CATALOG_COUNT
        print(
            f"PROOF ATLAS01-PHOTOS {CATALOG_COUNT}/{CATALOG_COUNT} hashes and actual Chromium decode; mobile 320px",
            flush=True,
        )
        page.set_viewport_size({"width": 1280, "height": 900})
        weak = verify_history(page, lookup, output)
        report["weak_training"] = verify_weak_training(page, lookup, weak, output)
        verify_blocked_storage(browser, bundle, lookup, output)
        verify_catalog_upgrade(browser, bundle, rows)
        verify_control(page, lookup, rows, output)
        verify_pilot(page, lookup, rows, output)
        browser.close()
    assert not errors, errors
    (output / "report.json").write_text(
        json.dumps(
            {"modes": report, "photos": loaded, "browser_errors": errors},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    run(a.bundle, a.output)
