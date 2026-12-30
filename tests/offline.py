"""Cold-start against an actual service worker and the loopback adapter. No LCD needed."""
import http.client
import json
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright, expect
from firmware import MockLCD, init_mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pwa'))
from serve import READ, make_server


# The dashboard always sends steam cursors, including on the first idle
# sample. Keep the optional older-firmware bridge's allowlist narrow.
live='/live?from=24&drive=17&di=26'
assert READ.fullmatch(live) and READ.fullmatch(live+'&tail=17&wi=0&wb=4294967295')
for extra in ['&wi=2','&wb=2','&wi=2&wb=-1','&wi=2&wb=0&cmd=stop','&tail=x','&tail=1&tail=2']:
    assert not READ.fullmatch(live+extra)


assert READ.fullmatch('/info?pack=0a123456789bcdef')
for suffix in ('','x'*16,'0'*15,'0'*17,'0'*16+'&cmd=stop'):
    assert not READ.fullmatch('/info?pack='+suffix)


class LCD(MockLCD):
    def do_GET(self):
        assert not self.path.startswith('/info?'),self.path
        return super().do_GET()

    def do_POST(self):
        if self.server.reject:
            self.server.posts+=1
            return self.send('invalid ack',503)
        return super().do_POST()


def exercise(pw, machine, proxy, profile):
    url=proxy.origin+'/a/primus.html'
    errors=[]
    def wait(expr):
        for _ in range(150):
            if p.evaluate("Boolean("+expr+")"):return
            p.wait_for_timeout(100)
        raise AssertionError((expr,p.locator("body").inner_text()[:550],errors))
    def launch(offline=False):
        ctx=pw.chromium.launch_persistent_context(profile,executable_path=shutil.which('chromium'),
            viewport={'width':375,'height':820},offline=offline)
        page=ctx.pages[0]
        page.set_default_timeout(14000)
        page.on('pageerror',lambda e: (errors.append(str(e)),print(e)))
        page.on('dialog',lambda d:d.accept())
        return ctx,page

    ctx,p=launch()
    p.goto(proxy.origin+'/a/check.html')
    assert p.request.get(proxy.origin+'/apple-touch-icon.png').body()==proxy.files['/a/apple-touch-icon.png']
    for dimension in (152,167,180,192,512):
        canonical=f'/a/apple-touch-icon-{dimension}x{dimension}.png' if dimension!=180 else '/a/apple-touch-icon.png'
        if dimension>180:
            canonical=f'/a/icon-{dimension}.png'
        assert p.request.head(proxy.origin+canonical).status==200
        for suffix in ('','-precomposed'):
            icon_url=proxy.origin+f'/apple-touch-icon-{dimension}x{dimension}{suffix}.png'
            head=p.request.head(icon_url)
            assert head.status==200 and head.headers['content-type']=='image/png'
            assert int(head.headers['content-length'])==len(proxy.files[canonical]) and not head.body()
            assert p.request.get(icon_url).body()==proxy.files[canonical]
    assert p.request.head(proxy.origin+'/live').status==404
    assert p.request.get(proxy.origin+'/apple-touch-icon-167x167.png.bak').status==404
    p.check('#remember')
    p.fill('#pin','012345')
    p.click('#submit')
    p.click('#app')
    wait('ready && cloud.length===2 && cloud.every(x=>x.points) && details.size===2 && br')
    assert p.evaluate("caches.keys().then(async ks=>(await (await caches.open(ks[0])).keys()).map(r=>new URL(r.url).pathname).sort())")==sorted(k for k in proxy.files if not k.endswith('sw.js'))
    ctx.close()

    ctx,p=launch(True)
    p.goto(url)
    wait('cloud.length===2')
    assert p.evaluate("""async()=>Promise.all([...document.querySelectorAll('link[rel=apple-touch-icon]')].map(async l=>{
      const img=new Image();img.src=l.href;await img.decode();return img.naturalWidth
    }))""")==[512,152,167,180]
    p.click('nav [data-tab=history]')
    expect(p.locator('#record')).to_contain_text('185개')
    assert p.locator('#record svg').count()
    p.screenshot(path=str(ROOT/"build/pwa-history.png"),full_page=True)
    p.click('[data-record="1"]')
    expect(p.locator('#record')).to_contain_text('저장된 추출 0')
    def edit(b=False,val='37'):
        p.click('nav [data-tab='+('brew' if b else 'espresso')+']')
        if b:p.click('[data-preset="2"]')
        p.click('#editB' if b else '#editE')
        if not b:
            p.fill('#r0_0','2.5')
            p.click('.stageBar:last-child')
        p.fill('#bt' if b else '#tg',val)
        p.click('#save')
        expect(p.locator('#editor')).to_be_hidden()
    for tab,k,title in [('espresso','E','새벽의 커피'),('brew','B','아침 브루잉')]:
        p.click('nav [data-tab='+tab+']')
        p.click('#new'+k)
        p.fill('#nm',title)
        p.click('#save')
        expect(p.locator('#editor')).to_be_hidden()
        expect(p.locator('#send'+k)).to_be_disabled()
        expect(p.locator('#saved')).to_contain_text(title)
        p.click('#machine'+k)
    assert p.evaluate('recipes.size===2 && !Object.keys(jobs).length')
    assert machine.posts==0
    edit(False,'36.5')
    edit()
    assert p.evaluate("""()=>{
      const j=Object.values(jobs).find(j=>!j.b)
      return j.req.linear===1 && j.expected.linear===1 &&
        j.req.s==='2.5,5,5,0,0,0;9,25,2,1,1,37'
    }""")
    edit(True,'94')
    # Restore a 0.20 draft, including the old manual weight field. Reopening it
    # keeps the other edits and requires confirmation of the final step.
    p.evaluate('''async()=>{
     const [key,j]=Object.entries(jobs).find(([,j])=>!j.b)
     await changeJob(key,j,{...j,req:{...j.req,tg:37}})
    }''')
    p.reload()
    wait('Object.keys(jobs).length===2 && recipes.size===2')
    wait("jobState(Object.values(jobs).find(j=>!j.b))==='review' && nextJob().b")
    expect(p.locator('#pending')).to_contain_text('자동 전송은 멈췄습니다.')
    expect(p.locator('[data-retry]')).to_have_count(0)
    edit()
    wait("Object.values(jobs).every(j=>jobState(j)==='waiting' && !('tg' in j.req))")
    p.click('nav [data-tab=espresso]')
    expect(p.locator('#detail')).to_contain_text('37.0 g')
    expect(p.locator('#applyE')).to_be_disabled()
    p.screenshot(path=str(ROOT/'build/pwa-offline.png'),full_page=True)
    ctx.set_offline(False)
    wait('connected && info?.edit===0')
    assert machine.posts==0
    machine.edit=True
    wait('Object.keys(jobs).length===0')
    assert machine.posts==2 and machine.goal==37 and machine.temp==94

    ctx.set_offline(True)
    wait('!connected')
    edit(True,'93')
    machine.dev='0123456789abcdef'
    ctx.set_offline(False)
    wait("problem==='different'")
    assert machine.posts==2
    machine.dev='ffeeddcc99887766'
    machine.temp=96
    expect(p.locator('#syncNow')).to_be_disabled()
    p.evaluate("window.dispatchEvent(new Event('online'))")
    wait("jobs.b2?.state==='conflict'")
    p.click("#pending summary")
    expect(p.locator("#pending table")).to_contain_text("96")
    assert machine.posts==2
    p.click('[data-discard]')
    wait('!jobs.b2')
    ctx.set_offline(True)
    wait('!connected')
    edit(True,'94')
    machine.reject=True
    ctx.set_offline(False)
    wait("jobs.b2?.state==='uncertain'")
    p.reload()
    wait("connected && info?.edit===1 && jobs.b2?.state==='uncertain'")
    p.wait_for_timeout(2400)
    assert machine.posts==3
    machine.reject=False
    p.click('nav [data-tab=home]')
    expect(p.locator('#autoTare')).to_have_attribute('aria-checked','true')
    p.click('#autoTare')
    wait('!sending && !live.tare_start && !info.tare_start')
    assert machine.posts==4 and not machine.tared and machine.tare_start==0
    p.click('#install summary')
    p.click('#eraseLocal')
    p.wait_for_url('**/check.html')
    ctx.set_offline(True)
    p.goto(url)
    wait('!!db && !!problem')
    assert p.evaluate('!owner && !cloud.length && !recipes.size && !Object.keys(jobs).length')
    assert not errors,errors
    ctx.close()


