"""Exercise prepared web pages or gzip assets from the built BIN over loopback. No real machine or commands."""
import gzip, math
from urllib.parse import parse_qsl, urlsplit
import json
from pathlib import Path
import re
import shutil
import sys
import threading
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tools'))
from primus_version import VERSION, OUTPUT
source_mode = __name__ != '__main__' or sys.argv[1:] == ['--source']
if source_mode:
    # Run after firmware.prepare() without invoking the ESP32 toolchain.
    web = ROOT/'build/diagnostic/naoken_fw/web'
    version = 'LCD simulator'
    pages = {'/a/'+name: gzip.compress((web/name).read_bytes(),mtime=0)
             for name in ('check.html','primus.html')}
else:
    image = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else next(OUTPUT.glob('*.bin')).read_bytes()
    version = re.search(rb'NKBUILD:(\d{8}_\d+_\d+_T)\0', image)[1].decode()
    pages = {}
    for m in re.finditer(b'\x1f\x8b\x08\x00\x00\x00\x00\x00', image):
        try:
            stream = zlib.decompressobj(31)
            data = stream.decompress(image[m.start():], 1024 * 1024)
            if not stream.eof:
                continue
            for name, marker in [('check', '머신 연결 확인'), ('primus', '로컬 대시보드')]:
                if marker.encode() in data:
                    pages['/a/'+name+'.html'] = image[m.start():len(image)-len(stream.unused_data)]
        except zlib.error:
            continue
assert len(pages) == 2
for page in pages.values():
    assert not re.search(rb'/a/(?:check|primus)\.html\?', gzip.decompress(page))
assert gzip.decompress(pages['/a/check.html']) == (ROOT/'firmware/check.html').read_bytes().replace(b'__PL_VERSION__',VERSION.encode()).replace(
    b'/*base.css*/',(ROOT/'firmware/dashboard/base.css').read_bytes()).replace(
    b'/*session.js*/',(ROOT/'firmware/dashboard/session.js').read_bytes()).replace(
    b'/*latency.js*/',(ROOT/'firmware/dashboard/latency.js').read_bytes()).replace(
    b'/*offline.js*/',(ROOT/'firmware/dashboard/offline.js').read_bytes())


# Serve the real icon, fonts, manifest and worker in UI regression tests.
import importlib.util
spec = importlib.util.spec_from_file_location('shell_assets', ROOT/'tools/pwa.py')
shell = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell)
assets = shell.assets()
if source_mode:
    # A stale prepared page cannot pass the current worker's integrity check.
    # Fail before starting a browser instead of timing out on offline setup.
    for path, data in pages.items():
        assert gzip.decompress(data) == assets[path.rsplit('/',1)[1]], (
            path + ' is stale. Regenerate the web sources with firmware.prepare() before testing.')
static_files = {'/a/'+name:(raw if name.endswith('.png') else gzip.compress(raw),shell.MIME[name].split(';')[0])
                for name,raw in assets.items() if not name.endswith('.html')}


