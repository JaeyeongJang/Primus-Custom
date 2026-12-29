"""Browser exercise for the PC helper. Only uses loopback HTTP fixtures."""
import sys,threading,json,shutil,http.client
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

# Legacy controls require an explicit loopback helper. Opening the demo in a
# loopback preview server must not silently turn it into a device controller.
demo = (Path(__file__).resolve().parents[1] / 'Primus-Local.html').read_text(encoding='utf8')
assert demo == server.bundle()
for marker in ("request('/session'", "request('/action'", "'btmp'", "'bgo'", "id=\"pin\""):
    assert marker not in demo, marker
    assert marker.encode() in server.pc_page(), marker

class Fake(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def send(self,v,token=None,mime='application/json'):
        r=(v if isinstance(v,str) else json.dumps(v)).encode()
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(r)))
        if token:self.send_header('Set-Cookie',token+'; Path=/; HttpOnly; SameSite=Lax')
        self.end_headers();self.wfile.write(r)
    def do_GET(self):
        s=self.server
        if self.path=='/favicon.ico':return self.send('')
        if self.path=='/pin?v=012345':return self.send('OK','nkw=view')
        assert 'nkw=view' in self.headers.get('Cookie','')
        if self.path=='/':return self.send('window.NK={csrf:"'+'d'*32+'"}','nkm=ui')
        assert 'nkm=ui' in self.headers['Cookie']
        if self.path=='/brew':
            if s.st==1:s.el+=.4
            return self.send(dict(st=s.st,el=s.el,got=round(s.el*4,2),cur=3 if s.p else 0,ps=[s.p]*4,ctl=1,pour=s.st==1))
        if self.path.startswith('/live?from='):
            l=dict(scr=3,act=int(s.st==1),pressure=1,flow=4,weight=12,mo=0,slp=0,err=0,ctl=1,link_ok=1,rdy=s.ready,paddle_mode=0)
            if s.esp:
                l.update(scr=2,act=int(s.esp==1),bt=93,prof='Classic',hist_n=3)
                if self.path.endswith('=0'):l.update(pts=dict(n=3,p=[0,501,899],w=[0,50,121],f=[0,201,288],**{'from':0}))
            return self.send(l)
        self.send_error(404)
    def do_POST(self):
        assert self.path=='/ctl' and self.headers['X-NK-CSRF']=='d'*32 and 'nkm=ui' in self.headers['Cookie']
        c=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        s=self.server
        op=c['cmd'];s.sent.append(op)
        if op=='btmp':
            rows=[list(map(float,r.split(','))) for r in c['bp'].split(';')]
            assert rows[0]==[40,0,4,0,2.5]
            s.p=dict(t=c['bt'],n=len(rows),**dict(zip(['g','s','f','ri','ro'],zip(*rows))))
        elif op=='bgo':
            assert c['confirm']==1 and s.ready
            s.st=1
        elif op=='bstop':s.st=3
        else:raise AssertionError(c)
        self.send(dict(ok=True,cmd=op))

def exercise(b,s,web):
    s.st=0;s.p=None;s.el=0;s.esp=0;s.sent=[];s.ready=1
    p=b.new_page()
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.set_default_timeout(5500)
    p.goto('http://127.0.0.1:'+str(web.server_port)+'/')
    p.click('#connect')
    p.fill('#ip','192.168.0.20')
    p.fill('#pin','012345');p.click('#ok')
    p.wait_for_selector('#connect.real')
    assert s.sent==[]
    p.click('#play');p.click('#ok')
    p.wait_for_selector('#play:has-text("실제 추출 시작"):enabled')
    assert s.sent==['btmp']
    p.click('#play');p.click('#ok');p.wait_for_selector('#warning:not(:empty)')
    assert s.sent==['btmp']
    p.check('#attend');s.ready=0;p.click('#ok')
    p.wait_for_timeout(300);assert s.sent==['btmp']
    s.ready=1;p.click('#ok')
    p.wait_for_selector('#play.stop');p.wait_for_timeout(1100)
    p.click('#play')
    p.wait_for_selector('#copy:enabled')
    assert s.sent==['btmp','bgo','bstop']
    p.click('#copy')
    v=p.evaluate("PrimusExchange.read(document.querySelector('#out').value)")
    assert v['source']=='machine' and v['plan']['rows'][0]==[40,0,4,0] and v['samples'][-1][3]>0
    p.click('#close')
    s.esp=1;p.wait_for_selector('#play.stop');s.esp=2
    p.wait_for_selector('#copy:enabled')
    p.click('#copy')
    v=p.evaluate("PrimusExchange.read(document.querySelector('#out').value)")
    assert v['mode']=='espresso' and v['samples'][-1]==[200,899,288,121],v
    assert not errors,errors
    p.close()
    print('PASS','helper',s.sent)
with ThreadingHTTPServer(('127.0.0.1',0),Fake) as s,ThreadingHTTPServer(('127.0.0.1',0),server.Handler) as web,sync_playwright() as pw:
    for srv in (s,web):threading.Thread(target=srv.serve_forever,daemon=True).start()
    b=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    client=http.client.HTTPConnection
    with patch('http.client.HTTPConnection',lambda ip,port,timeout:client('127.0.0.1',s.server_port,timeout=timeout)):
        exercise(b,s,web)
    b.close()
    s.shutdown();web.shutdown()
