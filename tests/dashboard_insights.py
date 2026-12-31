"""Exercise local, per-mode references, focus mode and offline analysis with no external traffic."""
import sys
import shutil
from playwright.sync_api import sync_playwright, expect
from dashboard_preview import HTML, URL


def exercise(engine):
    browser = engine.launch(executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path)
    page = browser.new_page(viewport=dict(width=820,height=1180),timezone_id='Asia/Seoul')
    page.set_default_timeout(12000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.route('**/*',lambda route: route.fulfill(body=HTML,content_type='text/html;charset=utf-8') if route.request.url==URL else route.abort())
    def wait(expr):
        page.wait_for_function('()=>!!('+expr+')')
    def tab(name):
        page.click('nav [data-tab='+name+']')
    try:
        page.goto(URL)
        wait('connected&&dbAvailable()&&info&&history.length===5')
        tab('history')
        page.click('[data-record="1"]')
        page.click('#pinShot')
        wait("pins.get('espresso')?.name==='Classic Espresso'")
        page.click('#shotFilter summary')
        page.select_option('#methodFilter','brew')
        expect(page.locator('#records button')).to_have_count(2)
        page.click('#pinShot')
        wait("pins.get('brew')?.mode==='brew'")
        page.click('#clearFilters')
        page.click('#onlyStar')
        expect(page.locator('#records button')).to_have_count(2)
        page.fill('#findShot','classic')
        expect(page.locator('#records button')).to_have_count(1)
        page.fill('#findShot','zzz')
        expect(page.locator('#record')).to_contain_text('일치하는 기록')
        page.click('#clearFilters')
        page.select_option('#methodFilter','smart')
        expect(page.locator('#records button')).to_have_count(1)
        expect(page.locator('#record .shotReports table')).to_contain_text('최고 압력')
        for w in [320,390,768,820,1024]:
            page.set_viewport_size(dict(width=w,height=1050))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,engine.name)
        page.click('#clearFilters')
        tab('device')
        page.click('#displayPrefs summary')
        page.check('#autoFocusShot')
        page.reload()
        wait("connected&&info&&pins.size===2&&$('autoFocusShot').checked")
        page.click('#demoShot')
        wait("run?.points.length>6&&document.body.classList.contains('shotFocus')")
        expect(page.locator('#liveTraces [data-compare] option:checked')).to_contain_text('Classic Espresso')
        expect(page.locator('#pace')).to_contain_text('기준 대비')
        expect(page.locator('#temps')).to_be_visible()
        expect(page.locator('#stopDock')).to_be_hidden()
        expect(page.locator('[data-motion=shot][data-op=brewoff]')).to_be_enabled()
        page.click('#demoShot')
        wait('!run&&result&&live.scr===1')
        expect(page.locator('#liveReport')).to_contain_text('기준 비교')
        page.click('#focusShot')
        tab('brew')
        page.click('#demoShot')
        wait("run?.mode==='brew'&&run.points.length>=2&&document.body.classList.contains('shotFocus')")
        expect(page.locator('#liveTraces [data-compare] option:checked')).to_contain_text('프리셋')
        page.click('#demoShot')
        wait('!run&&result&&live.scr===1')
        page.click('#focusShot')
        print('PASS',engine.name,'independent references, filters, live comparison, focus and end report')
        # Real IDB eviction. No training from unrelated, incomplete or future shots.
        values=page.evaluate("""async()=>{
         const t=Date.now(),mk=(i,method='profile')=>({
          mode:'espresso',time:t+100*i,driveId:1000+i,origin_ms:i+150,steamBoot:90,
          drive:[[0,method]],driveTotal:1,name:'Sample '+i,steamUsed:i===19?'yes':'no',
          outcome:{status:'stable',stop_ms:10000,stop_g:32,settled_g:33+i%3},
          temps:[[0,91],[5,94]],points:Array.from({length:101},(_,j)=>[j/10,8,2,j*.32,9,null,j*.32])
         })
         for(let i=0;i<20;i++)rememberShot(mk(i,i<17?'paddle_flow':'profile'))
         await saveHistory()
         const shot=mk(21)
         shot.outcome.status='pending';delete shot.outcome.settled_g
         predictTail(shot)
         const early=tailReport(shot)
         const copy=mk(20,'paddle_pressure')
         copy.outcome.status='pending';predictTail(copy)
         shot.outcome={status:'stable',stop_ms:10000,stop_g:32,settled_g:34.5}
         for(let i=0;i<220;i++)captureLink(shot,{ms:i?15:1200,reconnected:i===8})
         const exported=exportShot(shot)
         const partial=mk(22)
         partial.points.splice(11,28);partial.driveTotal=4
         partial.outcome={status:'scale_lost',scale_diag:{issue:'stale_sample',issue_ms:890}}
         return [early,exported.runoff_review,exported.extraction_analysis,exported.quality,qualityReport(partial),tailReport(copy)]
        }""")
        early,review,metrics,quality,partial,other=values
        assert early['estimated_g']==2 and early['error_g'] is None and early['training_count']==3,values
        assert review['error_g']==.5 and other['estimated_g'] is None,values
        assert metrics['pressure_mae_bar']==1 and metrics['mean_ml_s']==2 and metrics['boiler_span_c']==3,values
        assert quality['peak_ms']==1200 and quality['reconnects']==1 and quality['coverage_pct']==100,values
        assert partial['coverage_pct']==25 and partial['missed']==3 and partial['issue_ms']==890 and partial['gaps']==[[1,3.9]]
        page.reload()
        wait("connected&&history.length===20&&pins.size===2")
        tab('history')
        page.click('#shotFilter summary')
        page.select_option('#methodFilter','paddle_flow')
        expect(page.locator('#records button')).to_have_count(17)
        page.select_option('#methodFilter','profile')
        page.select_option('#steamFilter','yes')
        expect(page.locator('#records button')).to_have_count(1)
        page.click('#clearFilters')
        page.click('#onlyStar')
        expect(page.locator('#records button')).to_have_count(2)
        expect(page.locator('#record h2')).to_have_text('Classic Espresso')
        expect(page.locator('#deleteRecord')).to_have_count(0)
        page.click('#pinShot')
        wait('pins.size===1')
        page.click('#clearFilters')
        page.click('#pinShot')
        wait("pins.get('espresso')?.name==='Sample 19'")
        page.evaluate("()=>editRecord(history[0],null,'Renamed')")
        wait("pins.get('espresso')?.name==='Renamed'")
        page.evaluate('()=>editRecord(history[0],null,null)')
        wait("!pins.has('espresso')")
        page.reload()
        wait("connected&&pins.size===1&&pins.has('brew')&&history.length===19")
        assert not errors,errors
        print('PASS',engine.name,'20-record eviction, rename and deletion, runoff, local diagnostics')
    finally:
        if errors: print(errors[:3])
        browser.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium','webkit']:
            exercise(getattr(pw,name))
