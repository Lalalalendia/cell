"""Browser acceptance uses only synthetic fixtures, never artificial approvals of real cells."""

from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright, expect
from tests.atlas_browser import verify_mode
from tests.test_review_import import fixture, payload, write_csv
from tools.pack_game import package


def verify_reviewed_atlas(page, bundle, root):
    runtime = payload(bundle)
    assert runtime["expertReview"] == "imported"
    rows = runtime["samples"]
    assert len(rows) == 10 and all(s["id"].endswith(("_1", "_2")) for s in rows)
    lookup = {s[key]: s for s in rows for key in ("photoPath", "spritePath")}
    page.goto((bundle / "atlas.html").as_uri())
    expect(page.locator("#atlasReviewStatus")).to_have_attribute(
        "data-mode", "imported"
    )
    expect(page.locator("#atlasReviewStatus")).to_contain_text(
        "импортированным заключениям"
    )
    control = page.locator('#atlasTraining option[value="control"]')
    expect(control).to_have_attribute("disabled", "")
    assert control.evaluate("(option) => option.disabled")
    assert page.locator('#atlasTraining option[value="pilot"]').evaluate("(option) => option.disabled")
    expect(page.locator("#atlasControlNote")).to_contain_text("Контроль недоступен")
    for mode in ("photo", "sprite", "reverse"):
        verify_mode(page, mode, lookup, root, set())
    keys = page.evaluate("Object.keys(localStorage)")
    assert "cell.atlas.history.v1:" + runtime["historyCatalogSha256"] in keys
    assert "cell.atlas.history.v1:" + runtime["sourceCatalogSha256"] not in keys
    page.goto((bundle / "reference.html").as_uri())
    expect(page.locator("#refReviewStatus")).to_have_attribute("data-mode", "imported")
    expect(page.locator("#refStatus")).to_have_attribute("data-state", "ready")
    expect(page.locator("#refSpecimen option")).to_have_count(2)
    page.goto((bundle / "index.html").as_uri())
    expect(page.locator("#catalogStatus")).to_contain_text("10 моделей")
    expect(page.locator("#catalogStatus")).to_contain_text(
        "импортированным заключениям"
    )


def run():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        source, _, rows = fixture(root)
        review = write_csv(root / "review.csv", rows)
        bundle = root / "reviewed"
        package(source, bundle, review=review)
        errors = []
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "console",
                lambda m: errors.append(m.text) if m.type == "error" else None,
            )
            verify_reviewed_atlas(page, bundle, root)
            browser.close()
        assert not errors, errors
    print(
        "PROOF MODEL04-FIXTURE 30/30 synthetic questions; 10 selected; excluded assets absent; isolated history; not expert review",
        flush=True,
    )


if __name__ == "__main__":
    run()
