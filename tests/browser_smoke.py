"""SIM-02: actual Chromium input and drawing, with real WBCAtt+ sample PNGs.

The test-only observer records canvas drawImage calls without replacing their behavior.
No direct mutation of simulation state. All game actions use the public UI.
"""

import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, expect
from tests.lesson_browser import verify_history_after_reload, verify_lesson

ROOT = Path(__file__).resolve().parents[1]
OBSERVE = """
(() => {
  let seed = 0xC311;
  Math.random = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  window.__cellDraw = {count:0,last:null};
  const original = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function(image,...args) {
    const result = original.call(this,image,...args);
    if(this.canvas.id==='field') {
      const m = this.getTransform();
      window.__cellDraw.count++;
      window.__cellDraw.last = {
        width:image.naturalWidth,height:image.naturalHeight,
        a:m.a,b:m.b,c:m.c,d:m.d,e:m.e,f:m.f,
        determinant:m.a*m.d-m.b*m.c,args
      };
    }
    return result;
  };
})();
"""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def png_bytes(mode, color):
    out = io.BytesIO()
    Image.new(mode, (48, 48), color).save(out, format="PNG")
    return out.getvalue()


def evidence(page, output, name):
    frame = page.evaluate("""() => ({
        image:(()=>{try{return document.querySelector('#field').toDataURL('image/png')}
          catch(e){if(e.name!=='SecurityError')throw e;return null;}})(),
        x:sim.state.player.x,y:sim.state.player.y,
        camera:{...viewCamera},screen:CellCamera.worldToScreen(viewCamera,sim.state.player.x,sim.state.player.y),
        draw:window.__cellDraw.last
    })""")
    # file:// PNGs have opaque origins in Chromium. Preserve security settings.
    if frame["image"] is None:
        raw = page.locator("#field").screenshot(animations="disabled", scale="css")
        frame["capture"] = "browser-screenshot"
    else:
        raw = base64.b64decode(frame["image"].split(",", 1)[1])
        frame["capture"] = "canvas-readback"
    (output / (name + "-canvas.png")).write_bytes(raw)
    with Image.open(io.BytesIO(raw)) as im:
        sx = im.width / frame["camera"]["width"]
        sy = im.height / frame["camera"]["height"]
        x = round(frame["screen"]["x"] * sx)
        y = round(frame["screen"]["y"] * sy)
        rx = round(48 * frame["camera"]["scale"] * sx)
        ry = round(48 * frame["camera"]["scale"] * sy)
        im.crop((x - rx, y - ry, x + rx, y + ry)).resize(
            (288, 288), Image.Resampling.NEAREST
        ).save(output / (name + "-detail.png"))
    page.screenshot(
        path=str(output / (name + "-page.png")), full_page=True, animations="disabled"
    )
    frame.pop("image")
    return frame


def mark(report, name, **details):
    report["checks"].append({"name": name, "result": "PASS", **details})
    print("PROOF " + name, flush=True)


def import_sprite(page, sample, models):
    path = models / sample["sprite"]
    check(
        hashlib.sha256(path.read_bytes()).hexdigest() == sample["sprite_sha256"],
        "sprite hash",
    )
    before = page.evaluate("window.__cellDraw.count")
    page.locator("#spriteInput").set_input_files(str(path))
    expect(page.locator("#spriteStatus")).to_contain_text(path.name)
    width, height = sample["sprite_size_px"]
    page.wait_for_function(
        "(a)=>window.__cellDraw.count>a[0]&&window.__cellDraw.last?.width===a[1]&&window.__cellDraw.last?.height===a[2]",
        arg=[before, width, height],
    )
    return page.evaluate("window.__cellDraw.last")


def verify_boot(page, output, samples, models, report):
    expect(page.locator("#score")).to_have_text("0 / 12")
    expect(page.locator("#spriteStatus")).to_contain_text("Используется схема")
    evidence(page, output, "01-procedural")
    mark(report, "SIM02-BOOT", protocol="file://")
    for i, sample in enumerate(samples, 2):
        last = import_sprite(page, sample, models)
        check(abs(last["determinant"] - 1) < 1e-8, "area-preserving resting draw")
        frame = evidence(page, output, f"{i:02d}-real")
        mark(
            report,
            f"SIM02-REAL-{i - 1}",
            sample=sample["id"],
            size=sample["sprite_size_px"],
            draw=frame["draw"],
        )


