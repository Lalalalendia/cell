"""ATLAS-01 acceptance using actual packed images and browser controls."""

import argparse
import hashlib
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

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
    assert len(rows) == 100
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


def verify_mode(page, mode, lookup, output):
    page.locator("#atlasMode").select_option(mode)
    page.locator("#atlasRestart").click()
    seen = set()
    stats = {k: [0, 0] for k in NAMES}
    for i in range(10):
        expect(page.locator("#atlasProgress")).to_have_text(f"Вопрос {i + 1} / 10")
        expect(page.locator("#atlasNext")).to_be_disabled()
        correct, identifier, cell = question_answer(page, mode, lookup)
        assert identifier not in seen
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
            page.screenshot(path=str(output / f"{mode}-feedback.png"), full_page=True)
        else:
            correct.click()
            expect(page.locator("#atlasFeedback")).to_contain_text("Верно.")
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
    assert all(v[0] == 2 for v in stats.values())
    print(
        f"PROOF ATLAS01-{mode.upper()} 10/10; 9 correct, 1 wrong; 5 balanced classes, no repeated targets",
        flush=True,
    )
    return stats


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
            mode: verify_mode(page, mode, lookup, output)
            for mode in ("photo", "sprite", "reverse")
        }
        page.locator("#atlasRestart").click()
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
        assert loaded == 100
        print(
            "PROOF ATLAS01-PHOTOS 100/100 hashes and actual Chromium decode; mobile 320px",
            flush=True,
        )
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
