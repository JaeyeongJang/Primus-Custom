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

root = Path(__file__).resolve().parents[1]
exe = Path(os.getenv('LCD_OBJECTS', root / 'build/host21')) / 'test21'


def exercise(engine, browser, proc):
    def line():
        raw = proc.stdout.readline()
        if not raw:
            raise RuntimeError('LCD test process exited')
        return raw.rstrip(b'\n').decode()

    address, pin, slot = line().split()
    lock = threading.Lock()
    ctx = browser.new_context(ignore_https_errors=True, viewport={'width': 820, 'height': 1100})
    page = ctx.new_page()
    page.set_default_timeout(10000)
    errors, requests = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('dialog', lambda d: d.accept())

    def wait(expr):
        for _ in range(120):
            if page.evaluate("Boolean("+expr+")"):
                return
            page.wait_for_timeout(100)
        raise AssertionError(expr)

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
        wait("connected && info?.edit && profiles && br && detail")
        assert page.evaluate("!locked() && br.ps.length===3 && profiles.list.length>=2")
        assert page.evaluate('info.sm_goals===3')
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
    except Exception:
        print('Recent routes',requests[-14:],'errors',errors)
        print(page.locator('body').inner_text()[-480:])
        raise
    finally:
        ctx.close()
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium']:
            engine = getattr(pw,name)
            browser = engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            with subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  env={**os.environ, 'PL_WEB_PIPE':'1'}) as lcd:
                try:
                    exercise(name,browser,lcd)
                finally:
                    lcd.stdin.close()
                    browser.close()
                    assert lcd.wait(timeout=5)==0
