"""GAME-02: verify every real packaged specimen and class isolation in Chromium."""

import argparse
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from tests.browser_smoke import OBSERVE, evidence, check
from tests.lesson_browser import verify_history_after_reload, verify_lesson
from tools.catalog_profile import CATALOG_COUNT, PER_CLASS


def move(page, x, y):
    field = page.locator("#field")
    rect = field.bounding_box()
    field.click(position={"x": rect["width"] * x / 960, "y": rect["height"] * y / 540})


def space(page):
    page.locator("#field").focus()
    page.keyboard.press("Space")


def verify_profile(page, cell, state):
    if cell == "neutrophil":
        check(
            state["behavior"] == "neutrophil" and state["bacteria"] == 12,
            "neutrophil behavior",
        )
        expect(page.locator("#engulf")).to_be_enabled()
    elif cell == "eosinophil":
        check(
            state["behavior"] == "eosinophil"
            and state["bacteria"] == 0
            and page.evaluate("sim.state.parasite.health===100"),
            "eosinophil behavior",
        )
        expect(page.locator("#degranulate")).to_be_enabled()
        expect(page.locator("#engulf")).to_be_hidden()
        expect(page.locator("#auto")).to_be_hidden()
    elif cell == "basophil":
        check(
            state["behavior"] == "basophil"
            and state["bacteria"] == 0
            and page.evaluate(
                "sim.state.inflammation.released===false && sim.state.parasite===null"
            ),
            "basophil behavior",
        )
        expect(page.locator("#histamine")).to_be_enabled()
        expect(page.locator("#degranulate")).to_be_hidden()
        expect(page.locator("#engulf")).to_be_hidden()
        expect(page.locator("#auto")).to_be_hidden()
    elif cell == "monocyte":
        check(
            state["behavior"] == "monocyte"
            and state["bacteria"] == 0
            and page.evaluate(
                "sim.state.migration.stage==='blood' && sim.state.inflammation===null && sim.state.parasite===null"
            ),
            "monocyte behavior",
        )
        expect(page.locator("#monoAction")).to_be_enabled()
        expect(page.locator("#engulf")).to_be_hidden()
        expect(page.locator("#histamine")).to_be_hidden()
        expect(page.locator("#degranulate")).to_be_hidden()
    elif cell == "lymphocyte":
        check(
            state["behavior"] == "lymphocyte"
            and state["bacteria"] == 0
            and page.evaluate(
                "sim.state.lymph.role==='b' && sim.state.lymph.stage==='activation'"
            ),
            "lymphocyte role",
        )
        expect(page.locator("#lymphRole")).to_be_visible()
        expect(page.locator("#lymphNote")).to_contain_text("подтип не установлен")
        expect(page.locator("#lymphAction")).to_be_enabled()
        expect(page.locator("#monoAction")).to_be_hidden()
        expect(page.locator("#histamine")).to_be_hidden()
        expect(page.locator("#degranulate")).to_be_hidden()
        expect(page.locator("#engulf")).to_be_hidden()
    else:
        expect(page.locator("#monoAction")).to_be_hidden()
        expect(page.locator("#histamine")).to_be_hidden()
        check(
            state["behavior"] == "preview" and state["bacteria"] == 0,
            "preview behavior leakage",
        )
        expect(page.locator("#engulf")).to_be_hidden()
        expect(page.locator("#auto")).to_be_hidden()
        page.locator("#field").focus()
        page.keyboard.press("Space")
        check(
            page.evaluate("sim.state.eaten===0&&!sim.state.done"),
            "preview phagocytosis leakage",
        )


MODEL_REQUESTS = """
(() => {
  window.__modelRequests = [];
  const original = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
  Object.defineProperty(HTMLImageElement.prototype, 'src', {
    ...original,
    set(value) {
      if (String(value).includes('/assets/models/')) window.__modelRequests.push(String(value));
      original.set.call(this, value);
    }
  });
})();
"""