class MockLCD(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body, status=200, mime='text/plain', cookie=None):
        compressed = isinstance(body, bytes)
        if not compressed:
            body = body.encode()
        self.send_response(status)
        if cookie:
            self.send_header('Set-Cookie', cookie+'; Path=/; HttpOnly; SameSite=Lax')
        if compressed and mime!='image/png':
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.server.posts += 1
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert self.path=='/ctl' and self.headers['X-NK-CSRF']=='d'*32 and 'nkm=ui' in self.headers['Cookie']
        assert self.headers['Origin']=='http://'+self.headers['Host'] and req['pl'] in (9,12)
        cmd=req['cmd']
        if req['pl']==12:
            assert list(req)==['pl','cmd','v']
            if cmd=='pick':
                assert req['v']==3
                self.server.selected=3
            elif cmd=='atare':
                assert self.server.edit and req['v'] in (0,1) and self.server.mode=='idle'
                self.server.tare_start=req['v']
                return self.send(json.dumps(dict(ok=True,cmd=cmd,code='saved',v=req['v'])))
            elif cmd=='preset':
                assert req['v']==2
                self.server.preset=2
            else:
                assert cmd=='tare' and req['v']==0
                self.server.tared=True
            return self.send(json.dumps(dict(ok=True,cmd=cmd,code='sent' if cmd=='tare' else 'selected',v=req['v'])))
        if cmd=='pset':
            assert req['v']==8 and 'tg' not in req and req['linear']==1 and req['s'].startswith('2.5,5,5,') and req['s'].endswith(',1,1,37')
            self.server.goal=37
        elif cmd=='bset':
            assert req['v']==2 and req['bt']==94 and req['bp']=='35,0,3,0;100,25,4,2.5'
            self.server.temp=94
        else:
            assert cmd=='probe' and req['key'] in ('shot','stop','heat','steam','brew')
        self.send(json.dumps(dict(ok=True,cmd=cmd,code='rx',v=req['v'],msg=req.get('key',''))))

    def do_GET(self):
        path = self.path.split('?')[0]
        cookies = self.headers.get('Cookie','')
        if path in static_files:
            data, mime = static_files[path]
            return self.send(data, mime=mime)
        if path in pages:
            return self.send(pages[path], mime='text/html')
        if path == '/pin':
            if self.path in ('/pin?v=012345&r=0','/pin?v=012345&r=1'):
                return self.send('OK', cookie='nkw=view'+('; Max-Age=86400' if self.path.endswith('1') else ''))
            return self.send('bad', 403)
        if path == '/logout':
            return self.send('OK', cookie='nkw=; Max-Age=0')
        if path == '/' and 'text/html' in self.headers.get('Accept',''):
            self.send_response(302)
            self.send_header('Location','/a/primus.html' if 'nkw=view' in cookies else '/a/check.html')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length','0')
            self.end_headers()
            return
        if path == '/session':
            if 'nkw=view' not in cookies:
                return self.send('{}',mime='application/json')
            return self.send(json.dumps(dict(dev=self.server.dev,fw=version,csrf='d'*32)),
                             mime='application/json',cookie='nkm=ui')
        # Pre-HTTPS firmware used with the optional loopback adapter.
        if path == '/' and 'nkw=view' in cookies:
            return self.send('<script>window.NK={dev:"'+self.server.dev+'",fw:"'+version+'",csrf:"'+'d'*32+'"}</script>',
                             mime='text/html', cookie='nkm=ui')
        if path=='/':
            # Like Naoken, return a login page with status 200 when not signed in.
            return self.send('<form id="f"></form>',mime='text/html')
        if 'nkm=ui' not in cookies:
            return self.send('auth',403)
        s=self.server
        query=dict(parse_qsl(urlsplit(self.path).query))
        def response(**data):
            self.send(json.dumps(data),mime='application/json')
        def pts(count):
            start=int(query.get('from','0'))
            if start>s.n: start=0
            rng=range(start,min(start+count,s.n))
            return {'from':start,'n':len(rng),'p':[round(min(880,40+j*8) - max(0,j-134)*1.8) for j in rng],
                    'f':[int(180+120*math.cos(j/45)) for j in rng],'w':[max(0,(j-40)*16) for j in rng],
                    'sp':[300 if j<55 else 900 for j in rng],'spk':[0]*len(rng)}
        if path=='/live':
            if s.failure:return self.send('offline',503)
            s.seq+=1
            return response(state=3,link_ok=s.link,act=int(s.mode in ('e','b')),scr=3 if s.mode in ('b','done') else 2 if s.mode in ('e','stop') else 1,
                pressure=0.25,flow=1.3,weight=35,sw=(0 if s.tared else 31.4) if s.ble else None,t_hw=96.6,t_gp=94.3,t_st=129,
                tgt_hw=97,tgt_gp=95,tgt_st=130,err=0,shot=s.shot,hist_n=s.n,tare_start=s.tare_start,zero_wait=0,
                pi_n=min(45,s.n) if s.mode in ('e','stop') else 0,pts=pts(40),seq=s.seq,
                prof='에티오피아 내추럴' if s.selected==8 else '클래식',phase=3,bt=93,scale=1,heat=1,steam=1,so=0,slp=0,rdy=1,sc='1;31,7,30,93,5',
                uptime_ms=120000+s.seq*400,setpoint=4,stop_reason='목표 도달')
        if path=='/info':
            return response(edit=int(s.edit),scale_link=2 if s.ble else 0,registered='BOOKOO Mini',scale_kind='Bookoo',scale_stage=6 if s.ble else 1,
                model=1,scale_error=0,battery=76 if s.ble else -1,viewers=1,tare_start=s.tare_start,frames=319 if s.tared else 318,age_ms=36,links=2,tare_ms=123 if s.tared else 0,tare_g=0 if s.tared else None)
        if path=='/prof':
            p=[dict(i=3,n='클래식',b=1,tg=40,mx=9,fl=0),dict(i=8,n='에티오피아 내추럴',b=0,tg=s.goal,mx=10,fl=0)]
            if 'i' not in query:return response(cur=s.selected,list=p,full=0,ctl=0)
            i=int(query['i'])
            # Editing slot 8 cannot alter a cached Classic recipe in slot 3.
            goal = s.goal if i == 8 else 40
            return response(**next(item for item in p if item['i']==i),pi=[1,0,2,1,4,0,2],
                m=10,k=0,sc=1,w=40,mlo=3,mhi=12,linear=int(i==8 and goal!=36),gt=30,g=[min(9,max(1,i/5)) for i in range(60)],gf=0,gb=[5,15],s=[[3 if i==3 or goal==36 else 2.5,5,1 if i==3 or goal==36 else 5,0,0,0],[9,25,2,1,1,goal]])
        if path=='/brew':
            if s.mode=='b':s.el+=0.4
            return response(cur=s.preset,ps=[dict(n=2,t=s.temp if i==2 else 90+i,g=[35,80+10*i],s=[0,25],f=[3,4],ri=[0,2.5],ro=[2.5,2.5]) for i in range(3)],
                st=1 if s.mode=='b' else 2 if s.mode=='done' else 0,i=0,el=s.el,got=125 if s.mode=='done' else s.el*4,
                sw=32,pour=int(s.mode=='b'),tc=93.4,left=[5,90],end='주입 완료')
        if path=='/shot':
            s.backfill+=1
            return response(**pts(200),hist_n=s.n,shot=s.shot,hz=10)
        if path=='/history':
            i=int(query['slot'])
            if i not in (0,11):return response(empty=True)
            d=dict(slot=i,seq=i+3,n=185,name='저장된 추출 '+str(i),duration=34,final=35.6,target=36,drop_ms=6100)
            if 'from' in query:
                j=int(query['from'])
                d.update({'from':j,'points':[[k*15,700,190,850,2] for k in range(j,min(185,j+160))]})
            return response(**d)
        return self.send('missing',404)
