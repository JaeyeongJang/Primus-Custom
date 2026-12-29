"""Graph acquisition and UI checks, using the standalone in-memory simulator."""
import argparse
import json
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from dashboard_preview import HTML, URL


def exercise(pw, engine, out):
    runtime = getattr(pw, engine)
    binary = shutil.which("chromium") if engine == "chromium" else runtime.executable_path
    browser = runtime.launch(executable_path=binary)
    desktop = dict(width=1420, height=1310)
    page = browser.new_page(viewport=desktop, locale="ko-KR", timezone_id="Asia/Seoul")
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: requests.append(req.url))
    page.set_default_timeout(15000)
    page.route("**/*", lambda route: route.fulfill(
        body=HTML, content_type="text/html;charset=utf-8") if route.request.url == URL else route.abort())

    def shot(label, selector=None):
        if out:
            target = page.locator(selector) if selector else page
            target.screenshot(path=out / (engine + "-" + label + ".png"))

    def wait(expr):
        page.wait_for_function("() => Boolean(" + expr + ")")

    def check_width():
        bad = page.evaluate("""() => [...document.querySelectorAll(
            '.traceLegend button,.traceTools,.scrubber,.piKeys,.shotKeys,.traceContent,dialog[open],body'
        )].filter(el => el.clientWidth && el.scrollWidth>el.clientWidth+1)
          .map(el=>[el.className,el.clientWidth,el.scrollWidth,el.innerText.slice(0,40)])""")
        assert not bad, (engine, page.viewport_size, bad)

    def tab(key):
        page.click("nav [data-tab=" + key + "]")

    def tool(key):
        live.locator("[data-tool=" + key + "]").click()

    def scrub(t):
        live.locator(".scrubber input").evaluate("""(el,t)=>{
            el.value=t;el.dispatchEvent(new Event('input',{bubbles:true}))
        }""", t)

    live = page.locator("#liveTraces")
    saved = page.locator("#savedTraces")
    pick = live.locator("[data-compare]")
    try:
        page.goto(URL)
        wait("connected && info && profiles && br && result")
        page.evaluate("async()=>{await document.fonts.ready}")
        expect(page.locator("#temperaturePlot [data-line]")).to_have_count(3)
        assert page.evaluate("""() => ['pressure','flow','weight','boiler','steam'].every(key=>{
            const el=sel=>document.querySelector('#liveTraces '+sel)
            const color=getComputedStyle(el('[data-line='+key+']')).stroke
            return getComputedStyle(el('[data-axis='+key+'] text')).fill===color&&
                   getComputedStyle(el('[data-trace='+key+'] b')).color===color
        })""")
        # The preference does not issue a tare. Time-only and immediate
        # hand/paddle starts never depend on a request from this web page.
        assert page.evaluate("live.sw===126.4 && live.tare_start===1 && !run")
        page.click("#autoTare")
        wait("!sending && live.tare_start===0 && info.tare_start===0")
        assert page.evaluate("live.sw===126.4 && !info.tare_ms && !run")
        page.click("#autoTare")
        wait("!sending && live.tare_start===1 && info.tare_start===1")
        page.click("#demoCup")
        wait("live.sw===0")
        page.click("#demoCup")
        wait("live.sw===126.4")
        shot("empty-cup",".scaleBox")
        # Cancelling during the wait must not create a short phantom shot.
        page.click("#demoShot")
        wait("live.zero_wait")
        page.click("#demoShot")
        wait("!live.zero_wait && live.scr===1")
        assert page.evaluate("!run && history.length===5")
        assert page.evaluate("""() => {
            const diag={mode:'brew',points:[]}
            const data={id:34,from:0,total:1,brew:1,ok:1,rows:[[100,5,-1,4000,8,720,2700,210,3900,3500,2600,3600,0,1]]}
            captureDrive(diag,{...data,id:33,running:0})
            if(diag.driveId)return false
            captureDrive(diag,data);captureDrive(diag,data)
            const res=exportShot(diag)
            if(res.driveColumns.length!==14||diag.drive.length!==1||driveQuery(diag)!=='&drive=34&di=1'||
               diag.drive[0].join()!=='100,brew,,4,8,720,2.7,210,3.9,3.5,2.6,3.6,0,1')return false
            captureDrive(diag,{...data,id:35})
            if(!diag.drivePartial||diag.drive.length!==1)return false
            const original=run
            try{
                run={mode:'espresso',points:[],temps:[]}
                const batch={from:0,n:1,p:[140],w:[290],f:[0],sp:[600],spk:[1]}
                if(!append({...batch,smart:[[34,90,4]]}))return false
                captureEspresso(run,{link_ok:1,hist_n:1,sw:2.9},true)
                const {record,columns}=exportShot(run)
                if(record.name!=='스마트 추출'||columns.slice(7).join()!=='pump_cmd_pct,pressure_cap_bar,smart_stage'||
                   record.points[0].slice(6).join()!=='2.9,34,9,low_flow_hold')return false
                run={mode:'espresso',points:[],temps:[]}
                return append(batch)&&!run.smart&&exportShot(run).columns.length===7
            }finally{run=original}
        }""")
        expect(live.locator('svg [data-time="6"]')).to_have_count(2)
        assert page.evaluate("""() => {
            const r={mode:'espresso',temps:[],points:[[0],[.1],[.2],[.3]]}
            const l={hist_n:3,pi_n:3,link_ok:1,t_gp:91,t_hw:93,t_st:null,sw:2}
            captureEspresso(r,l,true);captureEspresso(r,l,true)
            if(r.temps.length!==1||r.temps[0][3]!==null||infusionEnd(r)!==null)return false
            captureEspresso(r,l,false)
            if(infusionEnd(r)!==null)return false
            captureEspresso(r,{...l,link_ok:0,hist_n:4},true)
            if(r.temps.length!==1||infusionEnd(r)!==.3||r.points[2][6]!==2)return false
            const old={mode:'espresso',points:r.points,temps:[]}
            captureEspresso(old,{hist_n:2,phase:1},true)
            captureEspresso(old,{hist_n:3,phase:2},true)
            if(infusionEnd(old)!==null)return false
            captureEspresso(old,{hist_n:4,phase:3},true)
            return old.piApprox&&Math.abs(infusionEnd(old)-.3)<.00001&&
             infusionEnd({flags:[128,129,1],points:r.points})===.2&&
             infusionEnd({flags:[128,129],points:r.points})===null&&
             infusionEnd({mode:'brew',piEnd:3})===null&&
             infusionEnd({mode:'espresso',points:r.points})===null
        }""")
        pick.select_option("0")
        expect(page.locator("#temperaturePlot [data-line]")).to_have_count(6)
        expect(live.locator('svg [data-time="4"]')).to_have_count(2)
        expect(live.locator('[data-line=pressure][data-ref="1"]')).to_have_attribute("stroke-dasharray","6 4")
        live.locator("[data-trace=flow]").click()
        expect(live.locator("[data-line=flow]")).to_have_count(0)
        expect(live.locator("[data-axis=flow]")).to_have_count(0)
        live.locator("[data-trace=flow]").click()
        live.locator("[data-trace=steam]").click()
        expect(live.locator("[data-line=steam]")).to_have_count(0)
        live.locator("[data-trace=boiler]").click()
        expect(live.locator("[data-axis=group]")).to_have_count(5)
        tool("all")
        live.locator('button[data-edge="6"]').click()
        expect(live.locator(".tracePin:visible")).to_have_count(2)
        expect(live.locator(".scrubber output")).to_have_text("6.0초")
        page.locator("#plot").click(position=dict(x=258,y=82))
        page.locator("#plot").press("ArrowRight")
        assert page.locator("#plot").get_attribute("aria-valuenow") == page.locator(
            "#temperaturePlot").get_attribute("aria-valuenow")
        scrub(12.5)
        val = page.evaluate("result.temps.find(t=>t[0]===12.5)[1].toFixed(1)")
        expect(live.locator("[data-trace=boiler] b")).to_have_text(val+" °C")
        tool("more")
        tool("more")
        tool("more")
        expect(live.locator(".zoomText")).to_have_text("8×")
        scrub(31.5)
        expect(live.locator("[data-trace=pressure] b")).to_have_text("—")
        assert "bar" in live.locator("[data-trace=pressure] small").inner_text()
        tool("less")
        tool("fit")
        expect(live.locator(".tracePin:visible")).to_have_count(0)
        wait("cloud.filter(r=>r.points).length===3")
        assert not pick.locator("option").filter(has_text="프리셋").count()
        scrub(12.5)
        shot("comparison", "#monitor")
        tool("wide")
        expect(page.locator("#wideTraces")).to_be_visible()
        check_width()
        shot("analysis","#wideTraces")
        page.click("#wideClose")
        expect(live.locator("[data-compare]")).to_have_value("0")
        for w in (320,375,390,432,768,920,1024,1380):
            page.set_viewport_size(dict(width=w,height=1480))
            wait("Math.abs(document.querySelector('#plot svg').viewBox.baseVal.width - $('plot').clientWidth)<2")
            check_width()
            if w == 390:
                shot("mobile-comparison", "#monitor")
            if w == 320:
                tool("wide")
                check_width()
                page.click("#wideClose")
        page.set_viewport_size(desktop)
        tool("uncompare")
        expect(live.locator("[data-line][data-ref='1']")).to_have_count(0)
        tab("history")
        saved.locator("[data-compare]").select_option("0")
        expect(saved.locator("[data-line=group]")).to_have_count(2)
        shot("records")
        with page.expect_download() as file:
            page.click("#record [data-save=json]")
        exported = json.loads(file.value.path().read_text())
        assert exported["record"]["piEnd"] == 6 and len(exported["record"]["temps"]) == 57
        assert exported["temperatureColumns"] == ["s","boiler_c","grouphead_c","steam_c"]
        page.click('[data-record="2"]')
        expect(saved.locator(".piKeys")).to_be_hidden()
        page.click("[data-source=machine]")
        expect(saved.locator(".missingTemp")).to_be_visible()
        expect(saved.locator('svg [data-time="6"]')).to_have_count(1)
        expect(saved.locator("[data-line=weight]")).to_have_count(0)
        saved.locator("[data-compare]").select_option("1")
        expect(saved.locator("[data-line=group]")).to_have_count(1)
        expect(saved.locator(".missingTemp")).to_contain_text("기준")
        page.click("[data-source=local]")
        tab("home")
        # A reference selected before the shot survives the blank tare stage.
        pick.select_option("0")
        page.click("#demoShot")
        wait("live.zero_wait && live.sw===126.4")
        expect(page.locator("#phase")).to_contain_text("영점")
        expect(page.locator("#tare")).to_be_disabled()
        expect(page.locator("#autoTare")).to_be_disabled()
        assert page.evaluate("!run && history.length===5 && !live.flow && !live.pressure")
        assert page.locator("#metrics .metric strong").all_text_contents() == ["0.0s","0.00bar","0.00mL/s","0.0g"]
        shot("auto-tare",".overview")
        wait("live.zero_wait && live.sw===0")
        wait("run?.temps.length>=2")
        assert page.evaluate("!live.zero_wait && history.length===5 && run.points[0][0]===0 && run.points[0][3]===0")
        expect(live.locator(".piKeys")).to_contain_text("진행 중")
        expect(live.locator('svg [data-edge="0"]')).to_have_count(0)
        expect(live.locator('svg [data-edge="1"]')).to_have_count(2)
        pick.select_option("0")
        wait("run?.piEnd===5")
        expect(live.locator('svg [data-time="5"]')).to_have_count(2)
        expect(live.locator('[data-line=scale][data-ref="0"]')).to_have_count(1)
        live.locator("[data-trace=scale]").click()
        wait("run?.points.length>=145")
        assert page.evaluate("new Set(run.temps.map(p=>p[2])).size>3")
        expect(live.locator("[data-line=scale]")).to_have_count(0)
        # With no time selected, compare against the same elapsed time,
        # not the historical shot's final mass.
        assert page.evaluate("""() => {
            const t=run.points.at(-1)[0]
            const prior=history[0].points.find(p=>p[0]===t)
            return $('legend').querySelector('[data-trace=weight] small').textContent==='비교 '+prior[3].toFixed(1)+' g'
        }""")
        shot("live","#monitor")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        assert page.evaluate("history.length===6 && history[0].piEnd===5 && history[0].temps.length>12")
        page.reload()
        wait("connected && br && result")
        expect(live.locator('svg [data-time="5"]')).to_have_count(2)
        expect(live.locator("[data-line=steam]")).to_have_count(1)
        expect(live.locator("[data-trace=scale]")).to_have_attribute("aria-pressed","false")
        expect(live.locator("[data-line=scale]")).to_have_count(0)
        tool("all")
        expect(live.locator("[data-line=scale]")).to_have_count(1)
        tab("brew")
        page.click("#demoShot")
        wait("live.zero_wait && live.scr===3 && !run")
        wait("run?.mode==='brew' && run.temps.length>4")
        pick.select_option("0")
        assert not pick.locator("option").filter(has_text="Espresso").count()
        expect(live.locator("[data-line=steam]")).to_have_count(2)
        expect(live.locator("svg [data-edge]")).to_have_count(0)
        expect(live.locator("[data-trace=weight]")).to_contain_text("주입량")
        wait("run?.points.at(-1)[0]>=20")
        shot("pour","#monitor")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        page.click("#demoOnline")
        tab("history")
        expect(saved.locator("[data-line=group]")).to_have_count(1)
        saved.locator("[data-compare]").select_option("0")
        expect(saved.locator("[data-line=group]")).to_have_count(2)
        assert not errors, errors
        assert set(requests) == {URL}, requests
        print("PASS", engine, "auto-tare, axis colors, filters, PI, temperature and BLE, cursor, 8x, overlay,"
              " legacy history, export, reload, shot + brew, offline, 320–1420px")
    finally:
        if errors:
            print(errors)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engines",nargs="*",default=["chromium","webkit"])
    parser.add_argument("--screenshots",type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        for name in args.engines:
            exercise(pw,name,args.screenshots)