def verify_lazy_start(page, report):
    page.wait_for_function("activeSpecimen!==null && window.__cellDraw.count>0")
    count = page.evaluate("new Set(window.__modelRequests).size")
    check(count == 1, "only selected starter texture loaded")
    check(
        page.evaluate(
            "count=>runtimeCatalog.count===count && Object.values(runtimeCatalog.groups).flat().every(s=>!('dataUrl' in s) && s.spritePath.endsWith('.png'))",
            CATALOG_COUNT,
        ),
        "metadata-only manifest",
    )
    report["model_urls_at_boot"] = count
    print(
        f"PROOF DATA03-LAZY 1/{CATALOG_COUNT} starter images; metadata only", flush=True
    )


def verify_catalog(page, output, report):
    expect(page.locator("#catalogStatus")).to_contain_text(f"{CATALOG_COUNT} моделей")
    page.wait_for_function("activeSpecimen!==null && window.__cellDraw.count>0")
    check(
        page.evaluate(
            "([count,per])=>runtimeCatalog.count===count && runtimeCatalog.perClass===per",
            [CATALOG_COUNT, PER_CLASS],
        ),
        "runtime class counts",
    )
    groups = page.evaluate(
        "Object.fromEntries(Object.entries(runtimeCatalog.groups).map(([k,v])=>[k,v.map(({id,width,height})=>({id,width,height}))]))"
    )
    for cell, rows in groups.items():
        page.locator("#classSelect").select_option(cell)
        first = rows[0]
        page.wait_for_function(
            "(a)=>sim.state.cellType===a[0]&&activeSpecimen===a[1]",
            arg=[cell, first["id"]],
        )
        page.evaluate("window.acceptedSim=sim")
        for row in rows:
            page.locator("#specimenSelect").select_option(row["id"])
            page.wait_for_function(
                "(a)=>activeSpecimen===a[0] && sprite.naturalWidth===a[1] && sprite.naturalHeight===a[2] && sprite.src===new URL(runtimeCatalog.groups[sim.state.cellType].find(s=>s.id===a[0]).spritePath,document.baseURI).href && window.__cellDraw.last?.width===a[1] && window.__cellDraw.last?.height===a[2]",
                arg=[row["id"], row["width"], row["height"]],
            )
            check(
                page.evaluate("sim===window.acceptedSim"), "appearance reset scenario"
            )
        state = page.evaluate(
            "({type:sim.state.cellType,behavior:sim.state.behavior,bacteria:sim.state.bacteria.length,radius:sim.state.player.r})"
        )
        verify_profile(page, cell, state)
        frame = evidence(page, output, cell)
        report["classes"][cell] = {
            "loaded": len(rows),
            "state": state,
            "draw": frame["draw"],
        }
        print(f"PROOF GAME02-CLASS {cell} {PER_CLASS}/{PER_CLASS}", flush=True)
    return groups


