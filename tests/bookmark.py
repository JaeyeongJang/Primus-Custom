"""Open the QR bookmark from a fresh browser with the HTTPS server stopped."""
import base64
import hashlib
import gzip
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from firmware import MockLCD, init_mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from pwa import MIME, assets

files=assets()


class Site(MockLCD):
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=='/a/sw.js' and not self.server.first_session_done:
            self.server.early_worker=True
        if path=='/pin':
            self.server.pin_requests+=1
        if path=='/live' and self.server.expired:
            return self.send('auth',403)
        if path=='/session':
            self.server.expired=False
            self.server.sessions+=1
            if self.server.sessions==1:
                time.sleep(.35)
                self.server.first_session_done=True
        if path.startswith('/a/') and path[3:] in files:
            name=path[3:]
            if name=='primus.html' and self.server.failures:
                self.server.failures-=1
                return self.send('busy',503)
            raw=files[name]
            return self.send(raw if name.endswith('.png') else gzip.compress(raw),mime=MIME[name].split(';')[0])
        super().do_GET()


def exercise(engine):
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),Site) as server:
        init_mock(server)
        server.failures=1
        server.first_session_done=server.early_worker=False
        server.pin_requests=server.sessions=0
        server.expired=False
        origin='https://127.0.0.1:'+str(server.server_port)
        check=origin+'/a/check.html'
        cert=Path(tmp)/'cert.pem'
        key=Path(tmp)/'key.pem'
        subprocess.run(['openssl','req','-new','-x509','-newkey','ec','-pkeyopt',
                        'ec_paramgen_curve:prime256v1','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',key,'-out',cert],check=True)
        spki=subprocess.check_output(['openssl','pkey','-in',key,'-pubout','-outform','der'])
        pin=base64.b64encode(hashlib.sha256(spki).digest()).decode()
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert,key)
        server.socket=tls.wrap_socket(server.socket,server_side=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        errors=[]
        def launch():
            ctx=engine.launch_persistent_context(Path(tmp)/'profile',
                executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path,
                args=['--ignore-certificate-errors-spki-list='+pin] if engine.name=='chromium' else [],
                ignore_https_errors=engine.name=='webkit',viewport={'width':390,'height':780})
            p=ctx.pages[0]
            p.set_default_timeout(10000)
            p.on('pageerror',lambda e:errors.append(str(e)))
            return ctx,p

        ctx,p=launch()
        p.goto(check)
        expect(p.locator('#cacheStatus')).to_contain_text('화면 저장 완료')
        assert server.failures==0 and server.first_session_done and not server.early_worker
        # Recover a missing dashboard while still on the connection page.
        assert p.evaluate("""async()=>{const c=await caches.open((await caches.keys())[0]);
          return c.delete('/a/primus.html')}""")
        p.reload()
        expect(p.locator('#cacheStatus')).to_contain_text('화면 저장 완료')
        assert p.evaluate("caches.match('/a/primus.html').then(Boolean)")
        p.check('#remember')
        p.fill('#pin','012345')
        p.click('#submit')
        expect(p.locator('#app')).to_be_visible()
        cookie=next(c for c in ctx.cookies() if c['name']=='nkw')
        assert cookie['httpOnly'] and cookie['expires']>0
        # Resume a suspended tab after the machine has dropped the short session.
        p.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))")
        server.expired=True
        sessions=server.sessions
        p.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        expect(p.locator('#count')).to_contain_text('2회')
        assert not server.expired and server.sessions==sessions+1
        expect(p.locator('#login')).to_be_hidden()
        p.evaluate("window.onpageshow({persisted:true})")
        expect(p.locator('#app')).to_be_visible()
        assert server.pin_requests==1
        p.click('#app')
        expect(p.locator('#syncState')).to_have_text('오프라인 사용 가능',timeout=25000)
        # Browser-supplied startup copies must match the original public
        # files byte for byte, even after a PIN and session have been used.
        actual=p.evaluate("""async()=>{
          const c=await caches.open((await caches.keys())[0]),out={}
          for(const req of await c.keys()){
            const bytes=await (await c.match(req)).arrayBuffer()
            const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
            out[req.url]=btoa(String.fromCharCode(...digest))
          }
          return out
        }""")
        assert actual=={origin+'/a/'+k:base64.b64encode(hashlib.sha256(v).digest()).decode()
                        for k,v in files.items() if k!='sw.js'},actual.keys()
        assert p.evaluate('cloud.length===2 && cloud.every(x=>x.points) && br!=null')
        # The first reconnect can complete between two Playwright polls.
        # Watch the real visibility transition before expiring the session.
        p.evaluate("""()=>{
          window.offlineNotice=''
          const el=document.getElementById('offline')
          const changes=new MutationObserver(()=>{
            if(el.hidden||!el.getClientRects().length)return
            window.offlineNotice=el.textContent
            changes.disconnect()
          })
          changes.observe(el,{attributes:true,attributeFilter:['hidden']})
        }""")
        sessions=server.sessions
        server.expired=True
        p.wait_for_function('()=>!!window.offlineNotice')
        assert '자동으로 다시 연결' in p.evaluate('offlineNotice')
        expect(p.locator('#status')).to_contain_text('연결됨')
        expect(p.locator('#offline')).to_be_hidden()
        assert not server.expired and server.sessions==sessions+1 and server.pin_requests==1
        p.go_back()
        expect(p.locator('#app')).to_be_visible()
        ctx.close()
        ctx,p=launch()
        p.goto(check)
        expect(p.locator('#app')).to_be_visible()
        expect(p.locator('#login')).to_be_hidden()
        assert server.pin_requests==1
        p.click('#exit')
        expect(p.locator('#msg')).to_contain_text('로그아웃했습니다')
        p.reload()
        expect(p.locator('#pin')).to_be_visible()
        assert not any(c['name']=='nkw' for c in ctx.cookies())
        assert server.pin_requests==1
        ctx.close()
        server.shutdown()
        server.server_close()

        # Wi-Fi stays online. Only the machine disappears.
        ctx,p=launch()
        p.goto(check)
        expect(p.locator('#cacheStatus')).to_contain_text('화면 저장 완료')
        expect(p.locator('#msg')).to_contain_text('다시 연결')
        expect(p.locator('#login')).to_be_hidden()
        p.click('#savedLink')
        expect(p.locator('#library')).to_be_visible()
        p.click('nav [data-tab=history]')
        expect(p.locator('#record')).to_contain_text('185개')
        assert p.locator('#record svg').count()
        for path in ['/a/check.html?v=19','/a/primus.html?v=19','/a/']:
            p.goto(origin+path)
            expect(p.locator('#savedLink' if 'check' in path else '#library')).to_be_visible()
        assert p.evaluate("navigator.onLine")
        assert p.evaluate("""async()=>{const c=await caches.open((await caches.keys())[0]);
          return (await c.keys()).map(r=>r.url).sort()}""")==sorted(
            origin+'/a/'+x for x in files if x!='sw.js')
        for path in ['/','/session','/live','/prof','/history?slot=0','/pin','/ctl']:
            assert p.evaluate("path=>fetch(path).then(()=>false,()=>true)",path)
        # Even if just the PIN page is evicted, retain access to the local library.
        assert p.evaluate('''async()=>{const c=await caches.open((await caches.keys())[0]);
          return c.delete('/a/check.html')}''')
        p.goto(check)
        expect(p.locator('#library')).to_be_visible()
        expect(p.locator('#retryInstall')).to_be_visible()
        p.click('nav [data-tab=history]')
        expect(p.locator('#record')).to_contain_text('185개')
        assert not errors,errors
        ctx.close()
        print('PASS',engine.name,'HTTPS bookmark, remember login, session expiry, logout, retry, cache repair, server-off restart, saved graph and API isolation')


with sync_playwright() as pw:
    for name in sys.argv[1:] or ['chromium']:
        exercise(getattr(pw,name))