def verify_motion(page, output, samples, models, report):
    # Use the first specimen for movement and subsequent checks.
    import_sprite(page, samples[0], models)
    canvas = page.locator("#field")
    canvas.focus()
    page.keyboard.down("ArrowRight")
    try:
        page.wait_for_function(
            "sim.state.player.x>175 && sim.state.player.vx>100 && window.__cellDraw.last?.a>1.035"
        )
        frame = evidence(page, output, "05-moving")
        draw = frame["draw"]
        # Chromium may store canvas transforms at float32 precision.
        # The unit test retains its strict mathematical check; the browser
        # checks the measured transform with a bounded 2 ppm tolerance.
        print("MEASURED_MOVEMENT " + json.dumps(draw), flush=True)
        check(
            1.02 < draw["a"] <= 1.12
            and 0.89 < draw["d"] < 1
            and abs(draw["b"]) < 2e-6
            and abs(draw["c"]) < 2e-6
            and abs(draw["determinant"] - 1) < 2e-6,
            "actual horizontal canvas deformation: " + str(draw),
        )
        mark(
            report,
            "SIM02-MOVEMENT-DEFORMATION",
            draw=draw,
            position=[frame["x"], frame["y"]],
        )
    finally:
        page.keyboard.up("ArrowRight")
    page.wait_for_function("Math.hypot(sim.state.player.vx,sim.state.player.vy)<1")
    old_x = page.evaluate("sim.state.player.x")
    page.wait_for_timeout(250)
    check(
        abs(page.evaluate("sim.state.player.x") - old_x) < 2,
        "keyboard release stops movement",
    )
    mark(report, "SIM02-KEY-RELEASE")


def verify_import_failures(page, samples, models, report):
    # A failed import must not replace the previous valid texture.
    before = page.evaluate("sprite.naturalWidth")
    for name, buf in (
        ("opaque.png", png_bytes("RGB", (255, 255, 255))),
        ("empty.png", png_bytes("RGBA", (0, 0, 0, 0))),
        ("broken.png", b"not a PNG"),
    ):
        page.locator("#spriteInput").set_input_files(
            {"name": name, "mimeType": "image/png", "buffer": buf}
        )
        expect(page.locator("#spriteStatus")).to_contain_text("Ошибка")
        check(
            page.evaluate("sprite.naturalWidth") == before,
            "invalid import replaced active model",
        )
    mark(report, "SIM02-INVALID-IMPORT", cases=3)
    page.locator("#clearSprite").click()
    expect(page.locator("#spriteStatus")).to_contain_text("Используется схема")
    check(page.evaluate("sprite===null"), "schematic fallback")
    mark(report, "SIM02-SCHEME-FALLBACK")
    import_sprite(page, samples[0], models)


def verify_phagocytosis(page, output, report):
    canvas = page.locator("#field")
    page.locator("#reset").click()
    canvas.focus()
    page.keyboard.press("Space")
    page.wait_for_timeout(150)
    expect(page.locator("#score")).to_have_text("0 / 12")
    mark(report, "SIM02-RANGE-REJECTION")
    expect(page.locator("#lesson")).to_be_hidden()

    page.locator("#auto").click()
    expect(page.locator("#auto")).to_have_attribute("aria-pressed", "true")
    page.locator("#engulf").hover()
    page.mouse.down()
    try:
        page.wait_for_function("sim.state.eaten>=1", timeout=20000)
        evidence(page, output, "06-phagocytosis")
        mark(report, "SIM02-PHAGOCYTOSIS", count=page.evaluate("sim.state.eaten"))
        page.wait_for_function("sim.state.done===true", timeout=45000)
        expect(page.locator("#score")).to_have_text("12 / 12")
        evidence(page, output, "07-complete")
        mark(report, "SIM02-COMPLETE", elapsed=page.evaluate("sim.state.elapsed"))
    finally:
        page.mouse.up()
    verify_lesson(page, output, "neutrophil")
    page.locator("#reset").click()
    expect(page.locator("#lesson")).to_be_hidden()
    expect(page.locator("#score")).to_have_text("0 / 12")
    expect(page.locator("#auto")).to_have_attribute("aria-pressed", "false")
    check(
        page.evaluate("!sim.state.done && sprite!==null && sim.state.player.x===120"),
        "reset and appearance",
    )
    mark(report, "SIM02-RESET")