def verify_eosinophil(page, output, groups, report):
    # GAME-03: actual controls and real eosinophil sprite.
    page.locator("#classSelect").select_option("eosinophil")
    page.wait_for_function(
        "sim.state.cellType==='eosinophil' && sim.state.parasite.health===100"
    )
    page.locator("#degranulate").click()
    page.wait_for_timeout(120)
    check(
        page.evaluate("sim.state.parasite.health===100&&sim.state.parasite.bursts===4"),
        "out-of-range burst",
    )
    report["checks"].append("GAME03-range")
    field = page.locator("#field")
    rect = field.bounding_box()
    field.click(
        position={"x": rect["width"] * 640 / 960, "y": rect["height"] * 220 / 540}
    )
    page.wait_for_function("sim.inContact()", timeout=15000)
    evidence(page, output, "eos-contact")
    field.focus()
    page.keyboard.press("Space")
    page.wait_for_function("sim.state.parasite.health===75")
    evidence(page, output, "eos-first-burst")
    page.keyboard.press("Space")
    page.wait_for_timeout(80)
    check(
        page.evaluate(
            "sim.state.parasite.health===75 && sim.state.parasite.bursts===3"
        ),
        "cooldown",
    )
    report["checks"].append("GAME03-contact-and-cooldown")
    page.evaluate("window.eosSim=sim")
    page.locator("#specimenSelect").select_option(groups["eosinophil"][1]["id"])
    page.wait_for_function(
        "(id)=>activeSpecimen===id", arg=groups["eosinophil"][1]["id"]
    )
    check(
        page.evaluate(
            "sim===window.eosSim&&sim.state.parasite.health===75&&sim.state.parasite.bursts===3"
        ),
        "appearance preserved damage",
    )
    report["checks"].append("GAME03-appearance-preserves-damage")
    page.locator("#degranulate").hover()
    page.mouse.down()
    try:
        page.wait_for_function("sim.state.done===true", timeout=12000)
    finally:
        page.mouse.up()
    check(
        page.evaluate(
            "sim.state.parasite.health===0&&sim.state.parasite.bursts===0&&sim.state.eaten===0"
        ),
        "completed four releases",
    )
    evidence(page, output, "eos-complete")
    verify_lesson(page, output, "eosinophil")
    report["checks"].append("GAME03-complete")
    page.locator("#reset").click()
    check(
        page.evaluate(
            "sim.state.parasite.health===100&&sim.state.parasite.bursts===4&&!sim.state.done&&activeSpecimen!==null"
        ),
        "eosinophil reset",
    )
    report["checks"].append("GAME03-reset")
    print("PROOF GAME03-EOS 5/5; four surface releases; no phagocytosis", flush=True)


def verify_basophil(page, output, groups, report):
    # GAME-04: sensitized basophil; observe additional tracer passage.
    page.locator("#classSelect").select_option("basophil")
    page.wait_for_function(
        "sim.state.cellType==='basophil' && sim.state.inflammation.released===false"
    )
    expect(page.locator("#histamine")).to_be_enabled()
    page.locator("#histamine").click()
    page.wait_for_timeout(120)
    check(
        page.evaluate(
            "!sim.state.inflammation.released && sim.state.inflammation.escaped===0"
        ),
        "out-of-range release",
    )
    report["checks"].append("GAME04-range")
    field = page.locator("#field")
    rect = field.bounding_box()
    field.click(
        position={"x": rect["width"] * 600 / 960, "y": rect["height"] * 270 / 540}
    )
    page.wait_for_function("sim.canReleaseHistamine()", timeout=15000)
    evidence(page, output, "baso-before")
    check(
        page.evaluate(
            "!sim.state.inflammation.released && sim.state.inflammation.escaped===0"
        ),
        "baseline near allergen",
    )
    report["checks"].append("GAME04-baseline")
    field.focus()
    page.keyboard.press("Space")
    page.wait_for_function("sim.state.inflammation.released===true")
    expect(page.locator("#histamine")).to_be_disabled()
    page.evaluate(
        "window.basoSim=sim;window.basoInf=sim.state.inflammation;window.basoOrigin=sim.state.inflammation.origin"
    )
    page.keyboard.press("Space")
    page.locator("#specimenSelect").select_option(groups["basophil"][1]["id"])
    page.wait_for_function("(id)=>activeSpecimen===id", arg=groups["basophil"][1]["id"])
    check(
        page.evaluate(
            "sim===window.basoSim&&sim.state.inflammation===window.basoInf&&sim.state.inflammation.origin===window.basoOrigin"
        ),
        "one release and appearance preserves observation",
    )
    report["checks"].append("GAME04-one-release-and-appearance")
    page.wait_for_function("sim.state.done===true", timeout=10000)
    check(
        page.evaluate(
            "sim.state.inflammation.escaped===8 && sim.state.eaten===0 && sim.state.bacteria.length===0"
        ),
        "all eight additional tracers",
    )
    evidence(page, output, "baso-after")
    verify_lesson(page, output, "basophil")
    report["checks"].append("GAME04-observation")
    page.locator("#reset").click()
    check(
        page.evaluate(
            "!sim.state.done && !sim.state.inflammation.released && sim.state.inflammation.escaped===0 && activeSpecimen!==null"
        ),
        "basophil reset",
    )
    expect(page.locator("#histamine")).to_be_enabled()
    report["checks"].append("GAME04-reset")
    print(
        "PROOF GAME04-BASO 5/5; single activation; eight additional tracers; no phagocytosis",
        flush=True,
    )


