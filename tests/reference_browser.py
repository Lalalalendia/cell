"""ATLAS-04 actual offline reference acceptance, using existing Chromium install."""

import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from tests.atlas_browser import read_catalog, NAMES
from tools.catalog_profile import CATALOG_COUNT, PER_CLASS


def verify_pair(page, row):
    expect(page.locator("#refStatus")).to_have_attribute("data-state", "ready")
    expect(page.locator("#refImages")).to_be_visible()
    images = page.locator("#refImages img")
    expect(images).to_have_count(2)
    assert images.nth(0).get_attribute("src") == row["photoPath"]
    assert images.nth(1).get_attribute("src") == row["spritePath"]
    assert images.evaluate_all(
        "(imgs)=>imgs.map(i=>[i.naturalWidth,i.naturalHeight])"
    ) == [
        [row["photoWidth"], row["photoHeight"]],
        [row["width"], row["height"]],
    ]
    expect(page.locator("#refMetadata")).to_contain_text(row["id"])


def verify_classes(page, rows, output):
    visited = set()
    for cell, name in NAMES.items():
        page.locator("#refClass").select_option(cell)
        expect(page.locator("#refName")).to_have_text(name)
        expect(page.locator("#refRoles li")).to_have_count(
            3 if cell == "lymphocyte" else 1
        )
        for field in (
            "refSize",
            "refNucleus",
            "refCytoplasm",
            "refClue",
            "refCaution",
            "refFunction",
            "refGameCaution",
        ):
            expect(page.locator("#" + field)).not_to_be_empty()
        group = [r for r in rows if r["cellType"] == cell]
        expect(page.locator("#refSpecimen option")).to_have_count(PER_CLASS)
        expect(page.locator("#refPrev")).to_be_disabled()
        for row in group:
            page.locator("#refSpecimen").select_option(row["id"])
            verify_pair(page, row)
            visited.add(row["id"])
        expect(page.locator("#refNext")).to_be_disabled()
        page.locator("#refPrev").click()
        verify_pair(page, group[-2])
        page.locator("#refNext").click()
        verify_pair(page, group[-1])
        page.screenshot(path=str(output / (cell + ".png")), full_page=True)
    assert len(visited) == CATALOG_COUNT
    print(
        f"PROOF ATLAS04-PAIRS {CATALOG_COUNT}/{CATALOG_COUNT} pairs; 5/5 classes; 7/7 roles",
        flush=True,
    )


def verify_mobile(page, rows, output):
    page.set_viewport_size({"width": 320, "height": 760})
    page.locator("#refClass").select_option("lymphocyte")
    row = next(r for r in rows if r["cellType"] == "lymphocyte")
    verify_pair(page, row)
    page.wait_for_function("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path=str(output / "mobile.png"), full_page=True)
    expect(page.locator("#refCaution")).to_contain_text("B-, T- или NK-подтип")
    print("PROOF ATLAS04-MOBILE 320px, subtype caveat, navigation", flush=True)


def verify_navigation(page, current):
    nav = page.locator("header .section-nav")
    expect(nav.locator("a")).to_have_count(3)
    expect(nav.locator('[aria-current="page"]')).to_have_count(1)
    expect(nav.locator('[aria-current="page"]')).to_have_attribute("href", current)
    for link in nav.locator("a").all():
        bounds = link.bounding_box()
        assert bounds and bounds["height"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def verify_atlas_compact(page, output):
    details = page.locator("#atlasSettings")
    summary = details.locator("summary")
    expect(details).not_to_have_attribute("open", "")
    expect(page.locator("#atlasMode")).to_be_hidden()
    first = page.locator("#atlasChoices button").first
    expect(first).to_be_enabled()
    page.evaluate("window.scrollTo(0, 0)")
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 760})
        bounds = first.bounding_box()
        assert bounds and bounds["y"] + bounds["height"] <= 760, bounds
        image = page.locator("#atlasImage").bounding_box()
        assert image and image["height"] >= 230, image
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        print(
            f"PROOF UI04-TASK {width}px first answer bottom={bounds['y'] + bounds['height']:.1f}"
        )
        page.screenshot(path=str(output / f"ui04-atlas-{width}.png"), full_page=True)
    before = page.locator("#atlasImage").get_attribute("src")
    progress = page.locator("#atlasProgress").inner_text()
    summary.focus()
    summary.press("Enter")
    expect(page.locator("#atlasMode")).to_be_visible()
    expect(page.locator("#atlasRestart")).to_be_enabled()
    summary.press("Enter")
    expect(page.locator("#atlasMode")).to_be_hidden()
    assert page.locator("#atlasImage").get_attribute("src") == before
    assert page.locator("#atlasProgress").inner_text() == progress
    page.set_viewport_size({"width": 320, "height": 760})



