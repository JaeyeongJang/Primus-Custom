"""Test approval and revocation via the offline LCD simulator. No network."""
from pathlib import Path
import shutil
import sys
from playwright.sync_api import sync_playwright, expect

def check(engine):
    browser=engine.launch(executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path)
    page=browser.new_page(viewport={'width':1280,'height':920},offline=True,has_touch=True)
    page.set_default_timeout(6000)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('request',lambda request:errors.append(request.url[:90]))
    page.set_content(Path('Primus-Simulator.html').read_text())
    btn=page.locator('#simDevice')
    def wait(expression):
        page.wait_for_function(expression)
        assert not errors,errors
    def tap(x,y):
        box=page.locator('#lcd').bounding_box()
        page.touchscreen.tap(box['x']+x*box['width']/480,box['y']+y*box['height']/480)
        page.wait_for_timeout(480)
        assert not errors,errors
    def settings():
        wait("ready && m.screen()==='Home'")
        tap(240,209)
        wait("m.screen()==='SettingsIndex'")
        page.evaluate('m.c.wheel(400);paint()')
        tap(220,301)
        wait("m.screen()==='Mirror'")
    try:
        settings()
        tap(182,144)
        expect(btn).to_be_visible()
        tap(314,315)
        wait("m.screen()==='App'&&!m.c.number(135,0)")
        tap(159,383)
        wait("m.screen()==='Mirror'")
        tap(314,315)
        wait("m.screen()==='App'&&!m.c.number(135,0)")
        codes=[]
        for idx in (1,2):
            btn.click()
            wait('m.c.number(137,0)>=1000')
            code=page.evaluate('m.c.number(137,0)')
            assert code not in codes
            expect(btn).to_contain_text(str(code))
            tap(230,130)
            wait("m.str(m.c.word(28,0))==='조작 허용'")
            tap(240,395)
            wait(f"m.c.number(64,0)&&m.c.number(135,0)==={idx}&&!m.c.number(137,0)")
            codes.append(code)
        tap(240,395)
        wait("m.screen()==='Home'")
        page.evaluate('boot(false)')
        settings()
        wait('m.c.number(135,0)===2 && m.c.number(64,0)')
        tap(314,315)
        wait("m.screen()==='App'")
        for idx in (1,0):
            assert str(codes[1-idx]) in page.evaluate('m.str(m.c.word(73,0))')
            tap(240,130)
            wait("m.str(m.c.word(28,0))==='기기 삭제'")
            assert str(codes[1-idx]) in page.evaluate('m.str(m.c.word(29,0))')
            tap(240,395)
            wait(f'm.c.number(135,0)==={idx}')
        assert not page.evaluate('m.c.number(64,0)')
        print('PASS',engine.name,'offline LCD, two distinct requests, touch approval, saved list after restart and selective deletion')
    except Exception:
        print(errors,page.evaluate("[ready,m?.screen(),m?.c?.number(63,0),m?.c?.number(135,0),m?.c?.number(137,0)]"))
        page.screenshot(path='build/device-check.png')
        raise
    finally:
        browser.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium','webkit']:
            check(getattr(pw,name))
