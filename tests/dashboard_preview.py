"""Exercise the stand-alone preview, blocking real traffic including on reload."""
import argparse
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / "tools"))
from web_preview import preview

URL = "http://127.0.0.1:48090/preview"
HTML = preview()


def exercise(pw, name, out):
    engine = getattr(pw, name)
    browser = engine.launch(executable_path=shutil.which("chromium") if name == "chromium" else engine.executable_path)
    page = browser.new_page(viewport={"width":1380,"height":980}, locale="ko-KR", timezone_id="Asia/Seoul")
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.on("dialog", lambda d: d.accept())
    page.set_default_timeout(12000)

    def respond(route):
        if route.request.url == URL:
            route.fulfill(body=HTML, content_type="text/html;charset=utf-8")
        else:
            route.abort()
    page.route("**/*", respond)

    def wait(expr):
        for _ in range(120):
            if page.evaluate("Boolean("+expr+")"):
                return
            page.wait_for_timeout(100)
        raise AssertionError(expr)

    def tab(key):
        page.click("nav [data-tab="+key+"]")

    def check(label, whole=False):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (name, label, "scroll")
        assert page.evaluate("""Array.from(document.querySelectorAll('dialog[open],nav button, .dialogFoot button, .detailActions button'))
            .filter(el=>el.offsetWidth).every(el=>el.getBoundingClientRect().left>=0 &&
            el.getBoundingClientRect().right<=innerWidth+.5)"""), (name, label, "button")
        if out and label:
            page.screenshot(path=out/(name+"-"+label+".png"), full_page=whole)

    def add(b, title):
        page.click("#new"+b)
        page.fill("#nm", title)
        if b=="E":
            expect(page.locator(".stageBar")).to_have_count(1)
            expect(page.locator("#r0_1")).to_have_value("30")
            page.fill("#r0_0", "2.5")
            check("editor")
        page.click("#save")
        expect(page.locator("#editor")).to_be_hidden()
        page.click("#send"+b)
        if b=="B":
            expect(page.locator("#sendNow")).to_be_disabled()
            page.select_option("#targetSlot","1")
            expect(page.locator("#replaceInfo")).to_contain_text("백업")
        check("sendB" if b=="B" else "transfer")
        page.click("#sendNow")
        expect(page.locator("#transfer")).to_be_hidden()
        expect(page.locator("#saved")).to_contain_text("선택을 확인")
        assert page.evaluate("!run && live.act===0")

    try:
        page.goto(URL)
        wait("connected && info && br && profiles && detail")
        page.evaluate("async()=>{await document.fonts.ready}")
        assert page.evaluate("document.fonts.check('700 12px NanumSquareNeo') && dbAvailable()")
        check("home")
        tab("espresso")
        check("espresso")
        add("E","오늘의 블렌드")
        tab("brew")
        check("brew")
        add("B","콜롬비아 핸드드립")
        page.click("#mineB")
        check("library")
        tab("history")
        check("history")
        tab("device")
        check("device")
        tab("home")
        page.set_viewport_size(dict(width=390,height=844))
        check("mobile")
        tab("espresso")
        page.click("#mineE")
        check("mobile-espresso",True)
        page.fill("#findE","없는 이름")
        expect(page.locator("#sendE")).to_be_hidden()
        page.fill("#findE","블렌드")
        expect(page.locator("#sendE")).to_be_enabled()
        tab("brew")
        page.click("#newB")
        check("mobile-new")
        page.click("#cancel")
        page.click("#demoOnline")
        tab("home")
        check("offline",True)
        wait("!connected")
        expect(page.locator("#offline")).to_be_visible()
        expect(page.locator("#monitor")).to_be_visible()
        expect(page.locator("#temps strong")).to_have_text(["--°C"]*3)
        expect(page.locator(".machineKeys button:enabled,#tare:enabled,#autoTare:enabled,#syncNow:enabled")).to_have_count(0)
        expect(page.locator("#grams")).to_have_text("-g")
        assert page.evaluate("Array.from($('metrics').children).every(n=>n.children[1].firstChild.data==='-')")
        tab("device")
        page.eval_on_selector_all('#device details','a=>a.forEach(el=>el.open=true)')
        wait("$('deviceCards').querySelectorAll('.row').length>65")
        assert page.evaluate("Array.from($('deviceCards').querySelectorAll('.row')).every(n=>n.lastElementChild.textContent==='-')")
        expect(page.locator("#raw")).to_have_text("-")
        expect(page.locator("[data-probe]:enabled,[data-refresh]:enabled")).to_have_count(0)
        tab("brew")
        expect(page.locator("#sendB")).to_be_disabled()
        page.click("#demoOnline")
        wait("connected && !!info")
        tab("device")
        wait("$('deviceCards').querySelector('.row b')?.textContent!=='-'")
        tab("home")
        wait("$('temps').querySelector('strong').firstChild.data!=='--'")
        page.click("#demoShot")
        wait("run?.points.length>80")
        assert page.evaluate("""run.name==='오늘의 블렌드' && run.points[0][4]===0 &&
            run.points[30][4]===.25 && run.points[60][4]===.5""")
        check("mobile-live")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        tab("brew")
        page.click("#demoShot")
        wait("run?.mode==='brew' && run.points.length>1")
        assert page.evaluate("run.name==='프리셋 2' && run.plan.g[0]===40")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        page.reload()
        wait("connected && recipes.size===3 && br?.cur===1 && !!profiles && !!detail")
        for width in [320,375,390,530,700,701,768,780,781,820,900,901,940,1024,1280,1440]:
            page.set_viewport_size(dict(width=width,height=820))
            for key in ["home","espresso","brew","history","device"]:
                tab(key)
                check(None)
                if key in ("espresso","brew","history"):
                    assert page.evaluate("""key=>{
                      const split=document.querySelector('#'+key+' .split')
                      const [panel,detail]=[...split.children].map(el=>el.getBoundingClientRect())
                      const list=split.querySelector('.list')
                      if(key!=='history'&& !split.querySelector('.search + .seg + .list + .listNote'))return false
                      return matchMedia('(max-width:900px)').matches
                        ? detail.top>=panel.bottom&&Math.abs(panel.width-detail.width)<1&&list.offsetHeight<=288
                        : panel.width<=480&&Math.abs(detail.left-panel.right-24)<1
                    }""",key),(name,key,width)
                if key in ("espresso","brew"):
                    page.click("#new"+("E" if key=="espresso" else "B"))
                    check(None)
                    page.click("#cancel")
        # Some file viewers deny storage. Even there, profile creation and
        # virtual transfers should remain usable for the current session.
        page.add_init_script("Object.defineProperty(window,'indexedDB',{get(){throw Error('blocked')}})")
        page.reload()
        wait("connected && dbAvailable() && !!profiles && !!br")
        expect(page.locator("#demo b")).to_contain_text("임시 저장")
        tab("espresso")
        page.click("#newE")
        page.fill("#nm","임시 테스트")
        page.click("#save")
        expect(page.locator("#detail")).to_contain_text("임시 테스트")
        page.click("#sendE")
        page.click("#sendNow")
        expect(page.locator("#transfer")).to_be_hidden()
        expect(page.locator("#saved")).to_contain_text("선택을 확인")
        assert not errors,errors
        assert all(url == URL or url.startswith("data:") for url in requests),requests
        print("PASS",name,"stand-alone, local recipes, shot + pour, reload, 320–1440px, no external requests")
    finally:
        browser.close()


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browsers", nargs="*",default=["chromium","webkit"])
    parser.add_argument("--screenshots",type=Path)
    args=parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        for name in args.browsers:
            exercise(pw,name,args.screenshots)
