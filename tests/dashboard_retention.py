"""Prepared dashboard only. Two real pages share the same mock machine and IndexedDB."""
import sys,shutil,threading,json,re
from urllib.parse import urlsplit,parse_qs
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
import firmware as fw
class Finished(fw.MockLCD):
    def send(self,body,status=200,mime='text/plain',cookie=None):
        if urlsplit(self.path).path=='/live' and status==200:
            j=json.loads(body)
            query=parse_qs(urlsplit(self.path).query)
            n=self.server.n
            start=int(query.get('di',[0])[0]) if query.get('drive')==['42'] else 0
            start=min(start,n)
            rows=[[i*100,2,-1,1800,40,800,6900,i,1790,1800,6900,1800,0,1] for i in range(start+1,min(n,start+48)+1)]
            # The controller can record an unthrottled stop in the same
            # millisecond as its final 10 Hz pump sample.
            if self.server.mode=='stop' and rows and start+len(rows)==n:
                rows[-1][:5]=[(n-1)*100,0,-1,-1,0]
            detail=[[row[7],10,0,100,360,3 if row[1] else 4,0,90] for row in rows]
            j['wand']=dict(boot=7295,ok=1,total=0,rows=[],**{'from':0})
            j['drive']=dict(brew=0,ok=1,id=42,origin_ms=110000,total=n,running=int(self.server.mode=='e'),rows=rows,detail=detail,**{'from':start})
            body=json.dumps(j)
        super().send(body,status,mime,cookie)

RETENTION="""async () => {
  leaving=true;clearTimeout(timer);
  const boot=9876
  let index=0,session=0
  const makeShot=i=>({mode:'espresso',time:1700000000000+i*60000,steamBoot:boot,driveId:i,origin_ms:i*60000,temps:[],name:'PC '+i,points:[[0,0,0,0,null,1.1],[25,7,1,36,null,1.2]]})
  function stream(id,start,purge) {
    const count=purge?6:72
    session++
    for(let i=0;i<=count;i+=16){
      const rows=[]
      for(let j=i;j<Math.min(i+16,count+1);j++)
        rows.push([session,start,j*250,172,175,700,4,(j===count?3:1)+(purge?8:0),id])
      captureSteam({uptime_ms:start+(Math.min(count,i+15))*250,wand:{boot,ok:1,from:index,total:index+rows.length,rows}})
      index+=rows.length
    }
  }
  const result=[]
  for(let i=1;i<=8;i++){
    const shot=makeShot(i)
    rememberShot(shot)
    stream(0,i*60000-2500,true)
    stream(i,i*60000+2000,false)
    stream(0,i*60000+27000,true)
    const firstExport=exportShot(history.find(r=>r.steamBoot===boot&&r.driveId===1))
    result.push([i,history.length,steamLog.length,firstExport.steam?.length||0])
  }
  await saveHistory();await saveSteam()
  return result
}
"""

