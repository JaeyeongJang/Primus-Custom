"""Use the packaged UI, a local TLS server and synthetic timings. No machine."""
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from firmware import MockLCD, init_mock

class TimedLCD(MockLCD):
    protocol_version='HTTP/1.1'

    def do_GET(self):
        if self.path=='/session':
            time.sleep(.65)
        if self.path.startswith('/live'):
            self.server.ports.append(self.client_address[1])
            if self.server.busy:
                self.server.busy-=1
                self.send_response(503)
                self.send_header('X-Primus-Busy','lcd')
                self.send_header('Content-Length','0')
                self.end_headers()
                return
            if self.server.spike:
                time.sleep(1.05)
                self.server.spike=False
        super().do_GET()

    def end_headers(self):
        if self.path.startswith('/live'):
            self.send_header('Server-Timing','lcd;dur=13, app;dur=4')
        super().end_headers()

with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(('127.0.0.1',0),TimedLCD) as server:
    init_mock(server)
    cert=Path(tmp)/'cert.pem'
    key=Path(tmp)/'key.pem'
    subprocess.run(['openssl','req','-new','-x509','-newkey','ec','-pkeyopt',
                    'ec_paramgen_curve:prime256v1','-nodes','-days','1',
                    '-subj','/CN=localhost','-keyout',key,'-out',cert],check=True)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert,key)
    server.socket=tls.wrap_socket(server.socket,server_side=True)
    server.ports=[];server.busy=1;server.spike=True
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        page=browser.new_page(ignore_https_errors=True,viewport={'width':360,'height':800})
        origin='https://127.0.0.1:'+str(server.server_port)
        page.goto(origin+'/a/check.html')
        page.fill('#pin','012345')
        page.click('#submit')
        expect(page.locator('#count')).to_contain_text('3회',timeout=8500)
        assert len(set(server.ports[:4]))==1,server.ports
        median,peak=map(int,page.inner_text('#range').removesuffix(' ms').split(' / '))
        assert median<500 and peak>=1000,(median,peak)
        expect(page.locator('#peak')).to_have_text('재요청 후 13 / 4 ms')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        # Freeze the diagnostic tab and confirm it no longer competes for HTTPS.
        page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))")
        n=len(server.ports)
        page.wait_for_timeout(950)
        assert len(server.ports)==n
        page.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        expect(page.locator('#count')).to_contain_text('4회')
        page.goto(origin+'/a/primus.html')
        expect(page.locator('#footer')).to_contain_text(' ms',timeout=6000)
        assert page.evaluate('rt<500'), 'session setup counted as live RTT'
        page.click('[data-tab="device"]')
        page.locator('#deviceCards summary').first.click()
        expect(page.locator('#deviceCards')).to_contain_text('13 / 4 ms')
        assert page.evaluate("""()=>{
            for(let i=1;i<=20;i++)liveTiming.record({ms:i,work:3,wait:2})
            return liveTiming.stats().range==='11 / 20 ms'
        }""")
        assert server.posts==0
        browser.close()
        print('PASS HTTPS connection reuse, busy retry, 1s spike, 20-sample window, hidden check and separate session time')
    server.shutdown()
