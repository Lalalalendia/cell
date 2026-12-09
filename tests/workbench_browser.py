"""ATLAS-05: real-catalog read-only proof and synthetic CSV roundtrip."""

import argparse
import csv
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright, expect
from tests.test_review_workbench import pending_fixture
from tools.pack_review import attach
from tools.pack_game import package
from tools.review_import import load_review


def template(source):
    with (source / "review/REVIEW.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ready(page):
    expect(page.locator("#reviewImageStatus")).to_have_attribute("data-state", "ready")
    expect(page.locator("#reviewImages img")).to_have_count(3)


def verify_layout(page, output):
    images = page.locator("#reviewImages img")
    page.evaluate("window.scrollTo(0, 0)")
    boxes = [img.bounding_box() for img in images.all()]
    assert all(box and box["height"] >= 260 for box in boxes)
    assert all(box["y"] == boxes[0]["y"] for box in boxes)
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 760})
        page.evaluate("window.scrollTo(0, 0)")
        first = images.first.bounding_box()
        assert first and first["height"] >= 190, first
        bottom = first["y"] + first["height"]
        assert bottom <= 760, first
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        height = page.evaluate("document.documentElement.scrollHeight")
        print(
            f"PROOF UI05-REVIEW {width}px first image bottom={bottom:.1f}; page={height}"
        )
        page.screenshot(path=str(output / f"ui05-review-{width}.png"), full_page=True)
    page.set_viewport_size({"width": 320, "height": 760})


def read_only(browser, source, output, *, control=False, other=None):
    rows = template(source)
    total, per_class = (50, 10) if control else (150, 30)
    assert len(rows) == total
    assert all(r["expert_status"] == "pending" for r in rows)
    if control:
        assert all(r["cohort"] == "control" for r in rows)
    output.mkdir(parents=True, exist_ok=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors, network = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "request",
        lambda r: network.append(r.url)
        if r.url.startswith(("http:", "https:"))
        else None,
    )
    page.goto((source / "review/index.html").resolve().as_uri())
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text(
        f"ожидают {total} · приняты 0"
    )
    if control:
        expect(page.locator("#reviewScope")).to_have_attribute("data-scope", "control")
    for cell in sorted({r["dataset_class"] for r in rows}):
        page.locator("#reviewClass").select_option(cell)
        expect(page.locator("#reviewSpecimen option")).to_have_count(per_class)
        ready(page)
        row = next(
            r for r in rows if r["id"] == page.locator("#reviewSpecimen").input_value()
        )
        assert (
            page.locator("#reviewImages img").nth(0).get_attribute("src")
            == "../" + row["photo"]
        )
        assert (
            page.locator("#reviewImages img").nth(1).get_attribute("src")
            == "masks/" + row["mask_sha256"] + ".png"
        )
        assert (
            page.locator("#reviewImages a").nth(1).get_attribute("href")
            == "../" + row["mask"]
        )
        expect(page.locator("#decision")).to_have_value("")
    count = page.evaluate(
        """async paths=>{const images=paths.map(src=>{const i=new Image();i.src=src;return i;});await Promise.all(images.map(i=>i.decode()));return images.length;}""",
        ["../" + r["mask"] for r in rows]
        + ["masks/" + r["mask_sha256"] + ".png" for r in rows],
    )
    assert count == 2 * total
    page.screenshot(path=str(output / "review-desktop.png"), full_page=True)
    verify_layout(page, output)
    page.screenshot(path=str(output / "review-mobile.png"), full_page=True)
    expect(page.locator("#reviewCounts")).to_contain_text(
        f"ожидают {total} · приняты 0"
    )
    if other is not None:
        before = page.evaluate("JSON.stringify(Object.entries(localStorage).sort())")
        confirm_import(page, other / "review/REVIEW.csv")
        expect(page.locator("#reviewMessage")).to_contain_text("Импорт отклонён")
        expect(page.locator("#reviewCounts")).to_contain_text(
            f"ожидают {total} · приняты 0"
        )
        assert (
            page.evaluate("JSON.stringify(Object.entries(localStorage).sort())")
            == before
        )
    page.close()
    assert not errors and not network, (errors, network)
    marker = "MODEL07-REAL" if control else "ATLAS05-REAL"
    print(
        f"PROOF {marker} {total}/{total} source masks + {total}/{total} previews decoded; 5 classes; 320px; all pending; offline",
        flush=True,
    )