def run(browser, origin, server):
    page = browser.new_page(viewport={'width':375,'height':800})
    page.set_default_timeout(5000)
    errors = []
    page.on('pageerror',lambda e: (errors.append(str(e)),print(e)))
    page.route('**/*',lambda r: r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
    page.goto(origin+'/')
    expect(page).to_have_url(origin+'/a/check.html')
    def login(code):
        page.fill('#pin',code)
        page.click('#submit')
    expect(page.locator('#login')).to_be_visible()
    expect(page.locator('#diagnostics')).to_be_hidden()
    login('123456')
    expect(page.locator('#msg')).to_contain_text('PIN을 확인')
    login('012345')
    expect(page.locator('#count')).to_contain_text('2회')
    expect(page.locator('#pressure')).to_be_visible()
    expect(page.locator('#pressure')).to_have_text('0.25')
    expect(page.locator('#fw')).to_have_text(version)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.screenshot(path=str(ROOT/'build/diagnostic-example.png'),full_page=True)
    server.link = 0
    expect(page.locator('#link')).to_have_text('끊김')
    expect(page.locator('#app')).to_be_hidden()
    server.failure = True
    expect(page.locator('#msg')).to_contain_text('503')
    expect(page.locator('#pressure')).to_have_text('—')
    expect(page.locator('#login')).to_be_hidden()
    server.link, server.failure = 1, False
    expect(page.locator('#app')).to_be_visible()
    expect(page.locator('#app')).to_have_attribute('href','/a/primus.html')
    page.goto(origin+'/')
    expect(page).to_have_url(origin+'/a/primus.html')
    expect(page.locator('#status')).to_have_attribute('href','/a/check.html')
    expect(page.locator('#status')).to_contain_text('연결됨')
    expect(page.locator('.eyebrow').first).to_contain_text('LOCAL '+VERSION)
    expect(page.locator('#scale')).to_contain_text('76%')
    expect(page.locator('#selection')).to_contain_text('프리셋 2')
    expect(page.locator('#scale')).to_contain_text('31.4')
    assert '30s' in page.inner_text('#plot')
    page.screenshot(path=str(ROOT/'build/home12.png'),full_page=True)
    expect(page.locator('[data-probe=shot]')).to_be_disabled()
    expect(page.locator('#tare')).to_be_disabled()
    server.edit=True
    page.click('#tare')
    expect(page.locator('#tareMsg')).to_contain_text('0.0 g 수신 확인')
    expect(page.locator('#grams')).to_contain_text('0.0')
    assert server.posts==1
    page.locator('#home').screenshot(path=str(ROOT/'build/tare12.png'))
    page.click('nav [data-tab=device]')
    page.click('#signalTests summary')
    for key in ('shot','stop','heat','steam','brew'):
        page.click('[data-probe='+key+']')
        expect(page.locator('#ack')).to_contain_text('수신 확인')
    page.on('dialog',lambda d:d.accept())
    def tab(k):
        page.click('[data-tab='+k+']')
    tab('espresso')
    expect(page.locator('#detail')).to_contain_text('에티오피아 내추럴')
    page.click('#editE')
    page.click('.stageBar:last-child')
    page.fill('#tg','37')
    page.locator('#editor').screenshot(path=str(ROOT/'build/editor12.png'))
    page.click('.stageBar:first-child')
    page.fill('#r0_0','2.5')
    page.click('#save')
    expect(page.locator('#saved')).to_contain_text('다시 읽어 확인')
    page.click('#editE')
    page.click('.stageBar:last-child')
    page.fill('#tg','38')
    server.goal=39
    page.click('#save')
    expect(page.locator('#feedback')).to_contain_text('설정이 바뀌었습니다')
    assert server.posts==7
    page.click('#cancel')
    page.click('[data-profile="3"]')
    expect(page.locator('#detail')).to_contain_text('클래식')
    assert server.selected==8
    page.click('#applyE')
    expect(page.locator('#msgE')).to_contain_text('클래식 · 머신 선택 확인')
    expect(page.locator('#applyE')).to_be_disabled()
    assert server.selected==3
    page.locator('#espresso').screenshot(path=str(ROOT/'build/pick12.png'))
    tab('brew')
    expect(page.locator('#preset')).to_contain_text('125 g')
    page.click('[data-preset="2"]')
    expect(page.locator('#preset')).to_contain_text('135 g')
    page.click('#editB')
    page.fill('#bt','94')
    page.click('#save')
    expect(page.locator('#saved')).to_contain_text('다시 읽어 확인')
    assert server.preset==1
    page.click('#applyB')
    expect(page.locator('#msgB')).to_contain_text('프리셋 3 · 머신 선택 확인')
    expect(page.locator('#applyB')).to_be_disabled()
    tab('home')
    expect(page.locator('#selection')).to_contain_text('클래식')
    expect(page.locator('#selection')).to_contain_text('프리셋 3')
    tab('device')
    expect(page.locator('#deviceCards details[open]')).to_have_count(0)
    page.locator('#deviceCards summary').nth(1).click()
    expect(page.locator('#deviceCards .scaleBattery')).to_have_text('76%')
    expect(page.locator('#deviceCards')).to_contain_text('BOOKOO Mini')
    server.ble=False
    expect(page.locator('#deviceCards')).not_to_contain_text('76%')
    expect(page.locator("#tare")).to_be_disabled()
    server.ble=True
    server.mode='e';server.n=260
    expect(page.locator('#monitorFoot')).to_contain_text('260개')
    expect(page.locator('#tare')).to_be_disabled()
    assert server.backfill>=2
    expect(page.locator('#liveTraces .piKeys')).to_contain_text('4.5초')
    expect(page.locator('#temperaturePlot [data-line]')).to_have_count(3)
    assert page.evaluate("run.temps[0].join(',')==='25.9,96.6,94.3,129'")
    page.locator('#monitor').screenshot(path=str(ROOT/'build/espresso12.png'))
    server.n=265;server.shot+=1;server.mode='stop'
    expect(page.locator('#title')).to_have_text('최근 추출 결과')
    expect(page.locator('#monitorFoot')).to_contain_text('265개')
    page.wait_for_timeout(600)
    assert page.evaluate("""async()=>{
        let rows,shot
        await transaction(s=>{
            s.get('recent:shot').onsuccess=e=>{
                rows=e.target.result
                if(rows?.length)s.get(rows[0].key).onsuccess=e=>shot=e.target.result
            }
        },'readonly')
        return rows?.length===1&&shot?.points.length===265&&shot.piEnd===4.5
    }""")
    server.mode='b'
    expect(page.locator("#phase")).to_have_text("주입 중")
    expect(page.locator('#liveTraces .piKeys')).to_be_hidden()
    expect(page.locator('#temperaturePlot [data-line]')).to_have_count(3)
    page.wait_for_timeout(1250)
    server.mode='done'
    expect(page.locator('#title')).to_have_text('최근 추출 결과')
    expect(page.locator('#metrics')).to_contain_text('125.0')
    tab('history')
    expect(page.locator('#records button')).to_have_count(2)
    server.mode='idle'
    page.click('[data-source=machine]')
    expect(page.locator('#histMsg')).to_contain_text('저장 2건',timeout=12000)
    expect(page.locator('#record')).to_contain_text('185개')
    page.click('[data-record="1"]')
    expect(page.locator('#record')).to_contain_text('저장된 추출 0')
    for width in [320,390,1024]:
        page.set_viewport_size(dict(width=width,height=850))
        for k in ['home','espresso','brew','device','history']:
            tab(k)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,k)
    server.failure=True
    expect(page.locator('#offline')).to_be_visible(timeout=6000)
    server.failure=False
    expect(page.locator('#offline')).to_be_hidden(timeout=6500)
    page.reload()
    tab('history')
    expect(page.locator('#records button')).to_have_count(2)
    tab('home')
    # The mock keeps the previous tare timestamp and frame, even though its weight is zero.
    page.click('#tare')
    expect(page.locator('#tareMsg')).to_contain_text('0 g 수신 미확인',timeout=6500)
    assert server.posts==11 and not errors,(server.posts,errors)
    page.close()
    print('PASS', 'prepared pages' if source_mode else 'v'+VERSION+' BIN', 'unversioned URLs, PIN, scale + disconnect, profiles, 265-point shot, brew, machine history, local history, mobile, reconnect, receipt tests, profile writes, tare and both selection readbacks')
def init_mock(server):
    server.dev='ffeeddcc99887766'
    server.selected=8;server.preset=1;server.tared=False;server.tare_start=1
    server.edit=False;server.goal=36;server.temp=92
    server.ble=True;server.shot=0;server.seq=0;server.mode="idle";server.n=0;server.el=0;server.backfill=0
    server.posts, server.link, server.failure = 0,1,False

if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),MockLCD) as server:
        init_mock(server)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            run(browser,'http://127.0.0.1:'+str(server.server_port),server)
            browser.close()
        server.shutdown()
