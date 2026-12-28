"""Exercise gzip assets from the built BIN over loopback. No real machine or commands."""
import gzip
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
image = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else next((ROOT/'build/release').glob('*.bin')).read_bytes()
version = re.search(rb'NKBUILD:(\d{8}_\d+_\d+_T)\0', image)[1].decode()
pages = {}
for m in re.finditer(b'\x1f\x8b\x08\x00\x00\x00\x00\x00', image):
    try:
        stream = zlib.decompressobj(31)
        data = stream.decompress(image[m.start():], 1024 * 1024)
        if not stream.eof:
            continue
        for name, marker in [('check', '머신 연결 확인'), ('primus', '로컬 추출실')]:
            if marker.encode() in data:
                pages['/a/'+name+'.html'] = image[m.start():len(image)-len(stream.unused_data)]
    except zlib.error:
        continue
assert len(pages) == 2
assert gzip.decompress(pages['/a/check.html']) == (ROOT/'firmware/check.html').read_bytes()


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
        if compressed:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.server.posts += 1
        self.send('', 405)

    def do_GET(self):
        path = self.path.split('?')[0]
        cookies = self.headers.get('Cookie','')
        if path in pages:
            return self.send(pages[path], mime='text/html')
        if path == '/pin':
            if self.path == '/pin?v=012345&r=0':
                return self.send('OK', cookie='nkw=view')
            return self.send('bad', 403)
        if path == '/logout':
            return self.send('OK', cookie='nkw=; Max-Age=0')
        if path == '/' and 'nkw=view' in cookies:
            return self.send('<script>window.NK={fw:"'+version+'",csrf:"'+'d'*32+'"}</script>',
                             mime='text/html', cookie='nkm=ui')
        if path == '/live' and 'nkm=ui' in cookies:
            if self.server.failure:
                return self.send('offline',503)
            x = dict(scr=1, link_ok=self.server.link, err=0, pressure=0.25, flow=0,
                     t_hw=28.2, t_gp=26.7, act=0, weight=0, ctl=0, hist_n=0)
            return self.send(json.dumps(x),mime='application/json')
        return self.send('missing',404)


def run(browser, origin, server):
    page = browser.new_page(viewport={'width':375,'height':800})
    page.set_default_timeout(5000)
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/*',lambda r: r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
    page.goto(origin+'/a/check.html?v=07')
    def login(code):
        page.fill('#pin',code)
        page.click('#submit')
    login('123456')
    expect(page.locator('#msg')).to_contain_text('PIN을 확인')
    login('012345')
    expect(page.locator('#count')).to_contain_text('2회')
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
    server.link, server.failure = 1, False
    login('012345')
    expect(page.locator('#app')).to_be_visible()
    page.click('#app')
    expect(page.locator('#connect')).to_have_text('127.0.0.1')
    expect(page.locator('#play')).to_be_disabled()
    expect(page.locator('#play')).to_have_text('읽기 전용')
    expect(page.locator('#phase')).to_have_text('연결됨')
    assert server.posts == 0 and not errors, (server.posts,errors)
    page.close()
    print('PASS BIN pages, PIN, live, link loss, HTTP failure, reconnect, graph, no POST')


with ThreadingHTTPServer(('127.0.0.1',0),MockLCD) as server:
    server.posts, server.link, server.failure = 0,1,False
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        run(browser,'http://127.0.0.1:'+str(server.server_port),server)
        browser.close()
    server.shutdown()