def choose(page, row):
    page.locator("#reviewSpecimen").select_option(row["id"])
    ready(page)


def fill(page, decision, label="agree", mask="adequate", notes=""):
    page.locator("#reviewer").fill('SYNTHETIC TEST ONLY, "reviewer"')
    page.locator("#label_assessment").select_option(label)
    page.locator("#mask_assessment").select_option(mask)
    page.locator("#decision").select_option(decision)
    page.locator("#notes").fill(notes)
    for control in ("Class", "Filter", "Specimen", "Prev", "Next", "Export", "Import"):
        expect(page.locator("#review" + control)).to_be_disabled()


def confirm_import(page, path):
    page.once("dialog", lambda d: d.accept())
    page.locator("#reviewImport").set_input_files(str(path))


def synthetic_roundtrip(browser, root):
    source, data, rows = pending_fixture(root)
    attach(source)
    page = browser.new_page(accept_downloads=True)
    page.goto((source / "review/index.html").as_uri())
    ready(page)
    first = rows[0]
    choose(page, first)
    fill(page, "accept", mask="needs_correction")
    page.locator("#reviewSave").click()
    expect(page.locator("#reviewMessage")).to_contain_text("адекватной маски")
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 0")
    page.locator("#mask_assessment").select_option("adequate")
    page.locator("#reviewSave").click()
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 1")
    page.reload()
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 1")
    for cell in sorted({r["dataset_class"] for r in rows} - {first["dataset_class"]}):
        choose(page, next(r for r in rows if r["dataset_class"] == cell))
        fill(page, "accept")
        page.locator("#reviewSave").click()
        ready(page)
    choose(page, rows[1])
    fill(page, "reject", label="disagree", notes='SYNTHETIC, "reason"\nSecond line')
    page.locator("#reviewSave").click()
    ready(page)
    choose(page, rows[2])
    fill(page, "uncertain", label="uncertain", notes="SYNTHETIC uncertainty")
    page.locator("#reviewSave").click()
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text(
        "ожидают 13 · приняты 5 · отклонены 1 · сомнение 1"
    )
    with page.expect_download() as downloaded:
        page.locator("#reviewExport").click()
    exported = root / "export.csv"
    downloaded.value.save_as(str(exported))
    results, _ = load_review(exported, data["samples"], rows[0]["catalog_sha256"])
    assert list(results.values()).count("accepted") == 5
    assert list(results.values()).count("rejected") == 1
    assert list(results.values()).count("uncertain") == 1
    assert package(source, root / "selected", review=exported)["count"] == 5
    page.close()
    return source, exported


def verify_import(browser, source, exported, root):
    page = browser.new_page()
    page.goto((source / "review/index.html").as_uri())
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 0")
    confirm_import(page, exported)
    expect(page.locator("#reviewMessage")).to_have_text("CSV импортирован.")
    expect(page.locator("#reviewCounts")).to_contain_text(
        "приняты 5 · отклонены 1 · сомнение 1"
    )
    invalid = root / "invalid.csv"
    invalid.write_text(
        exported.read_text(encoding="utf-8-sig").replace(
            template(source)[0]["photo_sha256"], "f" * 64
        ),
        encoding="utf-8-sig",
    )
    confirm_import(page, invalid)
    expect(page.locator("#reviewMessage")).to_contain_text("Импорт отклонён")
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 5")
    page.locator("#reviewFilter").select_option("accepted")
    ready(page)
    page.once("dialog", lambda d: d.accept())
    page.locator("#reviewClear").click()
    ready(page)
    expect(page.locator("#reviewCounts")).to_contain_text("приняты 4")
    page.close()
    print(
        "PROOF ATLAS05-CSV synthetic save/reload/export/import; 5 selected; invalid import atomic; clear; no real decisions",
        flush=True,
    )


def run(source, output, control=None):
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        read_only(browser, source, output, other=control)
        if control is not None:
            read_only(browser, control, output / "control", control=True, other=source)
            print(
                "PROOF MODEL07-CSV cross-catalog import rejected in both directions",
                flush=True,
            )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fixture_source, exported = synthetic_roundtrip(browser, root)
            verify_import(browser, fixture_source, exported, root)
        browser.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--control", type=Path)
    a = p.parse_args()
    run(a.catalog, a.output, a.control)