def verify_monocyte_migration(page, output, report):
    # GAME-05: migration, differentiation and schematic macrophage cleanup.
    page.locator("#classSelect").select_option("monocyte")
    page.wait_for_function(
        "sim.state.cellType==='monocyte' && sim.state.migration.stage==='blood'"
    )
    page.locator("#monoAction").click()
    page.wait_for_timeout(120)
    check(
        page.evaluate(
            "sim.state.migration.stage==='blood' && sim.state.migration.cleared===0"
        ),
        "remote migration denied",
    )
    report["checks"].append("GAME05-range")
    move(page, 520, 300)
    page.wait_for_function("sim.canMonoAction()", timeout=15000)
    evidence(page, output, "mono-vessel")
    space(page)
    page.wait_for_function("sim.state.migration.stage==='crossing'")
    page.wait_for_function("sim.state.migration.stage==='tissue'", timeout=5000)
    check(
        page.evaluate("sim.state.player.y>300 && sim.state.player.r===37"),
        "diapedesis completion",
    )
    evidence(page, output, "mono-tissue")
    report["checks"].append("GAME05-diapedesis")
    page.locator("#monoAction").click()
    page.wait_for_timeout(120)
    check(
        page.evaluate("sim.state.migration.stage==='tissue'"),
        "remote differentiation denied",
    )
    move(page, 685, 425)
    page.wait_for_function("sim.canMonoAction()", timeout=10000)
    space(page)
    page.wait_for_function("sim.state.migration.stage==='differentiating'")
    page.wait_for_function("sim.state.migration.stage==='macrophage'", timeout=6000)
    expect(page.locator("#activeClass")).to_have_text("Макрофаг (схема)")
    expect(page.locator("#monoModelNote")).to_be_visible()
    check(
        page.evaluate("sim.state.player.r===44 && sim.state.migration.cleared===0"),
        "differentiation state",
    )
    count = page.evaluate("window.__cellDraw.count")
    page.wait_for_timeout(150)
    check(
        page.evaluate("window.__cellDraw.count") == count,
        "source monocyte sprite must not render as macrophage",
    )
    evidence(page, output, "mono-macrophage")
    report["checks"].append("GAME05-differentiation")


def verify_macrophage_cleanup(page, output, groups, report):
    page.evaluate("window.monoSim=sim")
    move(page, 755, 410)
    page.wait_for_function("sim.canMonoAction()", timeout=8000)
    space(page)
    page.wait_for_function("sim.state.migration.cleared===1")
    page.locator("#specimenSelect").select_option(groups["monocyte"][1]["id"])
    page.wait_for_function("(id)=>activeSpecimen===id", arg=groups["monocyte"][1]["id"])
    check(
        page.evaluate(
            "sim===window.monoSim && sim.state.migration.stage==='macrophage' && sim.state.migration.cleared===1"
        ),
        "appearance preserves cleanup",
    )
    report["checks"].append("GAME05-appearance")
    for i, (x, y) in enumerate([(835, 465), (900, 375)], 2):
        move(page, x, y)
        page.wait_for_function("sim.canMonoAction()", timeout=8000)
        space(page)
        page.wait_for_function("(n)=>sim.state.migration.cleared===n", arg=i)
    check(
        page.evaluate(
            "sim.state.done && sim.state.migration.debris.length===0 && sim.state.eaten===0"
        ),
        "cleanup complete",
    )
    evidence(page, output, "mono-complete")
    verify_lesson(page, output, "monocyte")
    report["checks"].append("GAME05-cleanup")
    page.locator("#reset").click()
    check(
        page.evaluate(
            "!sim.state.done && sim.state.migration.stage==='blood' && sim.state.migration.debris.length===3 && sim.state.player.r===37"
        ),
        "monocyte reset",
    )
    expect(page.locator("#activeClass")).to_have_text("Моноцит")
    expect(page.locator("#monoModelNote")).to_be_hidden()
    report["checks"].append("GAME05-reset")
    print(
        "PROOF GAME05-MONO 6/6; diapedesis, differentiation, three remnants; schematic macrophage",
        flush=True,
    )