with ThreadingHTTPServer(('127.0.0.1',0),LCD) as machine, make_server('127.0.0.1:'+str(machine.server_port),port=0) as proxy:
    init_mock(machine)
    machine.reject=False
    for srv in (machine,proxy):
        threading.Thread(target=srv.serve_forever,daemon=True).start()
    for path,headers in [('/info',{'Host':'other'}),('/ctl',{'Origin':'http://other'}),('/logout',{'Sec-Fetch-Site':'cross-site'})]:
        c=http.client.HTTPConnection('127.0.0.1',proxy.server_port)
        c.request('POST' if path=='/ctl' else 'GET',path,headers=headers)
        assert c.getresponse().status==403
        c.close()
    for value in [None, -1, 2, '1', True]:
        c=http.client.HTTPConnection('127.0.0.1',proxy.server_port)
        c.request('POST','/ctl',body=json.dumps(dict(pl=12,cmd='atare',v=value)),
                  headers={'Content-Type':'application/json','Origin':proxy.origin,'X-NK-CSRF':'d'*32})
        assert c.getresponse().status==403
        c.close()
    assert not machine.posts
    with sync_playwright() as pw,tempfile.TemporaryDirectory() as profile:
        exercise(pw,machine,proxy,profile)
    proxy.shutdown()
    machine.shutdown()
print('PASS offline cold launch, graphs, espresso + brewing edits, LCD gate, reconnection, conflict, device swap, lost ACK, local erase')
