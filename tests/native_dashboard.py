"""Pass browser requests through the real LCD handler, using only a RAM-backed host."""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import ssl
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from profile_gestures import move_target

root = Path(__file__).resolve().parents[1]
motion = os.getenv('PL_MOTION') == '1'
shots = Path(os.environ['PL_ACCESS_SHOTS']).resolve() if os.getenv('PL_ACCESS_SHOTS') else None
exe = Path(os.getenv('LCD_OBJECTS', root / 'build/host23')) / ('steam_time' if motion else 'test23')


def exercise(engine, browser, proc):
    def line():
        raw = proc.stdout.readline()
        if not raw:
            raise RuntimeError('LCD test process exited')
        return raw.rstrip(b'\n').decode()

    address, pin, slot = line().split()
    lock = threading.Lock()
    options = {'device_scale_factor':2, 'has_touch':True, 'user_agent':
               'Mozilla/5.0 (iPad; CPU OS 18_4 like Mac OS X) AppleWebKit/605.1.15 Version/18.4 Mobile/15E148 Safari/604.1'} if shots else {}
    ctx = browser.new_context(ignore_https_errors=True, viewport={'width': 820, 'height': 1100}, **options)
    page = ctx.new_page()
    page.set_default_timeout(10000)
    errors, requests = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: d.accept())

    def lcd(event):
        # No browser route maps to these inputs. They simulate actions at the LCD.
        with lock:
            proc.stdin.write(('@lcd\n'+event+'\n').encode())
            proc.stdin.flush()
            assert line()=='OK'

    def wait(expr):
        for _ in range(120):
            if page.evaluate("Boolean("+expr+")"):
                return
            page.wait_for_timeout(100)
        raise AssertionError(expr)

    def snap(label):
        if not shots:return
        viewport=page.viewport_size
        page.set_viewport_size({'width':390,'height':1000})
        page.evaluate('document.fonts.ready')
        page.locator('.machineBox').screenshot(path=shots/(label+'.png'),animations='disabled')
        page.set_viewport_size(viewport)

    class Site(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            h, u = self.headers, urlsplit(self.path)
            source = h.get('Origin', '')
            if source == origin:
                source = 'https://' + address
            body = self.rfile.read(int(h.get('Content-Length',0))).decode()
            fields = [self.command, u.path, u.query, h.get('Cookie',''), h.get('X-NK-CSRF',''),
                      h.get('Content-Type',''), source, body]
            assert all('\n' not in field for field in fields)
            with lock:
                proc.stdin.write(('\n'.join(fields)+'\n').encode())
                proc.stdin.flush()
                status, size, coding = line().split()
                mime, location, cookie = line(), line(), line()
                body = proc.stdout.read(int(size))
                assert len(body) == int(size)
                requests.append((u.path,int(status)))
            if coding == 'gzip':
                gzip.decompress(body)
            if mime == 'application/json':
                json.loads(body)
            self.send_response(int(status))
            self.send_header('Content-Type',mime)
            self.send_header('Cache-Control','no-store')
            if location:
                self.send_header('Location',location)
            if cookie:
                self.send_header('Set-Cookie',cookie)
            if coding == 'gzip':
                self.send_header('Content-Encoding','gzip')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_POST = do_GET

    server = ThreadingHTTPServer(('127.0.0.1',0),Site)
    origin = 'https://127.0.0.1:'+str(server.server_port)
    with tempfile.TemporaryDirectory() as tmp:
        cert, key = Path(tmp)/'cert.pem', Path(tmp)/'key.pem'
        subprocess.run(['openssl','req','-new','-x509','-newkey','ec','-pkeyopt',
                        'ec_paramgen_curve:prime256v1','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',key,'-out',cert],check=True,stderr=subprocess.DEVNULL)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert,key)
    server.socket = tls.wrap_socket(server.socket,server_side=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        page.goto(origin+'/')
        expect(page).to_have_url(origin+'/a/check.html')
        page.check('#remember')
        page.fill('#pin',pin)
        page.click('#submit')
        expect(page.locator('#app')).to_be_visible()
        page.goto(origin+'/')
        expect(page).to_have_url(origin+'/a/primus.html')
        wait("connected && info && profiles && br && detail && live?.client===0")
        assert page.evaluate("!live.ctl && !info.edit && !live.ops && !!locked()")
        assert not page.locator('[data-motion]:enabled').count()
        snap('web-before')
        page.click('#pairButton')
        wait('live?.pair && !pairing')
        code = page.evaluate('live.pair')
        expect(page.locator('#pairCode')).to_have_text(str(code))
        snap('web-pending')
        assert 1000<=code<=9999 and not page.locator('[data-motion]:enabled').count()
        grant = next(c for c in ctx.cookies() if c['name']=='__Host-plc')
        assert grant['secure'] and grant['httpOnly'] and grant['sameSite']=='Strict'
        assert not page.evaluate("document.cookie.includes('__Host-plc')")
        lcd('approve '+str(code))
        wait(f"live.ctl && live.client==={code} && !live.pair && info?.edit")
        expect(page.locator('#pairButton')).to_be_hidden()
        expect(page.locator('#pairNotice')).to_be_hidden()
        snap('web-approved')
        assert requests.count(('/ctl',200))==1
        print('PASS',engine,'PIN-only read access, HttpOnly browser enrollment and LCD approval')
        requests.clear()
        if motion:
            check_motion(page, lcd, wait, requests)
            assert not errors, errors
            print('PASS',engine,'web buttons ↔ controller on RAM-backed LCD, simultaneous extraction and steam')
            return
        assert page.evaluate("!locked() && br.ps.length===3 && profiles.list.length>=2")
        assert page.evaluate('info.sm_goals===3')
        expect(page.locator('#scale .scaleBattery')).to_have_text('80%')
        page.click('nav [data-tab=device]')
        page.locator('#deviceCards summary').nth(1).click()
        expect(page.locator('#deviceCards .scaleBattery')).to_have_text('80%')
        labels=page.evaluate('''[0,1,2,3].map(sm_goals=>smartTargets({sm_goals,sm_s:30,sm_g:36}))''')
        assert labels[0]=='직접 정지' and labels[3]==labels[1]+' / '+labels[2]
        assert labels[1].endswith(' s') and labels[2].endswith(' g')
        page.click('nav [data-tab=brew]')
        page.click('[data-preset="2"]')
        page.click('#editB')
        temp = 93 if page.input_value('#bt')!='93' else 94
        page.fill('#bt',str(temp))
        page.click('#save')
        expect(page.locator('#editor')).to_be_hidden()
        wait(f"br.ps[2].t==={temp} && !sending")
        page.click('nav [data-tab=espresso]')
        page.click(f'[data-profile="{slot}"]')
        page.click('#editE')
        page.fill('#nm','오늘의 에스프레소')
        page.click('#save')
        expect(page.locator('#editor')).to_be_hidden()
        wait("detail?.n==='오늘의 에스프레소' && !sending")
        assert requests.count(('/ctl',200))==2
        page.reload()
        wait(f"connected && br?.ps[2].t==={temp} && profiles?.list.some(p=>p.n==='오늘의 에스프레소')")
        assert requests.count(('/ctl',200))==2 and not errors, errors
        assert not any(path in ('/a/nk.js','/a/mobile.css','/a/tablet.css') for path,_ in requests)
        print('PASS',engine,'browser → native C assets, redirects, PIN, live telemetry, brewing + espresso edits, reload')
        # Web recipes are private to the paired browser. Saving or editing one
        # must never send a command, even with control enabled and live.
        wait("dbAvailable() && !locked() && !sending")
        original=page.evaluate("profiles.list.length")
        selected_before=page.evaluate("profiles.cur")
        page.click('nav [data-tab=espresso]')
        page.click('#newE')
        page.fill('#nm','에티오피아')
        expect(page.locator('#r0_1')).to_have_value('30')
        page.fill('#r0_1','8')
        page.click('#add')
        page.click('#previousStage')
        page.fill('#r0_0','2.4')
        page.click('#stageValueAdjust [data-nudge="1"]')
        page.click('#stageOptions summary')
        page.fill('#profileTime','30')
        page.press('#profileTime','Tab')
        page.click('.stageBar[data-step="1"]')
        page.fill('#r1_1','25')
        page.press('#r1_1','Tab')
        page.select_option('#r1_3','1')
        page.fill('#tg','34')
        # Move the newly appended bar between the original times. The final
        # weight condition must travel with its stage and survive C readback.
        page.click('#add')
        move_target(page,2,6.5)
        page.locator('#stepPlot').scroll_into_view_if_needed()
        x,y,dest=page.locator('.stageBar:last-child').evaluate("""b=>{
            const r=b.getBoundingClientRect(),x=r.left+parseFloat(b.style.getPropertyValue('--mark'))
            return [x,r.top+60,x-14*draft.timeline.axisWidth/30]
        }""")
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(dest,y,steps=8)
        page.mouse.up()
        expect(page.locator('#stageRange')).to_have_text('8 – 16초')
        page.click('#save')
        expect(page.locator('#editor')).to_be_hidden()
        expect(page.locator('#detail')).to_contain_text('34.0 g')
        assert page.evaluate('profiles.cur')==selected_before
        assert requests.count(('/ctl',200))==2
        page.click('#sendE')
        expect(page.locator('#replaceInfo')).to_contain_text('빈자리')
        page.click('#sendNow')
        expect(page.locator('#transfer')).to_be_hidden()
        expect(page.locator('#saved')).to_contain_text('선택을 확인')
        wait("detail?.n==='에티오피아' && profiles.cur===detail.i && detail.s[0][0]===2.5 && detail.tg===34")
        assert page.evaluate("detail.linear===1 && detail.s.map(s=>s.slice(0,3))")==[[2.5,8,8],[6.5,8,8],[9,14,9]]
        assert page.evaluate("equal(curve(detail)[0].slice(-2),[[25,9],[30,9]])")
        page.click('#editE')
        expect(page.locator('#profileTime')).to_have_value('30')
        assert page.evaluate("stageTimes(draft.timeline.rows)")==[8,16,25]
        expect(page.locator('#holdHint')).to_contain_text('25–30초')
        page.click('#cancel')
        created=page.evaluate("profiles.cur")
        assert page.evaluate('profiles.list.length')==original+1
        page.click('#mineE')
        page.click('#cloneE')
        page.fill('#nm','유량 테스트')
        page.select_option('#kind','1')
        move_target(page,2,4)
        page.click('#save')
        expect(page.locator('#profiles [data-recipe]')).to_have_count(2)
        page.fill('#findE','유량')
        expect(page.locator('#profiles [data-recipe]')).to_have_count(1)
        page.click('#sendE')
        page.select_option('#targetSlot',str(created))
        page.click('#sendNow')
        expect(page.locator('#transfer')).to_be_hidden()
        wait(f"detail?.n==='유량 테스트' && profiles.cur==={created} && detail.k===1 && detail.tg===34")
        assert page.evaluate("detail.linear===1 && detail.s.map(s=>s.slice(0,3))")==[[2.5,8,8],[6.5,8,8],[4,14,9]]
        assert page.evaluate('profiles.list.length')==original+1
        assert requests.count(('/ctl',200))==4
        page.click('nav [data-tab=brew]')
        original_presets=page.evaluate("br.ps")
        page.click('#newB')
        page.fill('#nm','아침 브루잉')
        page.fill('#bt','95')
        page.fill('#r0_0','50')
        page.click('#save')
        expect(page.locator('#preset')).to_contain_text('310 g')
        page.click('#sendB')
        expect(page.locator('#sendNow')).to_be_disabled()
        page.select_option('#targetSlot','1')
        expect(page.locator('#replaceInfo')).to_contain_text('백업')
        page.click('#sendNow')
        expect(page.locator('#transfer')).to_be_hidden()
        wait("br.cur===1 && br.ps[1].t===95 && br.ps[1].g[0]===50 && !sending")
        assert page.evaluate('[br.ps[0],br.ps[2]]')==[original_presets[0],original_presets[2]]
        assert page.evaluate('recipeList(true).length===2 && recipeList(false).length===2')
        assert page.evaluate('recipeList(true).find(r=>r.title.includes("백업")).d.g')==original_presets[1]['g']
        assert requests.count(('/ctl',200))==5
        assert page.evaluate('live.act===0 && live.pi_n===0 && !run')
        # The library survives reload. It can be browsed without a network
        # round trip or automatically reselecting anything.
        page.reload()
        wait("dbAvailable() && recipes.size===4 && br?.cur===1 && connected")
        page.click('nav [data-tab=brew]')
        page.click('#mineB')
        expect(page.locator('#presets [data-recipe]')).to_have_count(2)
        page.locator('#presets [data-recipe]').filter(has_text='아침 브루잉').click()
        expect(page.locator('#preset')).to_contain_text('310 g')
        page.click('#changeB')
        page.fill('#bt','91')
        page.click('#save')
        expect(page.locator('#preset')).to_contain_text('91 °C')
        assert page.evaluate('br.ps[1].t')==95
        assert requests.count(('/ctl',200))==5 and not errors, errors
        # A matching recipe can be selected without rewriting the LCD.
        page.click('#machineB')
        page.click('[data-preset="0"]')
        page.click('#applyB')
        wait("br.cur===0 && !sending")
        page.click('#mineB')
        page.click('#changeB')
        page.fill('#bt','95')
        page.click('#save')
        page.click('#sendB')
        page.select_option('#targetSlot','1')
        expect(page.locator('#replaceInfo')).to_contain_text('같은 설정')
        page.click('#sendNow')
        expect(page.locator('#transfer')).to_be_hidden()
        wait("br.cur===1 && !sending")
        assert requests.count(('/ctl',200))==7
        assert page.evaluate("recipes.size===4 && live.act===0")
        # Already selected and unchanged is a read-only verification.
        page.click('#mineB')
        page.click('#sendB')
        page.select_option('#targetSlot','1')
        page.click('#sendNow')
        expect(page.locator('#transfer')).to_be_hidden()
        assert requests.count(('/ctl',200))==7 and not errors,errors
        print('PASS',engine,'web library, add espresso, guarded replacement, brew backup, readback and selection without starting')
        page.click('nav [data-tab=home]')
        original = page.evaluate('live.tare_start')
        assert original in (0, 1)
        for setting in (1 - original, original):
            page.click('#autoTare')
            wait(f"!sending && live.tare_start==={setting} && info.tare_start==={setting}")
            expect(page.locator('#autoTare')).to_have_attribute("aria-checked",str(bool(setting)).lower())
            assert page.evaluate("!run && !live.zero_wait && live.act===0")
        assert requests.count(('/ctl',200))==9 and not errors,errors
        print('PASS',engine,'auto-tare preference round trip without a shot')
        # A second browser on the same IP has independent credentials.
        peer = browser.new_context(ignore_https_errors=True)
        other = peer.new_page()
        other.set_default_timeout(10000)
        other.on('pageerror',lambda e:errors.append(str(e)))
        other.goto(origin+'/')
        other.check('#remember')
        other.fill('#pin',pin)
        other.click('#submit')
        expect(other.locator('#app')).to_be_visible()
        other.goto(origin+'/a/primus.html')
        expect(other.locator('#pairButton')).to_be_visible()
        assert other.evaluate("connected&&!live.ctl&&!live.ops&&!live.client")
        # The server must also enforce this on an otherwise valid request.
        refused="""async()=>{try{await writeOnce({pl:23,cmd:'stop',v:0,rev:'00000000'})}
                  catch(e){return e.code==='off'}return false}"""
        assert other.evaluate(refused)
        other.click('#pairButton')
        other.wait_for_function('()=>live?.pair&&!pairing')
        lcd('expire')
        expect(other.locator('#pairNotice')).to_be_hidden()
        expect(other.locator('#pairButton')).to_be_visible()
        other.click('#pairButton')
        other.wait_for_function('()=>live?.pair&&!pairing')
        peer_code=other.evaluate('live.pair')
        assert peer_code!=code
        lcd('approve '+str(peer_code))
        other.wait_for_function(f'()=>live.ctl&&live.client==={peer_code}&&info?.edit')
        wait(f'live.ctl&&live.client==={code}')
        lcd('pause')
        wait('!live.ctl&&live.paused&&!info.edit')
        other.wait_for_function('()=>!live.ctl&&live.paused')
        expect(other.locator('#pairButton')).to_be_hidden()
        lcd('resume')
        other.wait_for_function('()=>live.ctl')
        wait('live.ctl')
        before=requests.count(('/ctl',200))
        lcd('delete '+str(code))
        wait('!live.ctl&&!live.client&&!live.ops&&!info.edit')
        assert page.evaluate(refused)
        assert not page.locator('[data-motion]:enabled').count()
        expect(page.locator('#pairButton')).to_be_visible()
        assert other.evaluate("live.ctl&&info.edit")
        snap('web-removed')
        # Drop all sessions while preserving the machine's settings and cookies.
        # Keep the two pages open. They must reconnect without user intervention.
        for p in (page,other):
            p.evaluate('window.previousSession=csrf')
        lcd('restart')
        for p in (page,other):
            p.wait_for_function('()=>connected&&info&&csrf&&csrf!==window.previousSession')
        wait('connected&&info&&!live.ctl&&!live.client&&!info.edit')
        other.wait_for_function(f'()=>connected&&live.ctl&&live.client==={peer_code}&&info?.edit')
        assert page.evaluate(refused)
        assert requests.count(('/ctl',200))==before and not errors,errors
        # Both tabs are still polling at teardown. Drain the current reads
        # before closing HTTPS sockets while the loopback host is writing.
        for p in (page,other):
            p.evaluate("async()=>{leaving=true;clearTimeout(timer);await wire}")
        assert not errors,errors
        peer.close()
        print('PASS',engine,'two browsers on one IP, expiration, pause, deletion, independent rights after restart')
    except Exception:
        print('Recent routes',requests[-14:],'errors',errors)
        print(page.locator('body').inner_text()[-830:])
        if page.locator('dialog[open]').count():
            print(page.locator('dialog[open]').inner_text()[-500:])
        page.screenshot(path=str(root/'build'/('failed-'+engine+'.png')))
        raise
    finally:
        ctx.close()
        server.shutdown()
        server.server_close()


def check_motion(page, lcd, wait, requests):
    """Exercise the real buttons, HTTP handler and controller with no physical HAL."""
    def key(name):
        return page.locator('[data-motion='+name+']')

    def press(name, until, hold=False):
        button=key(name)
        expect(button).to_be_enabled(timeout=6000)
        count=requests.count(('/ctl',200))
        button.click(delay=600 if hold else 40)
        wait('!motionPending && ('+until+')')
        wait("controlCheck?.done && controlCheck.confirmed")
        assert page.evaluate("Number.isInteger(controlCheck.applied)&&laterTick(live.board_ms,controlCheck.applied)")
        assert requests.count(('/ctl',200))==count+1, name

    page.set_viewport_size({'width':1366,'height':1170})
    wait('live.ops&1')
    lcd('smart')
    wait("live.start_op==='smart' && live.ops&4096")
    expect(key('shot')).to_contain_text('스마트 추출')
    press('shot',"live.act===1 && live.scr===2 && live.start_op==='smart'")
    press('shot','!live.act')
    lcd('brewing')
    wait("live.start_op==='brew' && live.ops&8192")
    expect(key('shot')).to_contain_text('브루잉')
    press('shot','live.brief?.st===1')
    expect(key('shot')).to_contain_text('브루잉 정지')
    press('shot','live.brief?.st===3')
    lcd('ready')
    wait('live.ops&1')
    for name in ('flush','hot','purge'):
        press(name,f"dose?.kind==='{name}' && live.aux?.kind==='{name}'")
        expect(key(name)).to_contain_text('정지')
        press(name,"!dose && !live.aux && !(live.ops&2)")
    for name in ('flush','hot','steam'):
        writes=requests.count(('/ctl',200))
        lcd(name)
        expect(key(name)).to_contain_text('정지')
        assert requests.count(('/ctl',200))==writes
        press(name,'!dose && !live.aux && !(live.ops&2)')
    press('shot','live.act===1')
    expect(key('shot')).to_contain_text('추출 정지')
    expect(key('shot')).to_be_enabled()
    expect(page.locator('#tare')).to_be_disabled()
    press('steam','live.act===1 && (live.ops&16)')
    expect(key('steam')).to_contain_text('스팀 정지')
    press('steam','live.act===1 && !(live.ops&16)')
    press('shot','!live.act && !(live.ops&2)')
    lcd('ready')
    wait('live.ops&1')
    writes=requests.count(('/ctl',200))
    lcd('shot')
    expect(key('shot')).to_contain_text('추출 정지')
    lcd('steam')
    expect(key('steam')).to_contain_text('스팀 정지')
    assert requests.count(('/ctl',200))==writes
    press('shot','live.act===4 && (live.ops&16)')
    press('steam','!live.act && !(live.ops&2)')
    lcd('ready')
    wait('live.ops&512')
    press('sheat','!live.steam && live.heat',True)
    press('sheat','live.steam && live.heat',True)
    press('heat','!live.heat && !live.steam',True)
    press('heat','live.heat && !live.steam && !(live.ops&1)',True)
    press('sheat','live.heat && live.steam && !(live.ops&4)',True)
    expect(key('shot')).to_be_disabled()
    expect(key('steam')).to_be_disabled()
    assert not any(path=='/ctl' and status!=200 for path,status in requests)


if __name__ == '__main__':
    if shots:shots.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium']:
            engine = getattr(pw,name)
            browser = engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            with subprocess.Popen([exe.resolve()], cwd=shots, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=None if os.getenv('PL_LCD_LOG') else subprocess.DEVNULL,
                                  env={**os.environ, 'PL_WEB_PIPE':'1'}) as lcd:
                try:
                    exercise(name,browser,lcd)
                finally:
                    lcd.stdin.close()
                    browser.close()
                    assert lcd.wait(timeout=5)==0
