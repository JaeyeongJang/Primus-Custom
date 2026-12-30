"""Upgrade a cached 0.23 dashboard in-place on one mock origin; no hardware."""
import gzip
import hashlib
from http.server import ThreadingHTTPServer
from pathlib import Path
import re
import shutil
import sys
import threading
from unittest.mock import patch
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
import firmware as fw  # the adjacent loopback test module

root=Path(__file__).resolve().parents[1]
prior=root/'build/bridge/0.23/build/diagnostic/naoken_fw/web'
if not (prior/'sw.js').is_file():
    raise SystemExit('First prepare the original client with bash tests/lcd/compat_client.sh 0.23')
assets={'0.23':{p.name:p.read_bytes() for p in prior.iterdir() if p.is_file()}}
for ver in ['0.24','1.0']:
    with patch.object(fw.shell,'VERSION',ver):
        assets[ver]=fw.shell.assets()
for ver,files in assets.items():
    assert ('LOCAL '+ver).encode() in files['primus.html']
    assert not any(b'demoReview' in v for v in files.values())


class Updating(fw.MockLCD):
    def do_GET(self):
        name=urlsplit(self.path).path.removeprefix('/a/')
        files=assets[self.server.release]
        if name in files:
            body=files[name]
            mime=fw.shell.MIME[name].split(';')[0]
            if self.server.broken and name=='primus.html':
                body+=b'corrupt'
            try:
                return self.send(body if mime=='image/png' else gzip.compress(body), mime=mime)
            except (BrokenPipeError,ConnectionResetError):
                return
        super().do_GET()