def verify_b_cell(page, output, report):
    # GAME-06: generic lymphocyte images, three explicit educational roles.
    page.locator("#classSelect").select_option("lymphocyte")
    page.wait_for_function(
        "sim.state.cellType==='lymphocyte' && sim.state.lymph.role==='b'"
    )
    expect(page.locator("#lymphNote")).to_contain_text("подтип не установлен")
    page.locator("#lymphAction").click()
    page.wait_for_timeout(120)
    check(
        page.evaluate("sim.state.lymph.stage==='activation'"),
        "remote B activation blocked",
    )
    move(page, 380, 270)
    page.wait_for_function("sim.canLymphAction()", timeout=12000)
    evidence(page, output, "lymph-b-activation")
    space(page)
    page.wait_for_function("sim.state.lymph.stage==='differentiating'")
    page.wait_for_function("sim.state.lymph.stage==='plasma'", timeout=6000)
    expect(page.locator("#activeClass")).to_have_text("Плазматическая клетка (схема)")
    count = page.evaluate("window.__cellDraw.count")
    page.wait_for_timeout(150)
    check(
        page.evaluate("window.__cellDraw.count") == count,
        "generic lymphocyte image must not render as plasma cell",
    )
    report["checks"].append("GAME06-B-differentiation")
    space(page)
    page.wait_for_function("sim.state.done===true", timeout=6000)
    check(
        page.evaluate(
            "sim.state.lymph.bound===2 && sim.state.lymph.antigens.length===3 && !sim.state.lymph.antigens.find(a=>a.kind==='B').bound && sim.state.eaten===0"
        ),
        "selective binding, not destruction",
    )
    evidence(page, output, "lymph-b-bound")
    verify_lesson(page, output, "b")
    report["checks"].append("GAME06-B-selectivity")


def verify_cd8(page, output, report):
    page.locator("#lymphRole").select_option("cd8")
    page.wait_for_function("sim.state.lymph.role==='cd8' && !sim.state.done")
    # Use the nearest side of each target rather than attempting to cross its circle.
    move(page, 395, 390)
    page.wait_for_function("sim.nearLymphTarget()?.id==='low-only'", timeout=12000)
    space(page)
    page.wait_for_function("sim.state.lymph.feedback.includes('Клетка сохранена')")
    check(
        page.evaluate(
            "!sim.state.lymph.targets.find(d=>d.id==='low-only').apoptotic && !sim.state.done"
        ),
        "CD8 wrong target",
    )
    move(page, 395, 150)
    page.wait_for_function("sim.nearLymphTarget()?.id==='match'", timeout=12000)
    space(page)
    page.wait_for_function("sim.state.done && sim.state.lymph.recognized===1")
    check(
        page.evaluate(
            "sim.state.lymph.targets.find(d=>d.id==='match').apoptotic && sim.state.lymph.targets.filter(d=>d.apoptotic).length===1"
        ),
        "CD8 selective response",
    )
    evidence(page, output, "lymph-cd8-complete")
    verify_lesson(page, output, "cd8")
    report["checks"].append("GAME06-CD8-specificity")


