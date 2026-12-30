"""A synthetic machine and an intercepted HTTPS relay. Never contact real services."""
import json
import os
import re
import shutil
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from dashboard_preview import HTML
from pwa import assets

ORIGIN = 'https://primus-00000000.local'
URL = ORIGIN + '/a/primus.html'
PRODUCTION = 'https://ondocoffee.kro.kr/api/primus/'
DEVELOP = 'https://develop-develop.ondocoffee.pages.dev/api/primus/'
API = DEVELOP if os.getenv('PRIMUS_ONDO_ENV') == 'develop' else PRODUCTION
OTHER = PRODUCTION if API == DEVELOP else DEVELOP
shell = assets()['primus.html'].decode()
assert "connect-src 'self' "+API+";" in shell and OTHER not in shell
assert ('ondocoffee 연동 · 개발 서버' in shell) == (API == DEVELOP)
assert '__PL_ONDO_' not in shell
# Use the real fetch and CSP for the relay, with every request intercepted.
assert "connect-src 'none';" in HTML
PAGE = HTML.replace("connect-src 'none';", "connect-src 'self' "+API+";").replace(
    'window.fetch=async(url,init={})=>{', '''const real=window.fetch.bind(window)
 window.fetch=async(url,init={})=>{
  if(url.startsWith("https:"))return real(url,init)''')
# The handoff is consumed separately by the ondocoffee developer.
doc=(Path(__file__).resolve().parents[1]/'ondo/Primus-OndoCoffee-Firestore.md').read_text()
pair,grant,example,ack,log=[json.loads(v) for v in re.findall(r"```json\n(.*?)\n```",doc,re.S)]
assert ack['shotKey']==example['shotKey']==log['primusShot']['shotKey']
assert pair['origin']==grant['origin'] and ack['source']==example['source']
TOKEN = 't'*48
CODE = 'a'*24