def exercise(browser,s):
    origin='http://127.0.0.1:'+str(s.server_port)
    ctx=browser.new_context(locale='ko-KR')
    p=ctx.new_page()
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.set_default_timeout(20000)
    def wait(test):
        if 'await ' not in test:
            p.wait_for_function('()=>!!('+test+')')
            return
        for _ in range(200):
            if p.evaluate('async()=>!!('+test+')'):
                return
            p.wait_for_timeout(100)
        raise AssertionError(test)
    def check(ver):
        key='primus-ui-'+re.search(rb"cache=prefix\+'([0-9a-f]+)'",assets[ver]['sw.js'])[1].decode()
        wait(f"""(await caches.keys()).filter(k=>k.startsWith('primus-ui-')).join()==='{key}'""")
        assert p.evaluate("""async key=>{
          const names=(await (await caches.open(key)).keys()).map(x=>new URL(x.url))
          return names.length>5&&names.every(u=>u.pathname.startsWith('/a/')&&!u.search)
        }""",key)
        for file in ['primus.html','check.html','app.webmanifest']:
            actual=p.evaluate("""async file=>{
              const reply=await fetch('/a/'+file)
              if(!reply.ok)return reply.status
              const digest=await crypto.subtle.digest('SHA-256',await reply.arrayBuffer())
              return Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('')
            }""",file)
            assert actual==hashlib.sha256(assets[ver][file]).hexdigest(),(ver,file,actual)
    def idle():
        # Allow outstanding telemetry to finish before tearing down its page.
        p.evaluate("leaving=true;clearTimeout(timer)")
        wait('!busy')
    p.goto(origin+'/a/check.html')
    p.fill('#pin','012345')
    p.click('#submit')
    p.wait_for_selector('#app')
    p.goto(origin+'/a/primus.html')
    wait('connected&&db&&info&&ready&&navigator.serviceWorker.controller')
    check('0.23')
    expected=p.evaluate("""async()=>{
      const item={mode:'espresso',name:'스마트 추출',smart:true,steamBoot:912,driveId:8,origin_ms:32000,
        time:Date.now(),points:[[0,0,0,0,null,1],[.1,3,1.2,.9,null,1.8]],drive:[[100,'smart']],
        temps:[[.1,92,91,170]],end:'예측 정지',piSamples:0}
      history=[{...item,time:item.time+1,temps:[]},item]
      await saveHistory()
      steamLog=[{boot:912,session:1,start_ms:32000,driveIds:[8],time:item.time,points:[
          [0,175,175,0,5,'running',8],[6000,164,175,40,5,'recovering',8],[9000,175,175,10,5,'ready',null]
        ],status:'ready',duration_ms:6000,lastIndex:2}]
      await saveSteam()
      const out=[]
      for(const b of [false,true]){
        const title=b?'이전 브루잉':'이전 에스프레소'
        const r=await writeRecipe(undefined,{b,title,d:recipeData(b,template(b))})
        out.push(r)
      }
      return out
    }""")
    update="""async()=>{
      const r=await navigator.serviceWorker.getRegistration('/a/')
      const before=r.active
      try{await r.update()}catch{return false}
      const w=r.installing||r.waiting||r.active
      if(w===before)return false
      if(!['activated','redundant'].includes(w.state))await new Promise((resolve,reject)=>{
        const timeout=setTimeout(()=>reject(Error('update timeout')),18000)
        const check=()=>{
          if(['activated','redundant'].includes(w.state)){clearTimeout(timeout);resolve()}
        }
        w.addEventListener('statechange',check)
        check()
      })
      return w.state==='activated'
    }"""
    for target in ('0.24','1.0'):
        s.release=target
        if target=='0.24':
            s.broken=True
            assert not p.evaluate(update)
            # A bad public page cannot replace the active registration.
            check('0.23')
            s.broken=False
        if target=='1.0':
            # First alert comes only after the active public worker reports
            # the desired version. Leave the current dashboard untouched.
            p.evaluate("checkPrimusUpdate('1.0')")
            wait("!$('applySite').hidden && $('siteMessage').textContent.includes('1.0')")
            reasons=p.evaluate("""()=>{
              const label=()=>$('siteMessage').textContent,apply=$('applySite')
              const ready=label(),seen=[]
              const base=live,before=result
              function check(suffix){
               updateSiteButton()
               if(apply.disabled!==!!suffix||label()!==(ready+(suffix?' · '+suffix+' 적용 가능':'')))throw Error(label())
               seen.push(label())
              }
              try{
               live={...live,zero_wait:0,ops:0,scr:1,act:1,steam_elapsed_s:-1}
               check('추출 종료 후')
               live.steam_elapsed_s=1;check('추출·스팀 종료 후')
               live.act=4;check('스팀 종료 후')
               live.act=2;live.steam_elapsed_s=-1;check('물흘리기 종료 후')
               live.act=3;check('온수 종료 후')
               live.act=0;live.scr=3;live.brief={st:1};check('브루잉 종료 후')
               live.scr=1;result={outcome:{status:'pending'}};check('최종 무게 확인 후')
               result=before;sending=true;check('저장·전송 완료 후')
               sending=false;motionPending='stop';check('머신 응답 확인 후')
               motionPending=''
               showDialog($('editor'));check('창을 닫은 후')
               closeDialog($('editor'));check('')
              }finally{
               live=base;result=before;sending=false;motionPending=''
               updateSiteButton()
              }
              return seen
            }""")
            assert len(reasons)==11 and len(set(reasons))==11
        else:
            assert p.evaluate(update),target
        check(target)
        # Installing the next worker must not navigate a user away from an edit.
        assert 'LOCAL '+target not in p.locator('#home .eyebrow').first.text_content()
        if target=='1.0':
            p.click('#applySite')
            wait("document.querySelector('#home .eyebrow')?.textContent.includes('LOCAL 1.0')")
        else:
            idle()
            p.reload()
        wait('ready&&connected&&info&&history.length===1&&recipes.size===2')
        assert 'LOCAL '+target in p.locator('#home .eyebrow').first.text_content()
        assert p.evaluate("""async expected=>{
          const r=history[0]
          if(!await loadGraphs(neededGraphs(r)))return false
          const old=exportShot(r)
          return r.temps[0][1]===92&&r.points[1][3]===.9&&old.steam.length===1&&
           old.steam[0].duration_ms===6000&&old.smart_analysis.weight_error_g===null&&
           expected.every(v=>equal(recipes.get(v.id),v))
        }""",expected)
        assert s.posts==0 and not errors,(s.posts,errors)
        print('PASS',browser.browser_type.name,target,'session, 2 profile types, duplicate repair, linked steam, older smart data, no commands')
    idle()
    s.shutdown()
    s.server_close()
    p.goto(origin+'/a/primus.html')
    wait('ready&&db&&recipes.size===2&&history.length===1&&!connected')
    assert 'LOCAL 1.0' in p.locator('#library .eyebrow').text_content()
    check('1.0')
    assert s.posts==0 and not errors,(s.posts,errors)
    print('PASS',browser.browser_type.name,'offline after power off, both public pages and manifest verified')
    ctx.close()


with sync_playwright() as pw:
    for name in sys.argv[1:] or ('chromium',):
        with ThreadingHTTPServer(('127.0.0.1',0),Updating) as server:
            fw.init_mock(server)
            server.release='0.23'
            server.broken=False
            threading.Thread(target=server.serve_forever,daemon=True).start()
            engine=getattr(pw,name)
            browser=engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            try:
                exercise(browser,server)
            finally:
                browser.close()
                server.shutdown()
