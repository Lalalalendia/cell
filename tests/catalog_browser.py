"""GAME-02: verify every real packaged specimen and class isolation in Chromium."""
import argparse
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from tests.browser_smoke import OBSERVE,evidence,check

def run(bundle,output):
    output.mkdir(parents=True,exist_ok=True)
    errors=[]
    report={"schema":1,"commit":os.environ.get("GITHUB_SHA"),"classes":{},"checks":[],"browser_errors":errors}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        report["chromium"]=browser.version
        context=browser.new_context(viewport={"width":1280,"height":1000},device_scale_factor=1)
        context.add_init_script(OBSERVE)
        page=context.new_page()
        page.on("pageerror",lambda exc:errors.append(str(exc)))
        page.on("console",lambda msg:errors.append(msg.text) if msg.type=="error" else None)
        page.goto((bundle/"index.html").resolve().as_uri())
        expect(page.locator("#catalogStatus")).to_contain_text("100 моделей")
        page.wait_for_function("activeSpecimen!==null && window.__cellDraw.count>0")
        check(page.evaluate("runtimeCatalog.count===100 && runtimeCatalog.perClass===20"),"runtime class counts")
        groups=page.evaluate("Object.fromEntries(Object.entries(runtimeCatalog.groups).map(([k,v])=>[k,v.map(({id,width,height})=>({id,width,height}))]))")
        for cell,rows in groups.items():
            page.locator("#classSelect").select_option(cell)
            first=rows[0]
            page.wait_for_function("(a)=>sim.state.cellType===a[0]&&activeSpecimen===a[1]",arg=[cell,first["id"]])
            page.evaluate("window.acceptedSim=sim")
            for row in rows:
                page.locator("#specimenSelect").select_option(row["id"])
                page.wait_for_function("(a)=>activeSpecimen===a[0] && sprite.naturalWidth===a[1] && sprite.naturalHeight===a[2] && sprite.src===runtimeCatalog.groups[sim.state.cellType].find(s=>s.id===a[0]).dataUrl && window.__cellDraw.last?.width===a[1] && window.__cellDraw.last?.height===a[2]",arg=[row["id"],row["width"],row["height"]])
                check(page.evaluate("sim===window.acceptedSim"),"appearance reset scenario")
            state=page.evaluate("({type:sim.state.cellType,behavior:sim.state.behavior,bacteria:sim.state.bacteria.length,radius:sim.state.player.r})")
            if cell=="neutrophil":
                check(state["behavior"]=="neutrophil" and state["bacteria"]==12,"neutrophil behavior")
                expect(page.locator("#engulf")).to_be_enabled()
            elif cell=="eosinophil":
                check(state["behavior"]=="eosinophil" and state["bacteria"]==0 and page.evaluate("sim.state.parasite.health===100"),"eosinophil behavior")
                expect(page.locator("#degranulate")).to_be_enabled()
                expect(page.locator("#engulf")).to_be_hidden()
                expect(page.locator("#auto")).to_be_hidden()
            else:
                check(state["behavior"]=="preview" and state["bacteria"]==0,"preview behavior leakage")
                expect(page.locator("#engulf")).to_be_hidden()
                expect(page.locator("#auto")).to_be_hidden()
                page.locator("#field").focus()
                page.keyboard.press("Space")
                check(page.evaluate("sim.state.eaten===0&&!sim.state.done"),"preview phagocytosis leakage")
            frame=evidence(page,output,cell)
            report["classes"][cell]={"loaded":len(rows),"state":state,"draw":frame["draw"]}
            print("PROOF GAME02-CLASS "+cell+" 20/20",flush=True)
        # GAME-03: actual controls and real eosinophil sprite.
        page.locator("#classSelect").select_option("eosinophil")
        page.wait_for_function("sim.state.cellType==='eosinophil' && sim.state.parasite.health===100")
        page.locator("#degranulate").click()
        page.wait_for_timeout(120)
        check(page.evaluate("sim.state.parasite.health===100&&sim.state.parasite.bursts===4"),"out-of-range burst")
        report["checks"].append("GAME03-range")
        field=page.locator("#field")
        rect=field.bounding_box()
        field.click(position={"x":rect["width"]*640/960,"y":rect["height"]*220/540})
        page.wait_for_function("sim.inContact()",timeout=15000)
        evidence(page,output,"eos-contact")
        field.focus()
        page.keyboard.press("Space")
        page.wait_for_function("sim.state.parasite.health===75")
        evidence(page,output,"eos-first-burst")
        page.keyboard.press("Space")
        page.wait_for_timeout(80)
        check(page.evaluate("sim.state.parasite.health===75 && sim.state.parasite.bursts===3"),"cooldown")
        report["checks"].append("GAME03-contact-and-cooldown")
        page.evaluate("window.eosSim=sim")
        page.locator("#specimenSelect").select_option(groups["eosinophil"][1]["id"])
        page.wait_for_function("(id)=>activeSpecimen===id",arg=groups["eosinophil"][1]["id"])
        check(page.evaluate("sim===window.eosSim&&sim.state.parasite.health===75&&sim.state.parasite.bursts===3"),"appearance preserved damage")
        report["checks"].append("GAME03-appearance-preserves-damage")
        page.locator("#degranulate").hover()
        page.mouse.down()
        try:
            page.wait_for_function("sim.state.done===true",timeout=12000)
        finally:
            page.mouse.up()
        check(page.evaluate("sim.state.parasite.health===0&&sim.state.parasite.bursts===0&&sim.state.eaten===0"),"completed four releases")
        evidence(page,output,"eos-complete")
        report["checks"].append("GAME03-complete")
        page.locator("#reset").click()
        check(page.evaluate("sim.state.parasite.health===100&&sim.state.parasite.bursts===4&&!sim.state.done&&activeSpecimen!==null"),"eosinophil reset")
        report["checks"].append("GAME03-reset")
        print("PROOF GAME03-EOS 5/5; four surface releases; no phagocytosis",flush=True)
        # Return to the scenario, confirming class-specific reset and working movement.
        page.locator("#classSelect").select_option("neutrophil")
        page.wait_for_function("sim.state.cellType==='neutrophil' && sim.state.bacteria.length===12 && sim.state.parasite===null")
        expect(page.locator("#score")).to_have_text("0 / 12")
        expect(page.locator("#degranulate")).to_be_hidden()
        page.locator("#field").focus()
        page.keyboard.down("ArrowRight")
        try:
            page.wait_for_function("sim.state.player.x>160")
        finally:
            page.keyboard.up("ArrowRight")
        report["checks"].append("return-to-neutrophil-scenario")
        page.locator("#clearSprite").click()
        expect(page.locator("#spriteStatus")).to_contain_text("Используется схема")
        check(page.evaluate("sprite===null && activeSpecimen===null"),"scheme selection")
        page.locator("#specimenSelect").select_option(groups["neutrophil"][0]["id"])
        page.wait_for_function("sprite!==null&&activeSpecimen!==null")
        report["checks"].append("schematic-to-catalog")
        for width in (320,390):
            page.set_viewport_size({"width":width,"height":844})
            page.wait_for_function("document.documentElement.scrollWidth <= window.innerWidth")
        evidence(page,output,"mobile")
        report["checks"].append("mobile-layout")
        browser.close()
    check(not errors,"browser errors: "+str(errors))
    report["total_loaded"]=sum(v["loaded"] for v in report["classes"].values())
    check(report["total_loaded"]==100,"all 100 real specimens")
    (output/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print("PROOF GAME02-ALL 100/100; 5/5 classes; zero browser errors",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(a.bundle,a.output)
