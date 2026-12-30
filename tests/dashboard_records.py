"""Exercise the real dashboard persistence, including quota failures. No network."""
import json
import shutil
import sys
from playwright.sync_api import sync_playwright, expect
from dashboard_preview import HTML, URL

def exercise(browser):
    page = browser.new_page(viewport={"width":390,"height":844})
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", lambda r: r.fulfill(body=HTML,content_type="text/html;charset=utf-8") if r.request.url==URL else r.abort())

    def loaded():
        page.wait_for_function("()=>connected && info && profiles && result && !busy")
        page.evaluate("clearTimeout(timer)")

    # An existing 0.22-style localStorage trace, including steam and a
    # not-yet-settled weight. Budgeted old keys must disappear only on commit.
    page.add_init_script("""if(!localStorage.seeded){
        const shot={name:'이전 추출',time:1000,mode:'espresso',points:[[0,2,1,0],[3,6,2,6]],
            temps:[[0,93,90,175]],driveId:7,origin_ms:1000,steamBoot:42,outcome:{status:'pending'}}
        const w={boot:42,session:2,time:1000,start_ms:1100,driveIds:[7],lastIndex:2,
            status:'ready',duration_ms:3900,points:[[0,175,175,25,5,'running',7],
            [3900,160,175,25,5,'recovering',null],[5000,175,175,25,5,'ready',null]]}
        localStorage['primus-preview-shots']=JSON.stringify([shot])
        localStorage['primus-preview-shots.steam']=JSON.stringify([w])
        localStorage.seeded=1
    }""")
    page.goto(URL)
    loaded()
    assert page.evaluate("""!localStorage[storage]&&!localStorage[wandKey]&&history.length===1&&
      history[0].outcome.status==='interrupted'&&exportShot(history[0]).steam[0].points.length===3"""),errors
    page.reload()
    loaded()
    assert page.evaluate("result.name==='이전 추출'&&history.length===1&&exportShot(result).steam[0].points[1][1]===160")
    # Input arriving after saveSteam() is requested, before the IndexedDB
    # owner read completes, must agree with the counts in the directory.
    assert page.evaluate("""async()=>{
      const r=steamLog[0]
      r.points.push([5100,175,175,25,5,'ready',null]);r.lastIndex++
      const write=saveSteam()
      r.points.push([5200,175,175,25,5,'ready',null]);r.lastIndex++
      await write
      let index,trace
      await transaction(s=>{
        s.get('recent:steam').onsuccess=e=>index=e.target.result[0]
        s.get(graphHeads.get(r).key).onsuccess=e=>trace=e.target.result
      },'readonly')
      return index.n===5&&trace.points.length===5&&index.lastIndex===trace.lastIndex
    }""")
    for n in [300,900,1200]:
        size=page.evaluate("""async n=>{
            const now=Date.now()
            history=Array.from({length:20},(_,j)=>({
             name:'기록 '+j,time:now+n*100-j,mode:'espresso',
             points:Array.from({length:n},(_,i)=>[i/10,7.12+Math.round(47*Math.sin(i/15))/100,1.44+(i%7)/10,Math.round(36*10*i/n)/10,8,null,i%2===0?Math.round(36*10*i/n)/10:null]),
             temps:Array.from({length:n/2},(_,i)=>[i/5,92+(i%3)*.2,88+(i%7)/10,174+i%2]),
             drive:Array.from({length:n},(_,i)=>[i*100,'profile',8,null,52,2100+i%55,7.465,i,1.12,1.112,7.34,1.154,0,1]),
             diagnostics:Array.from({length:n},(_,i)=>[i*100,Math.round(36*10*i/n)/10,21,0,15,36,'main',2,9])}))
            await saveHistory()
            return [new Blob([JSON.stringify(history)]).size,unsavedGraphs.size]
        }""",n)
        assert size[1]==0,size
        page.reload()
        loaded()
        assert page.evaluate("history.length===20&&history.filter(r=>r.points).length===1")
        page.evaluate("showTab('history')")
        page.locator("[data-record='19']").click()
        page.wait_for_function("()=>!!history[19].points && $('record')._record===history[19]")
        assert page.evaluate("history[19].points.length===history[19].drive.length && history[19].diagnostics.length")==n
        with page.expect_download() as dl:
            page.locator("[data-save=json]").click()
        saved=json.loads(dl.value.path().read_text())["record"]
        assert len(saved["points"])==len(saved["drive"])==len(saved["diagnostics"])==n
        assert len(saved["temps"])==n//2
        assert page.evaluate("""async n=>{
          if(!await loadGraphs(history.filter(r=>!r.points)))return false
          return history.every((r,j)=>r.name==='기록 '+j && r.points.length===n && r.temps.length===n/2&&
             r.drive.length===n&&r.diagnostics.length===n&&r.drive.at(-1)[0]===(n-1)*100)
        }""",n)
        print("PASS",browser.browser_type.name,"20 x",n,"samples",size[0],"JSON bytes, reload, lazy load, export")
    # A tail write must touch only the changed trace (plus its directory).
    assert page.evaluate("""async()=>{
       const write=IDBObjectStore.prototype.put,keys=[]
       IDBObjectStore.prototype.put=function(r,k){keys.push(k);return write.apply(this,arguments)}
       try{
        history[0].outcome={status:'stable',settled_g:36,runoff:[[400,36]]}
        await saveHistory()
        return keys.length===2&&keys.includes('recent:shot')
       }finally{IDBObjectStore.prototype.put=write}
    }""")
    page.reload()
    loaded()
    assert page.evaluate("history[0].outcome.settled_g===36&&history[0].outcome.runoff[0][0]===400")
    # Simulate a transaction abort. Don't alter existing data or remove
    # export access to a record only in memory.
    page.evaluate("""async()=>{
      const original=transaction
      history=[{name:'보존',time:Date.now()+999999,mode:'espresso',points:[[0,1,2,3]]},...history.slice(0,19)]
      try{transaction=async()=>{throw Error('quota')};await saveHistory()}
      finally{transaction=original}
    }""")
    expect(page.locator("#recordAlert")).to_be_visible()
    with page.expect_download() as backup:
        page.locator("#backupGraphs").click()
    assert json.loads(backup.value.path().read_text())["shots"][0]["record"]["name"]=="보존"
    page.click("#retryGraphs")
    expect(page.locator("#recordAlert")).to_be_hidden()
    page.reload()
    loaded()
    assert page.evaluate("history.length===20&&result.name==='보존'")
    page.click('#demoOnline')
    page.wait_for_function("()=>!connected")
    page.click('nav [data-tab=history]')
    page.click('[data-source=local]')
    page.click('#renameRecord')
    page.fill('#recordName','스마트 추출')
    page.click('#saveRecord')
    page.wait_for_function("()=>!$('recordEditor').open")
    assert page.evaluate("history[0].name==='스마트 추출'&&!isSmart(history[0])&&history[0].originalName==='보존'")
    page.reload()
    loaded()
    assert page.evaluate("history[0].name==='스마트 추출'&&!isSmart(history[0])")
    page.click('nav [data-tab=history]')
    page.once('dialog',lambda d:d.dismiss())
    page.click('#deleteRecord')
    assert page.evaluate("history.length===20")
    page.once('dialog',lambda d:d.accept())
    page.click('#deleteRecord')
    page.wait_for_function("()=>history.length===19")
    page.reload()
    loaded()
    assert page.evaluate("history.length===19&&history.every(r=>r.name!=='스마트 추출')")
    assert not errors,errors
    print("PASS",browser.browser_type.name,"migration, shot + steam, tail-only update, quota alert, JSON recovery & retry")
    page.close()

if __name__=="__main__":
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ["chromium","webkit"]:
            engine=getattr(pw,name)
            browser=engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            try:
                exercise(browser)
            finally:
                browser.close()
