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
  if(url.startsWith("https:"))return real(url,init)
  if(localStorage.powerOff)throw Error('offline')''')
# Expose only the pure serializer in this intercepted test page.
PAGE = PAGE.replace('return {restore,reload,refresh,linked,stop', 'return {requestBody,restore,reload,refresh,linked,stop')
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
    edits,pulls=[],[]
    remote={'version':1,'tag':'initial','changes':[]}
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
        if op in ('edit-shot','sync-shots'):
            assert len(req.post_data_buffer)<=4096
            assert all(len(k)<=96 for k in (v['keys'] if op=='sync-shots' else [v['shotKey']]))
        if op=='pair':
            assert v=={'origin':ORIGIN,'code':CODE,'version':1}
            assert 'authorization' not in req.headers
            return r.fulfill(headers=h,json={'version':1,'origin':ORIGIN,'account':'테스트 계정','linkId':'l'*20,'token':TOKEN})
        assert req.headers['authorization']=='Bearer '+TOKEN
        if op=='unlink':return r.fulfill(headers=h,json={'revoked':True})
        if op=='sync-shots':
            pulls.append(v)
            assert v['version']==1 and 0<len(v['keys'])<=20 and set(v)<=set(['version','keys','tag'])
            if phase['answer']=='blocked':return r.fulfill(headers=h,status=412,json={})
            changes=[] if remote['tag']==v.get('tag') else remote['changes']
            return r.fulfill(headers=h,json={**remote,'changes':changes})
        if op=='edit-shot':
            assert set(v)=={'op','version','shotKey'}|({'name'} if v['op']=='rename' else set())|({'base'} if 'base' in v else set())
            edits.append(v)
            if phase['answer']=='conflict':
                remote.update(tag='v6',changes=[dict(shotKey=v['shotKey'],op='rename',name='계정 우선',rev='r5')])
                return r.fulfill(headers=h,status=409,json={})
            if phase['answer']=='blocked':return r.fulfill(headers=h,status=412,json={})
            if phase['answer']=='fail':return r.fulfill(headers=h,status=503,json={})
            return r.fulfill(headers=h,json={'edited':True,'op':v['op'],'shotKey':v['shotKey']})
        assert op=='shots'
        assert set(v)==set(example) and all(len(row)==7 for row in v['points'])
        assert all(len(row)==4 for row in v['temperatures'])
        assert all(set(w)=={'offsetMs','durationMs','points'} and all(len(row)==5 for row in w['points'])
                   for w in v['steam'])
        assert not {'drive','diagnostics','drivePartial','connection','outcome','runoff','flags','pump_cmd_pct'} & v.keys()
        assert '987654321' not in json.dumps(v)
        received.append(v)
        if phase['answer']=='reject-one' and v['shotKey']=='espresso-177-201-3000':
            return r.fulfill(headers=h,status=400,json={})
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
    # Synthetic padding exercises UTF-8 byte limits independently of the
    # shorter server-issued revision/tag values. No boundary probe is sent.
    assert page.evaluate("""()=>{
      const id='local-'+'1'.repeat(90)
      const check=(route,body)=>{
        try{return new TextEncoder().encode(ondo.requestBody(route,body)).length}
        catch(e){return e.status}
      }
      return ['edit-shot','sync-shots'].map(route=>{
        const body=k=>route==='edit-shot'?{version:1,op:'rename',shotKey:k,name:'한글',base:''}:
          {version:1,keys:[k],tag:''}
        const v=body(id),field=route==='edit-shot'?'base':'tag'
        v[field]='가'.repeat(1000)
        v[field]+='x'.repeat(4096-check(route,v))
        return [check(route,v),check(route,{...v,[field]:v[field]+'x'}),check(route,body(id+'1'))]
      })
    }""")==[[4096,413,400]]*2
    print('PASS',engine.name,'both request limits, 96/97 characters and 4096/4097 UTF-8 bytes')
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
    assert requests[0]=='pair' and set(requests)<={'pair','sync-shots'} and not page.input_value('#ondoCode')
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
    wait("ondo.status(history[0])==='retry'")
    phase['answer']='ok'
    page.click('#ondoRetry')
    queued(0)
    wait("ondo.status(history[0])==='sent'")
    page.click('nav [data-tab=history]')
    wait("$('ondoSend')?.disabled&&$('ondoSend').textContent.includes('전송 완료')")
    page.click('#shotFilter summary')
    page.select_option('#syncFilter','sent')
    assert page.locator('#records button').count()==1
    page.click('#clearFilters')
    page.click('nav [data-tab=device]')
    assert len(received)==2 and received[0]==received[1]
    received.clear()
    phase['answer']='fail'
    print('PASS',engine.name,'old record opt-in, wrong acknowledgement and retry')
    page.evaluate("""async()=>{
     window.rec={mode:'espresso',name:'추출 A',driveId:42,steamBoot:175,origin_ms:2000,
       time:Date.now(),ticket:'secret',connection:{wifi:'secret'},points:[[0,0,0,0],[25,9,2,35,9,null,34.8,987654321,9,'before_drop']],
       smart:true,temps:[[1,91,90,170,987654321]],diagnostics:[[0,987654321]],drivePartial:true,
       drive:[[0,'smart',9,null,987654321,987654321]],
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
    assert received[0]['weightG']==36.2 and received[0]['points'][-1]==[25,9,2,35,9,None,34.8]
    assert received[0]['methods']==['smart'] and received[0]['partial'] is False
    assert page.evaluate("rec.drivePartial && rec.diagnostics[0][1]===987654321 && rec.points[1].length===10")
    assert received[0]['shotKey']=='espresso-175-42-2000'
    assert received[0]['steam']==[dict(offsetMs=500,durationMs=6000,points=[[0,175,175,0,4],[6000,173,175,100,4]])]
    queued(1)
    backup=page.evaluate('async()=>JSON.stringify(await exportBackup())')
    assert TOKEN not in backup and CODE not in backup and 'ondo:job:' not in backup
    # Simulate a pending entry with extra local-only data. Reload must never
    # send it, even if the entry bypassed the current enqueue code.
    page.evaluate("""api=>transaction(s=>{
      const q=s.openCursor(IDBKeyRange.bound('ondo:job:'+api,'ondo:job:'+api+'\\uffff'))
      q.onsuccess=()=>{
        const c=q.result,v=c.value
        v.body.diagnostics=[[987654321]]
        v.body.points[0].push(987654321)
        v.body.temperatures[0].push(987654321)
        v.body.steam[0].diagnostics={secret:987654321}
        v.body.steam[0].points[0].push(987654321)
        c.update(v)
      }
    })""",API)
    phase['answer']='ok'
    page.reload()
    open_ui()
    wait('ondo.linked()')
    queued(0)
    wait("$('ondoState').textContent.includes('최근 전송')")
    assert received[0]==received[1]
    assert page.evaluate("history.filter(r=>ondo.status(r)==='sent').length===2")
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
    # Browser-only actions work when the LCD is offline. A failed permission
    # check leaves the same change queued without blocking ordinary uploads.
    phase['answer']='blocked'
    page.click('#demoOnline')
    wait('!connected')
    page.click('nav [data-tab=history]')
    page.click('[data-source=machine]')
    assert not page.locator('#deleteRecord,#renameRecord').count()
    page.click('[data-source=local]')
    wait("history.some(r=>r.driveId===42&&r.steamBoot===175)")
    idx=page.evaluate("history.findIndex(r=>r.driveId===42&&r.steamBoot===175)")
    page.click('[data-record="'+str(idx)+'"]')
    wait("$('record')._record?.driveId===42")
    page.click('#backups summary')
    for w in (320,390,768,781,820,1024):
        page.set_viewport_size({'width':w,'height':1180})
        assert page.evaluate("""()=>{
          const row=buttons=>buttons.every(b=>b.offsetTop===buttons[0].offsetTop&&
            b.offsetHeight===buttons[0].offsetHeight&&b.scrollWidth<=b.clientWidth+1)
          const edits=[$('renameRecord'),$('deleteRecord')]
          const footer=[...$('record').querySelectorAll('.detailActions button')]
          return row(edits)&&edits[0].offsetTop<$('record').querySelector('h2').offsetTop&&
            row([$('backupDownload'),$('backupChoose')])&&footer.length===3&&
            footer[0].hasAttribute('data-from-shot')&&footer[1].dataset.save==='json'&&footer[2].id==='ondoSend'&&
            row(innerWidth<=530?footer.slice(1):footer)&&document.documentElement.scrollWidth<=innerWidth
        }"""),(engine.name,w)
    page.set_viewport_size({'width':820,'height':1180})
    page.click('#backups summary')
    page.click('#renameRecord')
    page.fill('#recordName','   ')
    page.click('#saveRecord')
    assert page.locator('#recordEditor').is_visible()
    name='새벽 <커피> & 36g'
    page.fill('#recordName',name)
    page.click('#saveRecord')
    wait("!$('recordEditor').open")
    assert name in page.locator('#record h2').first.text_content()
    assert name in page.locator('#records').text_content()
    page.click('nav [data-tab=device]')
    wait("$('ondoNotice').textContent.includes('편집을 허용')")
    queued(1)
    assert len(edits)==1
    n=len(pulls)
    page.evaluate("window.dispatchEvent(new Event('online'))")
    page.wait_for_timeout(550)
    assert len(pulls)==n and len(edits)==1
    phase['answer']='ok'
    page.click('#ondoRetry')
    queued(0)
    assert 'tag' not in pulls[-1]
    assert edits==[{'version':1,'shotKey':'espresso-175-42-2000','op':'rename','name':name}]*2
    page.reload()
    open_ui()
    wait('ondo.linked()')
    page.click('nav [data-tab=history]')
    page.click('[data-source=local]')
    page.locator('#records button',has_text=name).click()
    wait("$('record')._record?.driveId===42")
    assert page.evaluate("$('record')._record.originalName==='추출 A'&&isSmart($('record')._record)")
    phase['answer']='fail'
    page.evaluate("window.deletedKey=graphHeads.get($('record')._record).key")
    page.click('#deleteRecord')
    wait("!history.some(r=>r.driveId===42&&r.steamBoot===175)")
    assert page.evaluate("""async()=>{
        let ok=false
        await transaction(s=>s.get(deletedKey).onsuccess=e=>ok=!e.target.result,'readonly')
        return ok
    }""")
    page.click('nav [data-tab=device]')
    wait("$('ondoNotice').textContent.includes('전송 대기 중')")
    queued(1)
    phase['answer']='ok'
    page.reload()
    open_ui()
    wait('ondo.linked()')
    queued(0)
    assert edits[-2:]==[{'version':1,'shotKey':'espresso-175-42-2000','op':'delete'}]*2
    assert page.evaluate("!history.some(r=>r.driveId===42&&r.steamBoot===175)")
    print('PASS',engine.name,'offline rename, per-link approval, local delete and cloud retry')
    # Simulate eviction of an older record, then cold-launch with no machine.
    # These pre-link rows must not be uploaded during this test.
    before=(len(edits),len(received))
    page.evaluate("""async()=>{
      const t=Date.now()-100000
      const rows=Array.from({length:21},(_,i)=>({name:'shot '+i,mode:'espresso',
        steamBoot:175,driveId:i+1,origin_ms:2000,time:t+i,points:[[0,0,0,0],[1,2,3,4]]}))
      await storeGraphs('shot',rows.slice(0,20))
      await storeGraphs('shot',rows.slice(20))
      localStorage.powerOff='1'
    }""")
    def key(i):return f'espresso-175-{i+1}-2000'
    name='원격 <이름> & 커피'
    remote.update(tag='v2',changes=[dict(shotKey=key(20),op='rename',name=name,rev='r1'),
                                     dict(shotKey=key(18),op='delete'),dict(shotKey=key(17),op='delete')])
    page.reload()
    wait("!connected&&problem&&history.length===18&&history[0].name.startsWith('원격')")
    assert set(pulls[-1]['keys'])=={key(i) for i in range(1,21)}
    assert not page.evaluate("history.some(r=>[1,18,19].includes(r.driveId))")
    page.click('nav [data-tab=history]')
    page.click('[data-source=local]')
    wait("$('record')._record?.name===history[0].name")
    assert name in page.locator('#records').text_content()
    assert page.evaluate("history[0].points[1][3]===4&&history[0].originalName==='shot 20'")
    assert before==(len(edits),len(received))
    remote['changes']=remote['changes'][:1]
    n=len(pulls)
    page.reload()
    wait("!connected&&problem&&history.length===18&&history[0].name.startsWith('원격')")
    page.wait_for_timeout(650)
    assert len(pulls)>n and len(pulls[-1]['keys'])==18 and key(0) not in pulls[-1]['keys']
    page.evaluate("window.dispatchEvent(new Event('online'))")
    page.wait_for_timeout(500)
    assert pulls[-1].get('tag')=='v2'
    remote.update(tag='v3',changes=[dict(shotKey=key(20),op='rename',name='복귀 변경',rev='r2')])
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    wait("history[0].name==='복귀 변경'")
    # A malicious or stale response cannot import an evicted key or delete another row.
    remote.update(tag='v4',changes=[dict(shotKey=key(20),op='delete'),dict(shotKey=key(0),op='rename',name='expired',rev='r3')])
    page.click('nav [data-tab=device]')
    page.click('#ondo summary')
    page.click('#ondoRetry')
    wait("$('ondoNotice').textContent.includes('확인하지 못했')")
    assert page.evaluate("history[0].name==='복귀 변경'&&history.length===18")
    assert before==(len(edits),len(received))
    # A concurrent cloud rename beats a queued edit from before that revision.
    phase['answer']='fail'
    page.click('nav [data-tab=history]')
    page.click('#renameRecord')
    page.fill('#recordName','수정 대기')
    page.click('#saveRecord')
    wait("history[0].name==='수정 대기'")
    page.click('nav [data-tab=device]')
    wait("$('ondoNotice').textContent.includes('전송 대기 중')")
    assert edits[-1]['base']=='r2'
    queued(1)
    phase['answer']='ok'
    remote.update(tag='v5',changes=[dict(shotKey=key(20),op='rename',name='계정에서 변경',rev='r4')])
    page.click('#ondoRetry')
    wait("history[0].name==='계정에서 변경'")
    queued(0)
    assert len(edits)==before[0]+1
    print('PASS',engine.name,'new account rename wins over stale pending name')
    page.evaluate("delete localStorage.powerOff")
    page.reload()
    open_ui()
    wait('ondo.linked()')
    print('PASS',engine.name,'machine off, edit-only sync, 21st eviction, no refill, no echo, stale response')
    # Warm the cache, then verify that both manual and conflict pulls omit tag.
    page.wait_for_timeout(550)
    n=len(pulls)
    page.click('#ondoRetry')
    page.wait_for_timeout(600)
    assert len(pulls)>n and 'tag' not in pulls[-1]
    phase['answer']='conflict'
    n=len(edits)
    page.evaluate("async()=>editRecord(history[0],ondo.editTarget(),'충돌')")
    wait("history[0].name==='계정 우선'")
    queued(0)
    assert len(edits)==n+1 and edits[-1]['base']=='r4' and 'tag' not in pulls[-1]
    print('PASS',engine.name,'manual check and 409 omit tag, no stale rename retry')

    # Denial on a pull persists even with an empty outbox. Ordinary uploads
    # still succeed, but queued edits wait for the explicit retry.
    phase['answer']='blocked'
    page.click('#ondoRetry')
    wait("$('ondoNotice').textContent.includes('편집을 허용')")
    queued(0)
    n,m=len(pulls),len(edits)
    page.reload()
    open_ui()
    wait("$('ondoRetry').textContent==='다시 시도'&&$('ondoNotice').textContent.includes('편집을 허용')")
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    page.evaluate("async()=>editRecord(history[0],ondo.editTarget(),'보류 중')")
    queued(1)
    def add_shot(i):
        page.evaluate("""async i=>{
          const r={mode:'espresso',name:'new',driveId:i,steamBoot:177,origin_ms:3000,
            time:Date.now(),points:[[0,0,0,0],[20,7,2,33]]}
          rememberShot(r);await saveHistory()
        }""",i)
    add_shot(200)
    queued(2)
    queued(1)
    assert received[-1]['shotKey']=='espresso-177-200-3000'
    assert (len(pulls),len(edits))==(n,m)
    phase['answer']='ok'
    page.click('#ondoRetry')
    queued(0)
    assert edits[-1]['name']=='보류 중' and 'tag' not in pulls[-1]
    print('PASS',engine.name,'412 persists across reload, no automatic edits or pulls, uploads continue')

    phase['answer']='reject-one'
    add_shot(201)
    wait("$('ondoNotice').textContent.includes('전송할 수 없는 기록')||$('ondoNotice').textContent.includes('일부 기록')")
    wait("ondo.status(history[0])==='blocked'")
    n=len(edits)
    page.evaluate("async()=>editRecord(history[0],ondo.editTarget(),'업로드 후 변경')")
    queued(2)
    add_shot(202)
    queued(3)
    queued(2)
    assert received[-1]['shotKey']=='espresso-177-202-3000' and len(edits)==n
    phase['answer']='ok'
    page.click('#ondoRetry')
    queued(0)
    assert requests[-2:]==['shots','edit-shot'] and edits[-1]['shotKey']==received[-1]['shotKey']=='espresso-177-201-3000'
    print('PASS',engine.name,'blocked upload holds only matching rename until acknowledgement')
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