def verify_nk(page, output, report):
    page.locator("#lymphRole").select_option("nk")
    page.wait_for_function(
        "sim.state.lymph.role==='nk' && !sim.state.done && sim.state.lymph.targets.every(d=>!d.apoptotic)"
    )
    move(page, 395, 390)
    page.wait_for_function("sim.nearLymphTarget()?.id==='low-only'", timeout=12000)
    space(page)
    page.wait_for_function("sim.state.lymph.feedback.includes('Клетка сохранена')")
    check(
        page.evaluate(
            "!sim.state.lymph.targets.find(d=>d.id==='low-only').apoptotic && !sim.state.done"
        ),
        "NK low MHC alone insufficient",
    )
    # Route along the open bottom edge to avoid intersecting other target circles.
    move(page, 395, 485)
    page.wait_for_function("sim.state.player.y>470", timeout=8000)
    move(page, 760, 485)
    page.wait_for_function("sim.state.player.x>745", timeout=10000)
    move(page, 760, 455)
    page.wait_for_function("sim.nearLymphTarget()?.id==='low-stress'", timeout=8000)
    space(page)
    page.wait_for_function("sim.state.done && sim.state.lymph.recognized===1")
    check(
        page.evaluate(
            "sim.state.lymph.targets.find(d=>d.id==='low-stress').apoptotic && sim.state.lymph.targets.filter(d=>d.apoptotic).length===1"
        ),
        "NK selective response",
    )
    evidence(page, output, "lymph-nk-complete")
    verify_lesson(page, output, "nk")
    report["checks"].append("GAME06-NK-signals")


def verify_lymphocyte_reset(page, groups, report):
    page.evaluate("window.lySim=sim")
    page.locator("#specimenSelect").select_option(groups["lymphocyte"][1]["id"])
    page.wait_for_function(
        "(id)=>activeSpecimen===id", arg=groups["lymphocyte"][1]["id"]
    )
    check(
        page.evaluate(
            "sim===window.lySim && sim.state.lymph.role==='nk' && sim.state.done"
        ),
        "appearance preserves role and progress",
    )
    expect(page.locator("#lessonPrompt")).to_have_text("Результат: 1 / 2")
    report["checks"].append("GAME06-appearance")
    page.locator("#reset").click()
    check(
        page.evaluate(
            "!sim.state.done && sim.state.lymph.role==='nk' && sim.state.lymph.targets.every(d=>!d.apoptotic)"
        ),
        "restart retains role and resets targets",
    )
    expect(page.locator("#lesson")).to_be_hidden()
    report["checks"].append("GAME06-reset")
    print(
        "PROOF GAME06-LYMPH 6/6; B, CD8, NK; generic image not subtype; selective targets",
        flush=True,
    )


def verify_return(page, groups, report):
    # Return to the scenario, confirming class-specific reset and working movement.
    page.locator("#classSelect").select_option("neutrophil")
    page.wait_for_function(
        "sim.state.cellType==='neutrophil' && sim.state.bacteria.length===12 && sim.state.parasite===null && sim.state.inflammation===null && sim.state.migration===null && sim.state.lymph===null"
    )
    expect(page.locator("#score")).to_have_text("0 / 12")
    expect(page.locator("#degranulate")).to_be_hidden()
    expect(page.locator("#histamine")).to_be_hidden()
    expect(page.locator("#lymphRolePanel")).to_be_hidden()
    expect(page.locator("#lymphAction")).to_be_hidden()
    page.locator("#field").focus()
    page.keyboard.down("ArrowRight")
    try:
        page.wait_for_function("sim.state.player.x>160")
    finally:
        page.keyboard.up("ArrowRight")
    report["checks"].append("return-to-neutrophil-scenario")
    page.locator("#clearSprite").click()
    expect(page.locator("#spriteStatus")).to_contain_text("Используется схема")
    check(page.evaluate("sprite===null && activeSpecimen===null"), "scheme selection")
    page.locator("#specimenSelect").select_option(groups["neutrophil"][0]["id"])
    page.wait_for_function("sprite!==null&&activeSpecimen!==null")
    report["checks"].append("schematic-to-catalog")


