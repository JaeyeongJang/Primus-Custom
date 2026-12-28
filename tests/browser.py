"""Starts independent local browser contexts for the two sites."""
import sys,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
(root/'build').mkdir(exist_ok=True)
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    ctx=b.new_context(viewport={'width':1366,'height':900},permissions=['clipboard-read','clipboard-write'])
    ctx.route('https://**/*',lambda route:route.abort())
    o=ctx.new_page();p=ctx.new_page()
    errors=[]
    for a in (o,p):
        a.on('pageerror',lambda e: errors.append(str(e)))
        a.on('console',lambda e:print(e.text[:108]) if e.type=='error' else None)
        a.set_default_timeout(4000)
    demo='--demo' in sys.argv
    if demo:
        o.route('http://127.0.0.1:8792/',lambda r:r.fulfill(path=root/'demo/Ondo-Journal-Demo.html',content_type='text/html'))
        p.route('http://127.0.0.1:8765/',lambda r:r.fulfill(path=root/'Primus-Local.html',content_type='text/html'))
    try:
        p.goto('http://127.0.0.1:8765/')
        p.evaluate('document.fonts.ready')
        p.screenshot(path=str(root/'build/Primus-Local.png'),full_page=True)
        o.goto('http://127.0.0.1:8792/')
        o.click('#share-button')
        code=o.input_value('#share-code')
        assert code.startswith('ONDO.')
        o.keyboard.press('Escape')
        p.click('#import');p.fill('#paste','ONDO.XXX');p.click('#ok')
        assert p.inner_text('#warning')
        p.fill('#paste',code);p.click('#ok')
        assert p.inner_text('#recipeTitle')=='달콤한 오후의 한 잔'
        p.click('#ok')
        if p.locator("dialog[open]").count(): raise Exception(p.inner_text("#dialog"),p.locator(":invalid").count())
        p.click('#play')
        p.wait_for_timeout(2700)
        p.screenshot(path=str(root/'build/Primus-Running.png'),full_page=True)
        p.locator('#copy:enabled').wait_for(timeout=20000)
        p.click('#copy')
        result=p.input_value('#out')
        assert result.startswith('PRIMUS.1.')
        p.click('#ok');p.wait_for_selector('#copied:not(:empty)')
        assert '완료' in p.inner_text('#copied')
        p.click('#close')
        p.click('[data-tab=history]');p.click('#review .soft')
        p.click('#import');p.fill('#paste',result);p.click('#ok')
        assert p.input_value('#bt')=='92'
        p.click('#close')
        o.bring_to_front()
        o.click('[data-view=journal]')
        o.click('#new-log')
        o.click('#log-form .brew-snapshot summary')
        o.fill('#px-result',result)
        assert o.locator('#px-preview polyline').count()==3
        o.fill('#log-bean','에티오피아 구지')
        o.select_option('#log-recipe','sample-2',force=True)
        o.click('#log-form button[type=submit]')
        o.wait_for_selector('#journal-detail section.brew-snapshot svg')
        o.reload();o.click('[data-view=journal]')
        o.wait_for_selector('#journal-detail section.brew-snapshot svg')
        assert o.evaluate("JSON.parse(localStorage.getItem('ondo-primus-local-preview') || localStorage.getItem('ondo-local')).logs[0].primusCode") == result
        o.locator('#journal-detail section.brew-snapshot').scroll_into_view_if_needed()
        if not demo:o.locator('main').screenshot(path=str(root/'build/Ondo-Journal.png'))
        o.click('[data-edit-log]');o.fill('#log-form [name=note]','테스트');o.click('#log-form button[type=submit]')
        o.wait_for_selector('#journal-detail section.brew-snapshot svg')
        assert o.evaluate("JSON.parse(localStorage.getItem('ondo-primus-local-preview') || localStorage.getItem('ondo-local')).logs[0].primusCode") == result
        p.bring_to_front()
        for width in [320,390,768,1024]:
            p.set_viewport_size({'width':width,'height':845})
            for tab in ['home','history','library']:
                p.click('[data-tab='+tab+']')
                assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(tab,width)
        assert not errors,errors
        print('PASS ONDO → Primus → journal, chart reload, edit preservation, responsive')
    finally:
        print('Errors',errors)

        b.close()