def verify_mobile_close(phone, output, samples, models, report):
    phone.goto((ROOT / "index.html").as_uri())
    import_sprite(phone, samples[1], models)
    for width in (320, 390):
        phone.set_viewport_size({"width": width, "height": 844})
        phone.wait_for_function(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
    field = phone.locator("#field")
    phone.wait_for_function(
        "viewCamera.close && viewCamera.width===540 && viewCamera.height===600"
    )
    check(
        phone.evaluate("viewCamera.scale===1.8 && viewCamera.close"),
        "mobile auto close-up",
    )
    rect = field.bounding_box()
    close_diameter = phone.evaluate(
        "2*sim.state.player.r*viewCamera.scale*canvas.getBoundingClientRect().width/viewCamera.width"
    )
    check(close_diameter >= 50, "mobile cell is large enough at 390 px")
    evidence(phone, output, "ui-mobile-close")
    mark(report, "UI01-MOBILE-CLOSE", diameter_css_px=close_diameter)
    expected = phone.evaluate(
        "CellCamera.screenToWorld(viewCamera,viewCamera.width*.8,viewCamera.height*.5)"
    )
    field.tap(position={"x": rect["width"] * 0.8, "y": rect["height"] * 0.5})
    phone.wait_for_function("sim.state.target!==null")
    target = phone.evaluate("sim.state.target")
    check(
        abs(target["x"] - expected["x"]) < 3 and abs(target["y"] - expected["y"]) < 3,
        "zoomed touch coordinate mapping",
    )
    phone.wait_for_function("sim.state.player.x>145")
    mark(report, "UI01-ZOOM-TOUCH", target=target, expected=expected)
    return close_diameter


def verify_mobile_overview(phone, output, report, close_diameter):
    field = phone.locator("#field")
    phone.locator("#reset").click()
    phone.locator("#cameraMode").select_option("overview")
    phone.wait_for_function("!viewCamera.close && viewCamera.width===960")
    overview_diameter = phone.evaluate(
        "2*sim.state.player.r*viewCamera.scale*canvas.getBoundingClientRect().width/viewCamera.width"
    )
    check(
        close_diameter / overview_diameter > 3,
        "close-up at least three times larger than overview",
    )
    evidence(phone, output, "ui-mobile-overview")
    mark(
        report,
        "UI01-OVERVIEW-TOGGLE",
        overview_diameter_css_px=overview_diameter,
        zoom_ratio=close_diameter / overview_diameter,
    )
    rect = field.bounding_box()
    field.tap(position={"x": rect["width"] * 0.65, "y": rect["height"] * 0.5})
    phone.wait_for_function("sim.state.target!==null && sim.state.player.x>145")
    target = phone.evaluate("sim.state.target")
    check(
        abs(target["x"] - 624) < 12 and abs(target["y"] - 270) < 12,
        "touch coordinate mapping",
    )
    evidence(phone, output, "08-mobile")
    mark(report, "SIM02-MOBILE-TOUCH", widths=[320, 390], target=target)
    phone.locator("#reset").click()
    phone.locator("#cameraMode").select_option("auto")
    phone.wait_for_function("viewCamera.close")
    phone.set_viewport_size({"width": 844, "height": 390})
    phone.wait_for_function("!viewCamera.close && canvas.width===960")
    phone.set_viewport_size({"width": 320, "height": 720})
    phone.wait_for_function(
        "viewCamera.close && canvas.width===540 && document.documentElement.scrollWidth<=window.innerWidth"
    )
    check(
        phone.evaluate("sim.state.eaten===0 && sim.state.cellType==='neutrophil'"),
        "rotation preserves scenario",
    )
    mark(report, "UI01-ROTATION")


def run(models, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((models / "manifest.json").read_text(encoding="utf-8"))
    samples = manifest["samples"]
    check(
        len(samples) == 3 and len({s["id"] for s in samples}) == 3,
        "three unique real models required",
    )
    report = {
        "schema": 1,
        "commit": os.environ.get("GITHUB_SHA"),
        "checks": [],
        "browser_errors": [],
        "sources": manifest["sources"],
        "sample_ids": [s["id"] for s in samples],
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        report["chromium"] = browser.version
        context = browser.new_context(
            viewport={"width": 1280, "height": 960}, device_scale_factor=1
        )
        context.add_init_script(OBSERVE)
        page = context.new_page()
        page.on("pageerror", lambda exc: report["browser_errors"].append(str(exc)))
        page.on(
            "console",
            lambda msg: report["browser_errors"].append(msg.text)
            if msg.type == "error"
            else None,
        )
        page.goto((ROOT / "index.html").as_uri())
        page.wait_for_function("sim.state.elapsed>0")
        verify_boot(page, output, samples, models, report)
        verify_motion(page, output, samples, models, report)
        verify_import_failures(page, samples, models, report)
        verify_phagocytosis(page, output, report)
        verify_history_after_reload(page, output, ("neutrophil",))
        context.close()

        mobile = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            is_mobile=True,
            has_touch=True,
        )
        mobile.add_init_script(OBSERVE)
        phone = mobile.new_page()
        phone.on("pageerror", lambda exc: report["browser_errors"].append(str(exc)))
        phone.on(
            "console",
            lambda msg: report["browser_errors"].append(msg.text)
            if msg.type == "error"
            else None,
        )
        close_diameter = verify_mobile_close(phone, output, samples, models, report)
        verify_mobile_overview(phone, output, report, close_diameter)
        mobile.close()
        browser.close()
    check(
        not report["browser_errors"], "browser errors: " + str(report["browser_errors"])
    )
    mark(report, "SIM02-NO-BROWSER-ERRORS")
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    sim_count = sum(c["name"].startswith("SIM02-") for c in report["checks"])
    ui_count = sum(c["name"].startswith("UI01-") for c in report["checks"])
    print(f"SIM-02: {sim_count}/{sim_count} PASS", flush=True)
    print(f"UI-01: {ui_count}/{ui_count} PASS", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.models, args.output)