def exercise(engine):
    browser = engine.launch(executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path)
    page = browser.new_page(viewport={'width':820,'height':1180},has_touch=True)
    errors,requests,received=[],[],[]
    phase={'answer':'fail'}
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.on('dialog',lambda d:d.accept())
    def route(r):
        req=r.request
        if req.url == URL:
            return r.fulfill(body=PAGE,content_type='text/html;charset=utf-8')
        if not req.url.startswith(API):
            errors.append(req.url)
            return r.abort()
        h={'Access-Control-Allow-Origin':ORIGIN,'Access-Control-Allow-Headers':'content-type, authorization',
           'Access-Control-Allow-Methods':'POST, OPTIONS','Cache-Control':'no-store'}
        if req.method=='OPTIONS':return r.fulfill(status=204,headers=h)
        assert req.method=='POST' and req.headers.get('origin')==ORIGIN
        assert not any(k in req.headers for k in ('cookie','referer','x-csrf'))
        op=req.url[len(API):]
        requests.append(op)
        v=req.post_data_json
        if op=='pair':
            assert v=={'origin':ORIGIN,'code':CODE,'version':1}
            assert 'authorization' not in req.headers
            return r.fulfill(headers=h,json={'version':1,'origin':ORIGIN,'account':'테스트 계정','linkId':'l'*20,'token':TOKEN})
        assert req.headers['authorization']=='Bearer '+TOKEN
        if op=='unlink':return r.fulfill(headers=h,json={'revoked':True})
        assert op=='shots'
        assert set(v)==set(example) and all(len(row)==7 for row in v['points'])
        assert all(len(row)==4 for row in v['temperatures'])
        received.append(v)
        for sensitive in ('secret','ticket','csrf','owner','wifi','sessionId',TOKEN,CODE):
            assert sensitive not in json.dumps(v)
        if phase['answer']=='badack':return r.fulfill(headers=h,json={'saved':True,'shotKey':'wrong','source':v['source']})
        if phase['answer']=='fail':return r.fulfill(headers=h,status=503,json={})
        if phase['answer']=='denied':return r.fulfill(headers=h,status=403,json={})
        return r.fulfill(headers=h,json={'saved':True,'shotKey':v['shotKey'],'source':v['source']})
    page.route('**/*',route)
    page.set_default_timeout(10500)
    def wait(expr):
        page.wait_for_function('()=>!!('+expr+')')
    def open_ui():
        wait('connected&&db&&info&&owner&&live&&scan===20')
        page.click('nav [data-tab=device]')
        page.click('#ondo summary')
    def queued(n):
        if page.evaluate('ondo.linked()'):
            wait(f"$('ondoState').textContent.includes('대기 {n}건')")
        actual=page.evaluate("""api=>new Promise(ok=>{
          db.transaction('data').objectStore('data').count(IDBKeyRange.bound('ondo:job:'+api,'ondo:job:'+api+'\\uffff'))
          .onsuccess=e=>ok(e.target.result)
        })""",API)
        assert actual==n,(actual,n)
    page.goto(URL)
    open_ui()
    assert not requests and page.input_value('#ondoAddress')==ORIGIN
    # A cached shell from the other environment shares the machine's database.
    page.evaluate("""async other=>{
      await transaction(s=>{
        s.put({id:'other',owner,account:'other',token:'other'},'ondo:link:'+other)
        s.put({id:'other',body:{}},'ondo:job:'+other+'browser:local-123')
      })
      await ondo.reload()
    }""",OTHER)
    assert not page.evaluate('ondo.linked()')
    for width in [360,820]:
        page.set_viewport_size({'width':width,'height':1180})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth && $('ondo').scrollWidth <= $('ondo').clientWidth+1")
    page.fill('#ondoCode',CODE)
    page.click('#ondoConnect')
    wait('ondo.linked()')
    assert requests==['pair'] and not page.input_value('#ondoCode')
    print('PASS',engine.name,'explicit pairing, CSP and address')
    # A previously stored shot requires a deliberate send. A wrong ACK
    # cannot clear the queue. A retry must preserve every chart row.
    phase['answer']='badack'
    page.click('nav [data-tab=history]')
    page.click('#ondoSend')
    wait("$('recordNotice').textContent.includes('전송 대기')")
    page.click('nav [data-tab=device]')
    wait("$('ondoNotice').textContent.includes('전송 대기 중')")
    queued(1)
    phase['answer']='ok'
    page.click('#ondoRetry')
    queued(0)
    assert len(received)==2 and received[0]==received[1]
    received.clear()
    phase['answer']='fail'
    print('PASS',engine.name,'old record opt-in, wrong acknowledgement and retry')
    page.evaluate("""async()=>{
     window.rec={mode:'espresso',name:'추출 A',driveId:42,steamBoot:175,origin_ms:2000,
       time:Date.now(),ticket:'secret',connection:{wifi:'secret'},points:[[0,0,0,0],[25,9,2,35]],temps:[[1,91,90,170]],
       outcome:{stop_ms:25000,target_g:36,stop_g:35,status:'pending'}}
     rememberShot(rec);await saveHistory()
    }""")
    queued(0)
    page.evaluate("""async()=>{
     steamLog.unshift({boot:175,session:99,start_ms:2500,status:'ready',duration_ms:6000,
      driveIds:[42],points:[[0,175,175,0,4,'running',42],[6000,173,175,100,4,'ready',42]]})
     rec.outcome.status='stable';rec.outcome.settled_g=36.2;await saveHistory()
    }""")
    wait("$('ondoNotice').textContent.includes('전송 대기 중')")
    assert received[0]['weightG']==36.2 and len(received[0]['points'][0])==7
    assert received[0]['shotKey']=='espresso-175-42-2000'
    assert received[0]['steam']==[dict(offsetMs=500,durationMs=6000,points=[[0,175,175,0,4],[6000,173,175,100,4]])]
    queued(1)
    backup=page.evaluate('async()=>JSON.stringify(await exportBackup())')
    assert TOKEN not in backup and CODE not in backup and 'ondo:job:' not in backup
    phase['answer']='ok'
    page.reload()
    open_ui()
    wait('ondo.linked()')
    queued(0)
    wait("$('ondoState').textContent.includes('최근 전송')")
    assert received[0]==received[1]
    print('PASS',engine.name,'stable weight, no credentials, 503, reload and retry')
    page.evaluate("""async()=>{
     const item={slot:1,name:'A',revision:33,seq:2,duration:25,final:36,points:[[1,6,2,null,9,null]],flags:[0],
      shot_session:[175,42,2000]}
     await cacheItem('record:2',item)
    }""")
    wait("$('ondoState').textContent.includes('대기 1건')")
    queued(0)
    assert received[-1]['source']=='machine' and received[-1]['shotKey']==received[0]['shotKey']
    assert received[-1]['startedAtMs'] is None
    page.evaluate("""async()=>{
        clearTimeout(timer)
        info={...info,slots:[1,...Array(19).fill(0)],slot_rev:[42,...Array(19).fill(0)]}
        const old={slot:0,revision:41,seq:1,n:1,final:32,duration:25,name:'old',points:[[1,7,2,32,7,null]],flags:[0]}
        cloud=[old];source='machine';recIndex=0
        const before=get
        try{
          get=async url=>url.includes('from=')?{revision:42,seq:1,from:0,points:[[100,900,100,900,0]],w:[3600]}:
            {slot:0,revision:42,seq:1,n:1,final:36,duration:30,name:'new'}
          resetArchive();await archiveStep();await archiveStep()
        }finally{get=before}
    }""")
    assert page.evaluate('cloud[0].final===36&&cloud[0].points[0][3]===36')
    wait("$('ondoState').textContent.includes('대기 1건')")
    queued(0)
    print('PASS',engine.name,'shared session ID and reused slot refresh')
    phase['answer']='denied'
    page.evaluate("""async()=>{
     const b={mode:'brew',name:'B',steamBoot:175,driveId:43,origin_ms:20000,time:Date.now(),points:[[1,0,4,44]]}
     rememberShot(b);await saveHistory()
    }""")
    wait("$('ondoState').textContent.includes('연결 확인 필요')")
    assert received[-1]['mode']=='brew'
    queued(1)
    page.click('#ondoRemove')
    wait("$('ondoNotice').textContent.includes('연결을 해제')")
    queued(0)
    assert requests[-1]=='unlink' and page.evaluate('history.length>0&&!ondo.linked()')
    assert page.evaluate("""other=>new Promise(ok=>{
      db.transaction('data').objectStore('data').get('ondo:job:'+other+'browser:local-123')
      .onsuccess=e=>ok(e.target.result?.id==='other')
    })""",OTHER)
    assert not errors,errors
    print('PASS',engine.name,'brewing, 403 pauses, unlink clears outbox and preserves local record')
    browser.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['webkit','chromium']:
            exercise(getattr(pw,name))
