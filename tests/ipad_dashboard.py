"""Exercise an iPad-sized view with simulated storage, visibility and wake locks."""
from dashboard_preview import HTML, URL
from playwright.sync_api import sync_playwright
import json
import shutil
import sys


def check(engine):
    browser = engine.launch(executable_path=shutil.which("chromium") if engine.name == "chromium" else engine.executable_path)
    page = browser.new_page(viewport={'width': 820, 'height': 1180}, has_touch=True)
    errors = []
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("dialog",lambda d:d.accept())
    page.route("**/*",lambda r:r.fulfill(body=HTML,content_type="text/html;charset=utf-8") if r.request.url==URL else r.abort())
    page.set_default_timeout(12000)
    page.add_init_script("""window.locks=window.releases=0
        Object.defineProperty(navigator,'wakeLock',{value:{async request(){
          locks++
          return {addEventListener(){},async release(){releases++}}
        }}})""")
    page.goto(URL)
    page.wait_for_function("()=>connected&&info&&db&&owner&&br&&details.size&&history.length===5")
    assert page.evaluate("""()=>{
      const saved=live
      try{
       live={...saved,eta:[93,47],steam_elapsed_s:-1}
       home()
       return preheatETA(live)==='01:33 남음'&&$('temps').textContent.includes('00:47 남음')&&
        lcdCountdown(-1)==='계산 중'&&!lcdCountdown(0)
      }finally{live=saved}
    }""")
    page.evaluate("""()=>{screenMode.value='always';screenMode.onchange()}""")
    page.wait_for_function('()=>locks===1&&screenLock')
    page.evaluate("""()=>{screenMode.value='active';screenMode.onchange()}""")
    page.wait_for_function("()=>releases===1&&!screenLock")
    assert page.evaluate("""async()=>{
        const g=newLink()
        for(let i=1;i<=100;i++)observeLink(g,{ms:i,fallback:i===20},i===10)
        const a=linkSummary(g)
        return a.mean_ms===51&&a.p95_ms===95&&a.peak_ms===100&&a.fallbacks===1&&a.reconnects===1
    }""")
    assert page.evaluate("""()=>{
      const saved=live,token=csrf,oldFetch=window.fetch,calls=[]
      try{
       live={...live,ticket:'test',ctl:1};csrf='test'
       window.fetch=async(url,o)=>{
        calls.push([url,o.keepalive,JSON.parse(o.body)])
        return {ok:true,json:async()=>({ok:true})}
       }
       startGuard('steam','01234567',guardEpoch)
       startGuard('flush','89abcdef',guardEpoch)
       if(guards.size!==2)return false
       Object.defineProperty(document,'hidden',{configurable:true,value:true})
       document.dispatchEvent(new Event('visibilitychange'))
       return guards.size===0&&calls.length===2&&calls.every(([url,keep,body],i)=>
        url==='/ctl'&&keep&&body.cmd==='release'&&body.v===i&&body.rev===['01234567','89abcdef'][i])
      }finally{
       delete document.hidden;live=saved;csrf=token;window.fetch=oldFetch
       document.dispatchEvent(new Event('visibilitychange'))
      }
    }""")
    assert page.evaluate("""async()=>{
      const saved=history
      const points=Array.from({length:11},(_,i)=>[i/10,5,2,i,5,null,i===5?null:100+i])
      const m={name:'기록',seq:56789,slot:0,n:11,flags:Array(11).fill(0),final:10,duration:1,
       machineWeight:true,points:points.map((p,i)=>[...p.slice(0,3),i===3||i===5?null:i,5,null])}
      try{
       history=[{sensorHz:10,mode:'espresso',points}]
       const j=exportShot(m)
       if(j.recoveredWeight.points.length!==1||j.recoveredWeight.points[0][1]!==3||
         j.record.points[3][3]!=null||archiveWeight(m).samples[5][3]!=null)return false
      }finally{history=saved}
      await cacheItem('record:'+m.seq,m)
      const b={mode:'brew',time:1,name:'테스트',steamBoot:3,driveId:2,origin_ms:100,
       points:[[0,0,0,0],[1,0,0,1]],partial:true,checkpoint:true}
      const done={...b,checkpoint:false,points:[[1,0,0,1],[2,0,0,2]],end:'완료'}
      const r=mergeShot(b,done)
      validateRecord(r,'shot')
      return r.points.length===3&&!r.checkpoint&&r.end==='완료'
    }""")
    page.evaluate("""async()=>{
      const shot={mode:'espresso',time:Date.now(),name:'테스트',steamBoot:100,driveId:7,origin_ms:840,
       points:[[0,0,0,0,1,null],[.1,2,2,0,2,null]],temps:[]}
      run=shot
      checkpoint(true);run=null
      await transaction(()=>{},'readonly')
      rememberShot(shot);await saveHistory()
      await cacheItem('settings_v1',[1,0,7,95,3,30,72,15,1,4,150,25,30,1,0,1,2,5,0,9,65,92,72])
      await writeRecipe(undefined,{b:false,title:'나만의 원두',d:recipeData(false,template(false))})
    }""")
    state=page.evaluate("""async()=>{
      const d=await exportBackup()
      checkBackup(d)
      return [d.shots.length,d.library.length,d.shots.some(r=>r.checkpoint),d.settings?.length]
    }""")
    assert state[0]==6 and state[1]>=4 and state[2:]==[False,23],state
    page.click('#backups summary')
    with page.expect_download() as file:
        page.click('#backupDownload')
    path=file.value.path()
    data=json.loads(path.read_text())
    assert any(r['seq']==56789 for r in data['records'])
    assert not set(('csrf','owner','jobs','pin','cookie','cmd'))&data.keys()
    page.evaluate("""async()=>{
      await transaction(s=>{
       for(const r of recipes.values())s.delete('recipe:'+r.id)
       for(const r of history)s.delete(graphHeads.get(r).key)
       s.delete('recent:shot');s.delete('record:56789')
      })
      recipes.clear();history=[]
    }""")
    page.set_input_files('#backupInput',path)
    page.wait_for_timeout(500)
    status=page.inner_text('#backupStatus')
    assert '복원 완료' in status,(status,errors)
    assert page.evaluate("history.length===6&&recipeList(false).some(r=>r.title==='나만의 원두')&&restoredSettings[6]===72")
    assert page.evaluate("""async()=>{
     const d=await exportBackup()
     if(!d.records.some(r=>r.seq===56789))return false
     d.settings[5]=999
     try{checkBackup(d);return false}catch{}
     const r=history.find(r=>r.driveId===7)
     return r.points.length===2&&!r.checkpoint&&!r.partial
    }""")
    page.reload()
    page.wait_for_function("()=>connected&&restoredSettings&&history.length===6")
    assert not errors,errors
    print('PASS',engine.name,'LCD ETA, wake lock, background release, recovered weight, latency, checkpoint, backup file roundtrip, validation, reload')
    browser.close()


with sync_playwright() as pw:
    for name in sys.argv[1:] or ['chromium','webkit']:
        check(getattr(pw,name))