def verify_catalog_camera(page, output, report):
    page.evaluate("window.uiSim=sim")
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 844})
        page.wait_for_function(
            "document.documentElement.scrollWidth <= window.innerWidth && viewCamera.close && canvas.width===540"
        )
    evidence(page, output, "mobile")
    report["checks"].append("mobile-layout")
    before = page.evaluate("activeSpecimen")
    page.locator("#cameraMode").select_option("overview")
    page.wait_for_function("!viewCamera.close && canvas.width===960")
    evidence(page, output, "mobile-overview")
    page.locator("#cameraMode").select_option("close")
    page.wait_for_function("viewCamera.close && canvas.width===540")
    check(
        page.evaluate("sim===window.uiSim && activeSpecimen!==null")
        and page.evaluate("activeSpecimen") == before,
        "zoom must not reset game or appearance",
    )
    check(
        page.evaluate(
            "(() => {const p=CellCamera.worldToScreen(viewCamera,sim.state.player.x,sim.state.player.y);return p.x>=0&&p.x<=canvas.width&&p.y>=0&&p.y<=canvas.height})()"
        ),
        "player visible",
    )
    evidence(page, output, "mobile-close")
    report["checks"].append("UI01-catalog-camera-state")
    page.locator("#classSelect").select_option("lymphocyte")
    page.wait_for_function("sim.state.cellType==='lymphocyte' && viewCamera.close")
    page.locator("#lymphRole").select_option("nk")
    page.wait_for_function("sim.state.lymph.role==='nk' && viewCamera.close")
    expect(page.locator("#lymphNote")).to_be_visible()
    expect(page.locator("#lymphAction")).to_be_visible()
    page.wait_for_function("document.documentElement.scrollWidth<=window.innerWidth")
    evidence(page, output, "mobile-nk")
    report["checks"].append("UI01-mobile-role")
    print(
        "PROOF UI01-CATALOG 2/2; zoom preserves appearance/state; subtype notice visible",
        flush=True,
    )


def verify_offscreen_guidance(page, output, report):
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#cameraMode").select_option("close")
    view = page.locator("#viewInfo")
    for cell, role, label in (
        ("neutrophil", None, "бактерия"),
        ("basophil", None, "аллерген"),
        ("monocyte", None, "участок эндотелия"),
        ("lymphocyte", "b", "зона активации"),
        ("lymphocyte", "cd8", "клетки для проверки"),
        ("lymphocyte", "nk", "клетки для проверки"),
        ("eosinophil", None, "гельминт"),
    ):
        page.locator("#classSelect").select_option(cell)
        page.wait_for_function("(cell)=>sim.state.cellType===cell", arg=cell)
        if role:
            page.locator("#lymphRole").select_option(role)
            page.wait_for_function("(role)=>sim.state.lymph.role===role", arg=role)
        page.locator("#reset").click()
        expect(view).to_have_attribute("data-guide", label)
        expect(view).to_contain_text("За экраном:")
    evidence(page, output, "ui02-eosinophil-offscreen")
    page.locator("#field").focus()
    page.keyboard.down("ArrowRight")
    try:
        expect(view).to_have_attribute("data-guide", "", timeout=12000)
    finally:
        page.keyboard.up("ArrowRight")
    check(
        page.evaluate("sim.state.player.x>300 && sim.state.parasite.health===100"),
        "approach does not apply action",
    )
    evidence(page, output, "ui02-eosinophil-visible")
    page.locator("#reset").click()
    expect(view).to_have_attribute("data-guide", "гельминт")
    page.locator("#cameraMode").select_option("overview")
    expect(view).to_have_attribute("data-guide", "")
    report["checks"].append("UI02-offscreen-seven-roles")
    report["checks"].append("UI02-arrival-overview")
    print(
        "PROOF UI02-GUIDE 7/7 roles; arrival and overview remove arrow; no action triggered",
        flush=True,
    )


def mobile_action_metrics(page, action):
    button = page.locator("#" + action)
    expect(button).to_be_visible()
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_function("window.scrollY === 0")
    result = button.evaluate(
        """(button)=>{
          const a=button.getBoundingClientRect(), f=document.querySelector('#field').getBoundingClientRect();
          return {field_width:f.width,field_height:f.height,field_top:f.top,field_bottom:f.bottom,
            action_top:a.top,action_bottom:a.bottom,action_height:a.height,
            initially_visible:a.top>=0&&a.bottom<=innerHeight,
            page_height:document.documentElement.scrollHeight};
        }"""
    )
    assert result["action_height"] >= 44, result
    assert result["field_top"] >= 0, result
    assert result["action_top"] >= result["field_bottom"] - 0.1, result
    assert result["field_width"] >= page.viewport_size["width"] - 21, result
    assert result["initially_visible"], result
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    return result


