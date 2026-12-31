"""Check both orientations of the extraction screen with only the simulator handling taps."""
import shutil
import sys
from playwright.sync_api import sync_playwright, expect
from dashboard_preview import HTML, URL


def exercise(engine):
    browser = engine.launch(executable_path=shutil.which("chromium") if engine.name == "chromium" else engine.executable_path)
    page = browser.new_page(viewport={"width":1180,"height":820},has_touch=True,is_mobile=True,locale="ko-KR")
    page.set_default_timeout(12000)
    page.route("**/*", lambda r: r.fulfill(body=HTML,content_type="text/html;charset=utf-8") if r.request.url==URL else r.abort())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def wait(expr):
        page.wait_for_function("()=>!!("+expr+")")
    def key(op):
        return page.locator('[data-motion="'+op+'"]')
    tools=page.locator('#liveTraces .traceTools')
    controls=page.locator('#home .machineBox')
    try:
        page.goto(URL)
        wait("connected&&live?.ticket&&info?.edit&&history.length===5")
        page.evaluate("document.fonts.ready")
        page.evaluate("()=>$('demo').style.display='none'")
        page.tap('nav [data-tab=history]')
        page.tap('[data-record="1"]')
        for width,height in [(1180,820),(820,1180),(390,844)]:
            page.set_viewport_size({"width":width,"height":height})
            sizes=page.locator('.recordTop :is(.pill,.origin,#pinShot)').evaluate_all('xs=>xs.map(x=>x.offsetHeight)')
            assert len(sizes)==3 and len(set(sizes))==1 and sizes[0]>=38, sizes
        page.set_viewport_size({"width":1180,"height":820})
        page.tap('#pinShot')
        wait("pins.size===1")
        expect(page.locator('#savedTraces .traceTools')).to_be_visible()
        expect(page.locator('#savedTraces .piKeys')).to_be_visible()
        page.tap('nav [data-tab=home]')
        expect(tools).to_be_visible()
        base=page.locator('.machineKeys button').evaluate_all('bs=>bs.map(b=>b.offsetHeight)')
        expect(page.locator('header #status')).to_be_visible()
        expect(page.locator('#controlDetails')).to_be_visible()
        page.tap('#focusShot')
        expect(page.locator('#focusShot + #status')).to_contain_text('연결됨')
        expect(tools).to_be_hidden()
        expect(controls).to_be_visible()
        key('shot').tap()
        wait("run?.points.length>=6&&$('liveTraces')._comparison")
        for width,height in [(1180,820),(1024,768),(1133,744),(1366,1024),(1024,1366),(700,1024),(744,1133),(768,1024),(820,1180)]:
            page.set_viewport_size({"width":width,"height":height})
            page.wait_for_timeout(180)
            expect(tools).to_be_hidden()
            expect(page.locator('#liveTraces .piKeys')).to_be_hidden()
            expect(page.locator('#stopDock')).to_be_hidden()
            expect(key('shot')).to_be_enabled()
            expect(controls).to_be_visible()
            expect(controls.locator('#tare')).to_be_disabled()
            expect(page.locator('.scaleBox')).to_be_visible()
            expect(page.locator('#monitor .traceHelp>span:visible,#controlDetails:visible,#autoHint:visible,#tareHint:visible')).to_have_count(0)
            metrics=page.evaluate("""()=>{
             const rect=el=>el.getBoundingClientRect()
             const dock=$('stopDock').hidden?innerHeight:rect($('stopDock')).top
             const scale=rect(document.querySelector('.scaleBox'))
             const panel=rect(document.querySelector('.machineBox'))
             const status=rect($('status')),focus=rect($('focusShot'))
             const graph=rect($('liveTraces').querySelector('[data-plot=extraction]'))
             const keys=[...document.querySelectorAll('.machineKeys button')]
             const readings=[...$('metrics').querySelectorAll('strong')]
             const row=readings.length===4 && readings.every(n=>rect(n).top===rect(readings[0]).top &&
               n.scrollWidth<=n.clientWidth && rect(n).height<=parseFloat(getComputedStyle(n).lineHeight)+1)
             return {dock,row,heights:keys.map(k=>k.offsetHeight),
              status:status.left>focus.right && Math.abs(focus.top-status.top)<2,
              scale:scale.top>panel.bottom && scale.left===panel.left && scale.bottom<=dock,
              graph:graph.bottom,width:document.documentElement.scrollWidth,
              visible:keys.filter(k=>{
               const b=rect(k)
               return b.left>graph.right && b.bottom<=dock && b.top>=0 && b.height>=44 &&
                k.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
              }).length}
            }""")
            print(engine.name,width,height,metrics)
            assert metrics['row'] and metrics['status'] and metrics['scale'] and metrics['heights']==base,(metrics,base)
            assert metrics['width']<=width and metrics['visible']==8 and metrics['graph']<=metrics['dock'],metrics
        key('steam').tap()
        wait('live.ops&16')
        expect(page.locator('#pace')).not_to_contain_text('스팀')
        key('steam').tap()
        wait('!(live.ops&16)&&run')
        page.tap('#focusShot')
        expect(tools).to_be_visible()
        expect(page.locator('#stopDock')).to_be_hidden()
        expect(page.locator('#liveTraces .piKeys')).to_be_visible()
        page.tap('#liveTraces [data-tool=wide]')
        expect(page.locator('#wideTraces #stopDock')).to_be_visible()
        page.set_viewport_size({"width":1180,"height":820})
        expect(page.locator('#wideTraces #stopDock')).to_be_visible()
        page.tap('#wideClose')
        page.set_viewport_size({"width":820,"height":1180})
        page.tap('#focusShot')
        expect(page.locator('#stopDock')).to_be_hidden()
        expect(tools).to_be_hidden()
        page.evaluate('scrollTo(0,document.documentElement.scrollHeight)')
        expect(key('shot')).to_be_in_viewport()
        key('shot').tap()
        wait('!run&&result&&!(live.ops&18)')
        page.tap('#focusShot')
        expect(tools).to_be_visible()
        expect(controls).to_be_visible()
        expect(page.locator('header #status')).to_be_visible()
        expect(page.locator('#controlDetails')).to_be_visible()
        page.tap('#focusShot')
        positions=page.evaluate('''()=>[8,98,998,1200].map(ms=>{
            rt=ms
            syncView()
            const b=$('status')
            return [$('focusShot').offsetLeft,b.offsetLeft,b.offsetWidth,b.scrollWidth<=b.clientWidth]
        })''')
        assert all(pos==positions[0] and pos[-1] for pos in positions),positions
        page.evaluate("()=>$('demoOnline').click()")
        expect(page.locator('#focusShot + #status')).to_have_text('오프라인')
        expect(page.locator('#offline')).to_be_visible()
        expect(page.locator('#focusShot')).to_have_text('기본 화면')
        page.tap('#focusShot')
        expect(page.locator('header #status')).to_have_text('오프라인')
        page.tap('#focusShot')
        expect(page.locator('#focusShot + #status')).to_have_text('오프라인')
        expect(controls).to_be_visible()
        expect(controls.locator('.machineKeys button:enabled')).to_have_count(0)
        expect(page.locator('#temps strong').first).to_contain_text('--')
        expect(page.locator('#metrics strong').first).to_contain_text('-')
        page.evaluate("()=>$('demoOnline').click()")
        expect(page.locator('#focusShot + #status')).to_contain_text('연결됨')
        assert not errors,errors
        print('PASS',engine.name,'focus controls, live baseline, rotation, steam and stop')
    finally:
        browser.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium','webkit']:
            exercise(getattr(pw,name))
