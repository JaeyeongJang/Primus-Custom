"""Count actual browser requests to a slow, indexed, RAM-only mock LCD."""
import json
import shutil
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs

from playwright.sync_api import expect,sync_playwright

from firmware import MockLCD, init_mock


class IndexedLCD(MockLCD):
    def send(self, body, *args, **kwargs):
        if urlsplit(self.path).path=='/info' and isinstance(body,str) and body.startswith('{'):
            values=json.loads(body)
            values['slots']=[3]+[0]*10+[14]+[0]*8
            body=json.dumps(values)
        return super().send(body, *args, **kwargs)

    def dispatch(self, handler):
        s=self.server
        if self.path.startswith('/a/'):
            return handler()
        with s.lock:
            s.concurrent+=1
            s.peak=max(s.peak,s.concurrent)
            s.calls.append(self.path)
        try:
            if self.path.startswith('/live') and s.hold:
                s.hold=False
                s.waiting.set()
                # Hold a live read while the user taps a command.
                assert s.release.wait(3)
            handler()
        finally:
            with s.lock:
                s.concurrent-=1

    def do_GET(self):
        self.dispatch(super().do_GET)

    def do_POST(self):
        self.dispatch(super().do_POST)


with ThreadingHTTPServer(('127.0.0.1',0),IndexedLCD) as s, sync_playwright() as pw:
    init_mock(s)
    s.edit=True
    s.concurrent=s.peak=0
    s.lock=threading.Lock()
    s.calls=[]
    s.hold=False
    s.waiting=threading.Event()
    s.release=threading.Event()
    threading.Thread(target=s.serve_forever,daemon=True).start()
    origin='http://127.0.0.1:'+str(s.server_port)
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    page=browser.new_page(viewport=dict(width=390,height=845))
    page.set_default_timeout(14000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.context.add_cookies([dict(name='nkw',value='view',url=origin)])
    page.goto(origin+'/a/primus.html')
    expect(page.locator('#syncState')).to_have_text('오프라인 사용 가능',timeout=20000)
    history=[parse_qs(urlsplit(v).query) for v in s.calls if v.startswith('/history')]
    assert [int(v['slot'][0]) for v in history if 'from' not in v]==[0,11],history
    assert len(history)==6 and page.evaluate("cloud.every(x=>x.points.length===185)")
    before=len(s.calls)
    page.click('#syncNow')
    expect(page.locator('#syncState')).to_have_text('오프라인 사용 가능',timeout=12000)
    assert not [v for v in s.calls[before:] if v.startswith('/history')],s.calls[before:]
    page.click('nav [data-tab=device]')
    page.click('#signalTests summary')
    s.hold=True
    assert s.waiting.wait(3)
    page.click('[data-probe=shot]')
    page.wait_for_timeout(120)
    assert s.posts==0,'A command raced a live sample'
    s.release.set()
    expect(page.locator('#ack')).to_contain_text('수신 확인')
    assert s.posts==1 and s.peak==1,(s.peak,s.calls)
    page.click('nav [data-tab=home]')
    page.evaluate("""()=>{
        window.plotChanges=0
        new MutationObserver(()=>plotChanges++).observe(document.querySelector('#plot'),{childList:true})
    }""")
    page.wait_for_timeout(1200)
    assert page.evaluate('plotChanges===0') and not errors,errors
    browser.close()
    s.shutdown()
    print('PASS 2/20 history headers, 4 point pages, 0 unchanged history reads, one API at a time, no idle SVG redraws')