with sync_playwright() as pw:
  for name in sys.argv[1:] or ('chromium','webkit'):
    with ThreadingHTTPServer(('127.0.0.1',0),Finished) as s:
        fw.init_mock(s)
        threading.Thread(target=s.serve_forever,daemon=True).start()
        browser=getattr(pw,name).launch(executable_path=shutil.which('chromium') if name=='chromium' else pw.webkit.executable_path)
        origin='http://127.0.0.1:'+str(s.server_port)
        ctx=browser.new_context(service_workers='block',locale='ko-KR')
        # Only intercept off-origin traffic. A page reload can cancel an
        # intercepted local /live read before WebKit resumes the request.
        ctx.route(re.compile(r'^(?!'+re.escape(origin+'/')+r')'),lambda r:r.abort())
        p=ctx.new_page()
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        def wait(expr):
            for _ in range(100):
                if p.evaluate("Boolean("+expr+")"):return
                p.wait_for_timeout(100)
            raise AssertionError([expr, p.evaluate("[live?.scr,live?.hist_n,history.length,!!run,!!result]")])
        p.set_default_timeout(9500)
        p.goto(origin+'/')
        p.fill('#pin','012345')
        p.click('#submit')
        p.wait_for_selector('#app')
        p.goto(origin+'/')
        wait('connected && db && live && info')
        other=ctx.new_page()
        other.on('pageerror',lambda e:errors.append(str(e)))
        other.goto(origin+'/')
        other.wait_for_function('()=>connected && info && db && live')
        s.mode='e';s.n=40
        wait('run?.points?.length===40')
        other.wait_for_function('()=>run?.points.length===40')
        # Distinct samples from the two pages should survive either write order.
        p.evaluate("""run.temps.unshift([.7,90,91,170]);run.points[7][6]=.9
            run.profile_revisions=[{observed_ms:100,slot:2,revision:'11111111'},{observed_ms:400,slot:2,revision:'33333333'}]""")
        other.evaluate("""run.temps.unshift([.9,91,92,172]);run.points[9][6]=1.2
            run.profile_revisions=[{observed_ms:120,slot:2,revision:'11111111'},{observed_ms:300,slot:2,revision:'22222222'}]""")
        s.n=45;s.shot+=1;s.mode='stop'
        other.wait_for_function('()=>result?.completedShot===1')
        marker="""async()=>{let h=[];await transaction(o=>{o.get('recent:shot').onsuccess=e=>h=e.target.result||[]},'readonly');return [history.length,h.length,h.map(a=>[a.driveId,a.steamBoot,a.n,a.temps])] }"""
        for k in range(3):
            if k:p.reload()
            wait("connected && db && live?.scr===2 && result?.completedShot===1 && !run")
            p.wait_for_timeout(550)
            assert p.evaluate(marker)==[1,1,[[42,7295,45,3]]],(k,p.evaluate(marker),errors)
            if k:
                assert p.evaluate("result.temps.length===3&&result.points[7][6]===.9&&result.points[9][6]===1.2")
                assert p.evaluate("result.profile_revisions.map(x=>x.observed_ms)")==[100,300,400]
                assert p.evaluate("""result.drive.length===45&&!result.drivePartial&&
                    result.drive.at(-2)[0]===4400&&result.drive.at(-2)[4]===40&&
                    result.drive.at(-1)[0]===4400&&result.drive.at(-1)[4]===0&&
                    result.diagnostics.length===45&&result.diagnostics.at(-2)[1]===4.4&&result.diagnostics.at(-1)[1]===4.5""")
        assert p.evaluate("""()=>{
           const full=result,tail={...full,drive:full.drive.slice(-1),diagnostics:full.diagnostics.slice(-1),drivePartial:true}
           return [mergeShot(tail,full),mergeShot(full,tail)].every(r=>!r.drivePartial&&
             r.drive.length===45&&r.drive.at(-2)[4]===40&&r.diagnostics.length===45&&r.diagnostics.at(-2)[1]===4.4)
        }""")
        print("PASS",name,"distinct pump and stop samples at the same millisecond, including diagnostics")
        other.close()
        print("PASS",name,"one result across two tabs and two reloads, merged temperature and scale samples")
        s.mode='idle';s.n=0
        p.reload()
        wait("connected && db && live?.scr===1")
        assert p.evaluate(marker)[:2]==[1,1] and s.posts==0
        assert p.evaluate("""async()=>{
            const headers=[]
            // Recreate the 0.23 directory, without origins in the headers.
            await loadGraphs(history)
            const v=history[0]
            await transaction(s=>{
             s.delete(graphHeads.get(v).key)
             const add=(i,r)=>{
              const h=graphHeader(r,'shot','graph:shot:random'+i)
              delete h.origin_ms
              s.put(r,h.key);headers.push(h)
             }
             add(1,{...v,temps:[],time:v.time+20})
             add(2,v)
             add(3,{...v,origin_ms:123,time:v.time-10})
             add(4,{...v,origin_ms:undefined,time:v.time-15})
             s.put(headers,'recent:shot')
            })
            return true
        }""")
        p.reload()
        wait("connected && db && history.length===3")
        assert p.evaluate(marker)[2][0]==[42,7295,45,3]
        assert p.evaluate("history.filter(r=>!shotId(r)).length===1")
        print("PASS",name,"0.23 duplicate reconciliation preserves distinct and incomplete identities")
        result=p.evaluate(RETENTION)
        assert result[-1]==[8,11,24,1],result
        p.reload()
        wait("connected && db && history.length===11")
        assert p.evaluate("""async()=>{
          const rows=history.filter(v=>v.steamBoot===9876)
          await loadGraphs(rows.flatMap(neededGraphs))
          return rows.length===8&&rows.every(r=>{
            const w=exportShot(r).steam
            return w.length===1&&w[0].usage==='steam'&&w[0].duration_ms===18000&&w[0].points.length===73
          })
        }""")
        assert p.evaluate("""()=>{
          const solo=Array.from({length:70},(_,i)=>({boot:9876,driveIds:[],duration_ms:i%2?1200:9000}))
          const all=retainedSteam([...solo,...steamLog.filter(r=>r.driveIds.length)])
          return all.length===48 && all.filter(w=>steamUsage(w)==='short').length===20
        }""")
        assert p.evaluate("""async()=>{
          leaving=true;clearTimeout(timer)
          const r=steamLog.find(w=>w.driveIds.includes(1))
          // A late tab starts at 5 s into the same session, during
          // which the controller no longer reports the overlapping shot.
          const late={...r,driveIds:[],points:r.points.slice(20),partial:true}
          await storeGraphs('steam',[late])
          let row
          await transaction(s=>{
            s.get(graphHeads.get(late).key).onsuccess=e=>row=e.target.result
          },'readonly')
          const changed={...r,start_ms:r.start_ms+1,points:r.points.slice(25)}
          restoreSteamPrefix(changed,r)
          return row.points.length===73&&row.points[0][0]===0&&!row.partial&&
           row.driveIds[0]===1&&row.duration_ms===18000&&changed.points.length===48
        }""")
        assert not errors,errors
        print("PASS",name,"8 x (purge, full steam, purge), every extraction JSON after reload, independent retention limits")
        ctx.close();browser.close();s.shutdown()