def verify_mobile_action_layout(page, output, report):
    cases = (
        ("neutrophil", None, "engulf"),
        ("eosinophil", None, "degranulate"),
        ("basophil", None, "histamine"),
        ("monocyte", None, "monoAction"),
        ("lymphocyte", "b", "lymphAction"),
        ("lymphocyte", "cd8", "lymphAction"),
        ("lymphocyte", "nk", "lymphAction"),
    )
    results = []
    for width in (320, 390):
        page.set_viewport_size({"width": width, "height": 760})
        for cell, role, action in cases:
            page.locator("#classSelect").select_option(cell)
            page.wait_for_function("(c)=>sim.state.cellType===c", arg=cell)
            if role:
                page.locator("#lymphRole").select_option(role)
                page.wait_for_function("(r)=>sim.state.lymph.role===r", arg=role)
            for mode in ("overview", "close"):
                page.locator("#cameraMode").select_option(mode)
                page.wait_for_function(
                    "(close)=>viewCamera.close===close", arg=mode == "close"
                )
                page.locator("#reset").click()
                result = mobile_action_metrics(page, action)
                ratio = 600 / 540 if mode == "close" else 540 / 960
                assert abs(result["field_height"] - result["field_width"] * ratio) <= 1
                result.update(width=width, role=role or cell, camera=mode)
                results.append(result)
                if mode == "close":
                    name = f"ui07-{width}-{role or cell}.png"
                    page.screenshot(path=str(output / name), full_page=False)
    assert len(results) == 28
    report["mobile_action_layout"] = results
    visible = sum(r["initially_visible"] for r in results)
    assert visible == 28
    print(
        f"PROOF UI07-MOBILE {visible}/28 initially visible; full field; no overlap",
        flush=True,
    )


def run(bundle, output):
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    report = {
        "schema": 1,
        "commit": os.environ.get("GITHUB_SHA"),
        "classes": {},
        "checks": [],
        "browser_errors": errors,
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        report["chromium"] = browser.version
        context = browser.new_context(
            viewport={"width": 1280, "height": 1000}, device_scale_factor=1
        )
        context.add_init_script(OBSERVE)
        context.add_init_script(MODEL_REQUESTS)
        page = context.new_page()
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on(
            "console",
            lambda msg: errors.append(msg.text) if msg.type == "error" else None,
        )
        page.goto((bundle / "index.html").resolve().as_uri())
        verify_lazy_start(page, report)
        groups = verify_catalog(page, output, report)
        report["unique_model_urls"] = page.evaluate(
            "new Set(window.__modelRequests).size"
        )
        check(
            report["unique_model_urls"] == CATALOG_COUNT,
            "all distinct local model URLs",
        )
        print(
            f"PROOF DATA03-PNG {CATALOG_COUNT}/{CATALOG_COUNT} distinct local URLs",
            flush=True,
        )
        verify_eosinophil(page, output, groups, report)
        verify_basophil(page, output, groups, report)
        verify_monocyte_migration(page, output, report)
        verify_macrophage_cleanup(page, output, groups, report)
        verify_b_cell(page, output, report)
        verify_cd8(page, output, report)
        verify_nk(page, output, report)
        verify_lymphocyte_reset(page, groups, report)
        verify_return(page, groups, report)
        verify_catalog_camera(page, output, report)
        verify_offscreen_guidance(page, output, report)
        verify_mobile_action_layout(page, output, report)
        verify_history_after_reload(
            page, output, ("eosinophil", "basophil", "monocyte", "b", "cd8", "nk")
        )
        browser.close()
    check(not errors, "browser errors: " + str(errors))
    report["total_loaded"] = sum(v["loaded"] for v in report["classes"].values())
    check(report["total_loaded"] == CATALOG_COUNT, "all real specimens")
    (output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"PROOF GAME02-ALL {CATALOG_COUNT}/{CATALOG_COUNT}; 5/5 classes; zero browser errors",
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    run(a.bundle, a.output)