def wait_launch(page, cell, specimen, role=None):
    page.wait_for_function(
        "([cell,id])=>sim.state.cellType===cell && activeSpecimen===id && sprite?.naturalWidth>0",
        arg=[cell, specimen],
    )
    expect(page.locator("#classSelect")).to_have_value(cell)
    expect(page.locator("#specimenSelect")).to_have_value(specimen)
    if role:
        page.wait_for_function("(r)=>sim.state.lymph.role===r", arg=role)
        expect(page.locator("#lymphRole")).to_have_value(role)
        expect(page.locator("#lymphNote")).to_be_visible()


def verify_launches(page, bundle, rows, output):
    reference = (bundle / "reference.html").resolve().as_uri()
    for cell in NAMES:
        row = [r for r in rows if r["cellType"] == cell][1]
        roles = ("b", "cd8", "nk") if cell == "lymphocyte" else (None,)
        for i, role in enumerate(roles):
            page.goto(reference)
            page.locator("#refClass").select_option(cell)
            page.locator("#refSpecimen").select_option(row["id"])
            verify_pair(page, row)
            links = page.locator("#refRoles a")
            expect(links).to_have_count(len(roles))
            link = links.nth(i)
            bounds = link.bounding_box()
            assert bounds and bounds["height"] >= 44
            link.click()
            wait_launch(page, cell, row["id"], role)
    page.screenshot(path=str(output / "learn01-nk-game.png"), full_page=True)
    print("PROOF LEARN01-LINKS 7/7 roles; exact selected specimens; offline")


def verify_invalid_launches(page, bundle, rows):
    game = (bundle / "index.html").resolve().as_uri()
    first = next(r for r in rows if r["cellType"] == "neutrophil")
    lymph = next(r for r in rows if r["cellType"] == "lymphocyte")
    invalid = (
        "cell=__proto__&specimen=" + first["id"],
        "cell=monocyte&specimen=" + first["id"],
        "cell=lymphocyte&specimen=" + lymph["id"] + "&role=unknown",
        "cell=lymphocyte&specimen=" + lymph["id"],
        "cell=neutrophil&specimen=../outside.png",
        "cell=neutrophil&specimen=" + first["id"] + "&cell=monocyte",
        "cell=neutrophil&specimen=" + first["id"] + "&role=nk",
    )
    for fragment in invalid:
        page.goto(game + "#" + fragment)
        # A hash-only navigation does not reboot the offline app.
        page.reload()
        wait_launch(page, "neutrophil", first["id"])
        expect(page.locator("#catalogStatus")).to_contain_text("Некорректная ссылка")
    print("PROOF LEARN01-INVALID 7/7 rejected; default catalog specimen only")


def verify_source_checkout(browser, output):
    page = browser.new_page(viewport={"width": 320, "height": 760})
    page.goto((Path(__file__).resolve().parents[1] / "reference.html").as_uri())
    expect(page.locator("#refStatus")).to_have_attribute("data-state", "unavailable")
    page.locator("#refClass").select_option("monocyte")
    expect(page.locator("#refName")).to_have_text("Моноцит")
    expect(page.locator("#refSpecimen")).to_be_disabled()
    expect(page.locator("#refImages")).to_be_hidden()
    expect(page.locator("#refFunction")).not_to_be_empty()
    expect(page.locator("#refRoles a")).to_have_count(0)
    page.screenshot(path=str(output / "no-catalog.png"), full_page=True)
    page.close()
    print("PROOF ATLAS04-NO-CATALOG class facts usable without images", flush=True)


def run(bundle, output):
    rows = read_catalog(bundle)
    output.mkdir(parents=True, exist_ok=True)
    errors, external = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console", lambda m: errors.append(m.text) if m.type == "error" else None
        )
        page.on(
            "request",
            lambda r: external.append(r.url)
            if r.url.startswith(("http:", "https:"))
            else None,
        )
        page.goto((bundle / "atlas.html").resolve().as_uri())
        verify_navigation(page, "atlas.html")
        page.locator('a[href="reference.html"]').click()
        expect(page.locator("#refStatus")).to_have_attribute("data-state", "ready")
        verify_navigation(page, "reference.html")
        verify_classes(page, rows, output)
        verify_mobile(page, rows, output)
        verify_navigation(page, "reference.html")
        page.locator('a[href="index.html"]').click()
        expect(page.locator("#classSelect")).to_be_enabled()
        verify_navigation(page, "index.html")
        page.locator('a[href="atlas.html"]').click()
        expect(page.locator("#atlasMode")).to_be_enabled()
        verify_navigation(page, "atlas.html")
        verify_atlas_compact(page, output)
        print("PROOF UI03-NAV three sections; current page; 44px targets; 320px")
        page.locator('a[href="reference.html"]').click()
        expect(page.locator("#refStatus")).to_have_attribute("data-state", "ready")
        verify_launches(page, bundle, rows, output)
        verify_invalid_launches(page, bundle, rows)
        verify_source_checkout(browser, output)
        browser.close()
    assert not errors, errors
    assert not external, external
    (output / "report.json").write_text(
        json.dumps(
            {
                "pairs": CATALOG_COUNT,
                "classes": 5,
                "roles": 7,
                "mobile": 320,
                "no_catalog": True,
                "browser_errors": errors,
                "external_requests": external,
            },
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
