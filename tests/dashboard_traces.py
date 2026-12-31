"""Graph acquisition and UI checks, using the standalone in-memory simulator."""
import argparse
import json
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from dashboard_preview import HTML, URL


def exercise(pw, engine, out):
    runtime = getattr(pw, engine)
    binary = shutil.which("chromium") if engine == "chromium" else runtime.executable_path
    browser = runtime.launch(executable_path=binary)
    desktop = dict(width=1420, height=1310)
    page = browser.new_page(viewport=desktop, locale="ko-KR", timezone_id="Asia/Seoul")
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: requests.append(req.url))
    page.set_default_timeout(15000)
    page.route("**/*", lambda route: route.fulfill(
        body=HTML, content_type="text/html;charset=utf-8") if route.request.url == URL else route.abort())

    def shot(label, selector=None):
        if out:
            target = page.locator(selector) if selector else page
            target.screenshot(path=out / (engine + "-" + label + ".png"))

    def wait(expr):
        page.wait_for_function("() => Boolean(" + expr + ")")

    def check_width():
        bad = page.evaluate("""() => [...document.querySelectorAll(
            '.traceLegend button,.traceTools,.scrubber,.piKeys,.shotKeys,.traceContent,dialog[open],body'
        )].filter(el => el.clientWidth && el.scrollWidth>el.clientWidth+1)
          .map(el=>[el.className,el.clientWidth,el.scrollWidth,el.innerText.slice(0,40)])""")
        assert not bad, (engine, page.viewport_size, bad)

    def tab(key):
        page.click("nav [data-tab=" + key + "]")

    def tool(key):
        live.locator("[data-tool=" + key + "]").click()

    def scrub(t):
        live.locator(".scrubber input").evaluate("""(el,t)=>{
            el.value=t;el.dispatchEvent(new Event('input',{bubbles:true}))
        }""", t)

    def plot_height(root):
        heights = root.locator(".traceSvg:visible").evaluate_all(
            "plots=>plots.map(p=>p.getBoundingClientRect().height)")
        assert len(heights) == 2 and heights[0] == heights[1], heights
        return heights[0]

    live = page.locator("#liveTraces")
    saved = page.locator("#savedTraces")
    pick = live.locator("[data-compare]")
    try:
        page.goto(URL)
        wait("connected && info && profiles && br && result")
        page.evaluate("async()=>{await document.fonts.ready}")
        expect(page.locator("#temperaturePlot [data-line]")).to_have_count(3)
        # A 2.7 s pause in /live must not drop controller samples. Old
        # recordings can only show a visual guide, never synthesized values.
        assert page.evaluate("""() => {
          const saved=run,box=document.createElement('div')
          const batch=(from,n)=>({from,n,p:Array(n).fill(25),f:Array(n).fill(340),
            sp:Array(n).fill(520),spk:Array(n).fill(0),w:Array(n).fill(200),
            sensors:Array.from({length:n},(_,i)=>[96,92,174,100+from+i])})
          try{
            run={mode:'espresso',points:[],temps:[]}
            for(const [start,n,ms] of [[0,17,200],[17,27,2900]]){
              const l={hist_n:start+n,link_ok:true,t_hw:100,sw:999}
              if(!append(batch(start,n)))return false
              captureEspresso(run,l,true)
              recordPoll(run,l,{ms:140,wait:3,work:6,retried:false},ms)
            }
            if(run.temps.length!==44||run.temps[27][1]!==96||run.points[27][6]!==12.7||
              run.points[27][3]!==2||run.pollDelays?.[0].gap_ms!==2700)return false
            showTraces(box,run)
            if(box.querySelector('[data-gap]')||box.querySelector('[data-line=scale]').getAttribute('d').includes('M',1))return false
            const invalid=batch(44,2)
            invalid.sensors[0]=[0,90,0,-32768]
            append(invalid)
            if(run.points[44][6]!==null||run.temps[44][1]!==null||run.temps[44][2]!==90)return false
            const old={mode:'espresso',points:run.points.slice(0,44).map((v,i)=>
              i<=16||i===43?v:v.slice(0,6)),temps:[run.temps[16],run.temps[43]]}
            const raw=JSON.stringify(old)
            showTraces(box,old)
            box._traces.inspect(2.7)
            return box.querySelectorAll('[data-gap]').length===4&&
              box.querySelector('[data-trace=scale] b').title==='해당 시점에 측정값 없음'&&
              JSON.stringify(old)===raw
          }finally{run=saved}
        }""")
        # A legacy /live scale update or the last brewing mass can land
        # between two sample ticks. Check both auto-scales and pinned values,
        # then reload equally sized arrays as an archive merge would do.
        assert page.evaluate("""() => {
          const r={mode:'espresso',points:[[0,4,1,2],[.1,7,2,3]],temps:[[0,95,92,174],[.1,95,92,174]]}
          const box=document.createElement('div'),refresh=()=>showTraces(box,r)
          const value=key=>box.querySelector('[data-trace='+key+'] b')?.textContent
          const max=()=>Number([...box.querySelectorAll('[data-axis=weight] text')].at(-1)?.textContent)
          refresh()
          box._traces.inspect(.1)
          if(value('scale'))throw Error('invented scale value')
          captureEspresso(r,{link_ok:true,hist_n:2,sw:52.4},true)
          refresh()
          if(value('scale')!=='52.4 g'||!(max()>=52.4))throw Error('late scale value')
          r.points[1][6]=1.2
          refresh()
          if(value('scale')!=='1.2 g'||max()!==40)throw Error('stale axis')
          r.points[1][3]=8.4
          refresh()
          if(value('weight')!=='8.4 g')throw Error('late shot weight')
          r.points=[[0,1,1,2],[.1,2,1,3]]
          r.temps=[[0,92,91,173],[.1,92,91,173]]
          refresh()
          return !value('scale')&&value('pressure')==='2.00 bar'&&value('boiler')==='92.0 °C'
        }""")
        # Unit labels sit directly above their scales. The initial markers
        # coincide with the last point of the main series, not a goal.
        assert live.evaluate("""root=>{
          const units={pressure:'bar',flow:'mL/s',weight:'g',boiler:'°C',steam:'°C'}
          return Object.entries(units).every(([key,unit])=>{
            const meter=root.querySelector('[data-series='+key+']')
            const scale=meter.closest('.valueScale')
            const label=scale.querySelector('.axisUnit text')
            const tip=root.querySelector('[data-line='+key+'][data-ref="0"]+circle')
            return label.textContent===unit&&
              label.getAttribute('x')===scale.querySelector('[data-axis] text').getAttribute('x')&&
              meter.getAttribute('visibility')==='visible'&&
              meter.querySelector('circle').getAttribute('cy')===tip.getAttribute('cy')
          })
        }""")
        # Show integer midpoints only. Do not round fractional half ticks
        # into duplicates, even when the temperature span is very narrow.
        def labels(key):
            return live.locator(f"[data-axis={key}] text").all_text_contents()

        assert labels("pressure") == list(map(str,range(13)))
        assert labels("flow") == list(map(str,range(9)))
        assert labels("weight") == list(map(str,range(0,41,5)))
        assert labels("boiler") == list(map(str,range(90,95)))
        assert labels("steam") == list(map(str,range(170,179)))
        # Each labelled value, including the two endpoints, gets a mark.
        assert live.evaluate("""root=>{
          const scales=[...root.querySelectorAll('.valueScale')]
          return scales.length>=5 && scales.every(scale=>{
            const ticks=scale.querySelector('.axisTicks').getAttribute('d')
            const fonts=new Set()
            for(const label of scale.querySelectorAll('[data-axis] text')){
              const font=getComputedStyle(label)
              fonts.add([font.fontFamily,font.fontSize,font.fontWeight].join('/'))
              const y=Number(label.getAttribute('y'))-4
              if(!ticks.includes('M0 '+y+'h'))return false
            }
            return fonts.size===1
          }) && root.querySelectorAll('.timeTick path').length>0
        }""")
        normal = plot_height(live)
        assert page.evaluate("""height=>{
          const box=document.createElement('div')
          box.style.width='290px'
          document.body.append(box)
          try{
            for(const flow of [false,true]){
              const max=flow?8:12
              box.innerHTML=profileGraph([[0,0],[9,max]],290,9,[],flow)
              if(box.querySelector('svg').getBoundingClientRect().height!==height||
                 [...box.querySelectorAll('[data-axis] text')].map(n=>n.textContent).join()!==
                    Array.from({length:max+1},(_,j)=>j).join())return false
            }
            box.replaceChildren()
            showTraces(box,{mode:'espresso',points:[[0,0,0,0],[.1,.01,.01,0]],
              temps:[[0,92,92,175],[.1,92.1,92,175]]})
            const plots=[...box.querySelectorAll('.traceSvg')]
            if(plots.length!==2||plots.some(g=>g.getBoundingClientRect().height!==height))return false
            const temp=[...box.querySelectorAll('[data-axis=boiler] text')].map(n=>+n.textContent)
            if(new Set(temp).size!==temp.length||temp.some(v=>!Number.isInteger(v*2)))return false
            showTraces(box,null)
            return box.querySelector('.traceSvg').getBoundingClientRect().height===height
          }finally{box.remove()}
        }""", normal)
        live.locator('[data-trace]').evaluate_all("buttons=>buttons.forEach(b=>b.click())")
        expect(live.locator("[data-line]")).to_have_count(0)
        assert plot_height(live) == normal
        tool("all")
        assert plot_height(live) == normal
        assert page.evaluate("""() => ['pressure','flow','weight','boiler','steam'].every(key=>{
            const el=sel=>document.querySelector('#liveTraces '+sel)
            const color=getComputedStyle(el('[data-line='+key+']')).stroke
            return getComputedStyle(el('[data-axis='+key+'] text')).fill===color&&
                   getComputedStyle(el('[data-trace='+key+'] b')).color===color
        })""")
        # The preference does not issue a tare. Time-only and immediate
        # hand/paddle starts never depend on a request from this web page.
        assert page.evaluate("live.sw===126.4 && live.tare_start===1 && !run")
        page.click("#autoTare")
        wait("!sending && live.tare_start===0 && info.tare_start===0")
        assert page.evaluate("live.sw===126.4 && !info.tare_ms && !run")
        page.click("#autoTare")
        wait("!sending && live.tare_start===1 && info.tare_start===1")
        page.click("#demoCup")
        wait("live.sw===0")
        page.click("#demoCup")
        wait("live.sw===126.4")
        shot("empty-cup",".scaleBox")
        # Cancelling during the wait must not create a short phantom shot.
        page.click("#demoShot")
        wait("live.zero_wait")
        page.click("#demoShot")
        wait("!live.zero_wait && live.scr===1")
        assert page.evaluate("!run && history.length===5")
        assert page.evaluate("""() => {
            for(const elapsed of [0,9,60,119,-1,undefined]){
                live.steam_elapsed_s=elapsed
                home()
                const temps=$('temps').textContent, foot=$('monitorFoot').textContent
                if(elapsed>=0){
                    if(!temps.includes('사용 중 '+clock(elapsed))||!foot.includes('스팀 '+clock(elapsed)))return false
                }else if(temps.includes('사용 중')||foot.includes('스팀 '))return false
            }
            const diag={mode:'brew',points:[]}
            const data={id:34,from:0,total:1,brew:1,ok:1,rows:[[100,5,-1,4000,8,720,2700,210,3900,3500,2600,3600,0,1]]}
            captureDrive(diag,{...data,id:33,running:0})
            if(diag.driveId)return false
            captureDrive(diag,data);captureDrive(diag,data)
            const res=exportShot(diag)
            if(res.driveColumns.length!==14||diag.drive.length!==1||driveQuery(diag)!=='&drive=34&di=1'||
               diag.drive[0].join()!=='100,brew,,4,8,720,2.7,210,3.9,3.5,2.6,3.6,0,1')return false
            captureDrive(diag,{...data,id:35})
            if(!diag.drivePartial||diag.drive.length!==1)return false
            for(const mode of [1,2,3,4]){
                const r={mode:'espresso',points:[[0,0,0,34.5]]}
                const d={id:23,from:0,total:1,running:0,brew:0,ok:1,
                    rows:[[100,mode,-1,2000,8,720,2700,210,3900,3500,2600,3600,0,1]],
                    detail:[[345,70,750,125,360,3,1,55]],finish:[30,360,29120,345,150,1,-32768]}
                captureDrive(r,d);captureDrive(r,d)
                if(r.diagnostics.length!==1||r.diagnostics[0].join()!=='100,34.5,70,75,125,36,main,1,5.5')return false
                if(shotWeight(r)!==34.5||r.outcome.status!=='pending')return false
                if(captureFinish(r,{...d,id:24}))return false
                const last=result, saved=history,write=saveHistory
                try{
                    let record
                    saveHistory=()=>{record=structuredClone(history[0])}
                    r.completedShot=8
                    result=r;history=[r]
                    updateRunoff({shot:8,act:mode===1?4:0,drive:{...d,rows:[],finish:[30,360,29120,345,150,2,360],tail:[[100,348],[3900,360]]}})
                    if(record.outcome.status!=='stable'||shotWeight(record)!==36)return false
                    if(shotWeight({...r,outcome:{status:'no_scale',settled_g:null,stop_g:null}})!==null)return false
                }finally{
                    result=last;history=saved
                    saveHistory=write
                }
                const file=exportShot(r)
                if(file.diagnosticColumns.length!==9||file.runoffColumns.length!==2||
                    file.record.outcome.runoff[0][1]!==34.8||shotWeight(r)!==36||r.points[0][3]!==34.5)return false
            }
            const original=run
            try{
                run={mode:'espresso',points:[],temps:[]}
                const batch={from:0,n:1,p:[140],w:[290],f:[0],sp:[600],spk:[1]}
                if(!append({...batch,smart:[[34,90,4]]}))return false
                captureEspresso(run,{link_ok:1,hist_n:1,sw:2.9},true)
                const {record,columns}=exportShot(run)
                if(record.name!=='스마트 추출'||columns.slice(7).join()!=='pump_cmd_pct,pressure_cap_bar,smart_stage'||
                   record.points[0].slice(6).join()!=='2.9,34,9,low_flow_hold')return false
                run={mode:'espresso',points:[],temps:[]}
                return append(batch)&&!run.smart&&exportShot(run).columns.length===7
            }finally{run=original}
        }""")
        expect(live.locator('svg [data-time="6"]')).to_have_count(2)
        assert page.evaluate("""() => {
            const r={mode:'espresso',temps:[],points:[[0],[.1],[.2],[.3]]}
            const l={hist_n:3,pi_n:3,link_ok:1,t_gp:91,t_hw:93,t_st:null,sw:2}
            captureEspresso(r,l,true);captureEspresso(r,l,true)
            if(r.temps.length!==1||r.temps[0][3]!==null||infusionEnd(r)!==null)return false
            captureEspresso(r,l,false)
            if(infusionEnd(r)!==null)return false
            captureEspresso(r,{...l,link_ok:0,hist_n:4},true)
            if(r.temps.length!==1||infusionEnd(r)!==.3||r.points[2][6]!==2)return false
            const old={mode:'espresso',points:r.points,temps:[]}
            captureEspresso(old,{hist_n:2,phase:1},true)
            captureEspresso(old,{hist_n:3,phase:2},true)
            if(infusionEnd(old)!==null)return false
            captureEspresso(old,{hist_n:4,phase:3},true)
            return old.piApprox&&Math.abs(infusionEnd(old)-.3)<.00001&&
             infusionEnd({flags:[128,129,1],points:r.points})===.2&&
             infusionEnd({flags:[128,129],points:r.points})===null&&
             infusionEnd({mode:'brew',piEnd:3})===null&&
             infusionEnd({mode:'espresso',points:r.points})===null
        }""")
        pick.select_option("0")
        expect(page.locator("#temperaturePlot [data-line]")).to_have_count(6)
        expect(live.locator('svg [data-time="4"]')).to_have_count(2)
        expect(live.locator('[data-line=pressure][data-ref="1"]')).to_have_attribute("stroke-dasharray","6 4")
        live.locator("[data-trace=flow]").click()
        expect(live.locator("[data-line=flow]")).to_have_count(0)
        expect(live.locator("[data-axis=flow]")).to_have_count(0)
        expect(live.locator("[data-series=flow]")).to_have_count(0)
        live.locator("[data-trace=flow]").click()
        live.locator("[data-trace=steam]").click()
        expect(live.locator("[data-line=steam]")).to_have_count(0)
        live.locator("[data-trace=boiler]").click()
        assert len(labels("group")) in (5,9)
        expect(live.locator("[data-series=group]")).to_have_attribute("visibility","visible")
        tool("all")
        live.locator('button[data-edge="6"]').click()
        expect(live.locator(".tracePin:visible")).to_have_count(2)
        expect(live.locator(".scrubber output")).to_have_text("6.0초")
        page.locator("#plot").click(position=dict(x=258,y=82))
        page.locator("#plot").press("ArrowRight")
        assert page.locator("#plot").get_attribute("aria-valuenow") == page.locator(
            "#temperaturePlot").get_attribute("aria-valuenow")
        scrub(12.5)
        val = page.evaluate("result.temps.find(t=>t[0]===12.5)[1].toFixed(1)")
        expect(live.locator("[data-trace=boiler] b")).to_have_text(val+" °C")
        assert live.evaluate("""root=>{
          const p=root._traces
          return p.blocks.every(block=>[...block.meters].every(m=>{
            const key=m.dataset.series
            const d=block.visible.find(k=>k.key===key)
            const row=(d.temp?result.temps:result.points).find(r=>r[0]===12.5)
            const y=block.geometry.y(row[d.col],d.axis)
            return Math.abs(y-Number(m.querySelector('circle').getAttribute('cy')))<.06
          }))
        }""")
        expect(live.locator(".zoomText,[data-tool=more],[data-tool=less],[data-tool=fit]")).to_have_count(0)
        scrub(31.5)
        expect(live.locator("[data-trace=pressure] b")).to_have_text("—")
        expect(live.locator("[data-series=pressure]")).to_have_attribute("visibility","hidden")
        assert "bar" in live.locator("[data-trace=pressure] small").inner_text()
        # A drag to the edge, and a tap on the already rightmost thumb
        # after clearing, both need a visible pin. The second has no input.
        slider = live.locator(".scrubber input")
        slider.scroll_into_view_if_needed()
        box = slider.bounding_box()
        mid = box["y"]+box["height"]/2
        edge = box["x"]+box["width"]-2
        page.mouse.move(box["x"]+box["width"]/2,mid)
        page.mouse.down()
        page.mouse.move(edge,mid,steps=7)
        page.mouse.up()
        expect(live.locator(".tracePin:visible")).to_have_count(2)
        assert live.evaluate("root=>root._traces.atEnd&&root._traces.cursor===root._traces.view.duration")
        slider.press("Escape")
        expect(live.locator(".tracePin:visible")).to_have_count(0)
        page.mouse.click(edge-5,mid)
        expect(live.locator(".tracePin:visible")).to_have_count(2)
        scrub(12.5)
        live.locator(".scrubber input").press("End")
        expect(live.locator(".tracePin:visible")).to_have_count(2)
        assert live.evaluate("""root=>{
          const p=root._traces
          return p.cursor===p.view.duration&&p.scrub.value===p.scrub.max&&p.blocks.every(b=>
            Math.abs(parseFloat(b.pin.style.left)-p.view.x(p.view.duration)/p.view.width*100)<.01)
        }""")
        page.locator("#plot").press("Escape")
        expect(live.locator(".tracePin:visible")).to_have_count(0)
        expect(live.locator("[data-series=pressure]")).to_have_attribute("visibility","visible")
        wait("cloud.filter(r=>r.points).length===3")
        assert not pick.locator("option").filter(has_text="프리셋").count()
        scrub(12.5)
        shot("comparison", "#monitor")
        tool("wide")
        expect(page.locator("#wideTraces")).to_be_visible()
        assert plot_height(page.locator("#wideView")) >= normal
        check_width()
        shot("analysis","#wideTraces")
        page.click("#wideClose")
        expect(live.locator("[data-compare]")).to_have_value("0")
        for w in (320,375,390,432,768,920,1024,1380):
            page.set_viewport_size(dict(width=w,height=1480))
            wait("Math.abs(document.querySelector('#plot svg').viewBox.baseVal.width - $('plot').clientWidth)<2")
            assert plot_height(live) == normal
            check_width()
            if w == 390:
                shot("mobile-comparison", "#monitor")
            if w == 320:
                tool("wide")
                check_width()
                page.click("#wideClose")
        page.set_viewport_size(desktop)
        tool("uncompare")
        expect(live.locator("[data-line][data-ref='1']")).to_have_count(0)
        tab("history")
        assert plot_height(saved) == normal
        saved.locator("[data-compare]").select_option("0")
        expect(saved.locator("[data-line=group]")).to_have_count(2)
        shot("records")
        with page.expect_download() as file:
            page.click("#record [data-save=json]")
        exported = json.loads(file.value.path().read_text())
        assert exported["record"]["piEnd"] == 6 and len(exported["record"]["temps"]) == 57
        assert exported["temperatureColumns"] == ["s","boiler_c","grouphead_c","steam_c"]
        edge_height=saved.locator('.piKeys button').first.evaluate('e=>e.offsetHeight')
        page.click('[data-record="2"]')
        expect(saved.locator(".piKeys")).to_contain_text("프리인퓨전 미실시")
        assert saved.locator('.piKeys span').first.evaluate('e=>e.offsetHeight')==edge_height==40
        assert page.evaluate("""()=>{
          const r={mode:'espresso',smart:true,points:[[0],[.1],[.2]],temps:[]}
          if(infusionNote(r,false)!=='프리인퓨전 정보 없음')return false
          captureEspresso(r,{pi_n:0,hist_n:1},false)
          if(infusionNote(r,false)!=='프리인퓨전 미실시')return false
          captureEspresso(r,{pi_n:2,hist_n:2},false)
          if(infusionNote(r,false)!=='프리인퓨전 중 종료')return false
          captureEspresso(r,{pi_n:2,hist_n:3},false)
          return infusionEnd(r)===.2&&!infusionNote(r,false)
        }""")
        page.click("[data-source=machine]")
        expect(saved.locator(".missingTemp")).to_be_visible()
        expect(saved.locator('svg [data-time="6"]')).to_have_count(1)
        expect(saved.locator("[data-line=weight]")).to_have_count(1)
        expect(saved.locator(".massReading")).to_contain_text("36.0 g")
        assert page.evaluate("""()=>{
            const orig=archive
            const missing={...orig,points:orig.points.map(p=>p.slice())}
            missing.points[5][1]+=1
            if(!archiveWeight(orig).linked||archiveWeight(missing).linked||orig.points[5][3]!==null)return false
            showTraces($('savedTraces'),missing)
            const chart=$('savedTraces')
            const ok=chart.querySelector('[data-final="0"]')&&!chart.querySelector('[data-line=weight]')&&
              chart.querySelector('.massReading').textContent.includes('36.0 g')
            showTraces(chart,orig)
            return !!ok
        }""")
        saved.locator("[data-compare]").select_option("1")
        expect(saved.locator("[data-line=group]")).to_have_count(1)
        expect(saved.locator(".missingTemp")).to_contain_text("기준")
        page.click("[data-source=local]")
        tab("home")
        # A reference selected before the shot survives the blank tare stage.
        pick.select_option("0")
        page.click("#demoShot")
        wait("live.zero_wait && live.sw===126.4")
        expect(page.locator("#phase")).to_contain_text("영점")
        expect(page.locator("#tare")).to_be_disabled()
        expect(page.locator("#autoTare")).to_be_disabled()
        assert page.evaluate("!run && history.length===5 && !live.flow && !live.pressure")
        assert page.locator("#metrics .metric strong").all_text_contents() == ["0.0s","0.00bar","0.00mL/s","0.0g"]
        shot("auto-tare",".overview")
        wait("live.zero_wait && live.sw===0")
        wait("run?.temps.length>=2")
        assert page.evaluate("!live.zero_wait && history.length===5 && run.points[0][0]===0 && run.points[0][3]===0")
        expect(live.locator(".piKeys")).to_contain_text("진행 중")
        expect(live.locator('svg [data-edge="0"]')).to_have_count(0)
        expect(live.locator('svg [data-edge="1"]')).to_have_count(2)
        pick.select_option("0")
        wait("run?.piEnd===5")
        expect(live.locator('svg [data-time="5"]')).to_have_count(2)
        expect(live.locator('[data-line=scale][data-ref="0"]')).to_have_count(1)
        live.locator("[data-trace=scale]").click()
        wait("run?.points.length>=145")
        assert page.evaluate("new Set(run.temps.map(p=>p[2])).size>3")
        expect(live.locator("[data-line=scale]")).to_have_count(0)
        # With no time selected, compare against the same elapsed time,
        # not the historical shot's final mass.
        assert page.evaluate("""() => {
            const t=run.points.at(-1)[0]
            const prior=history[0].points.find(p=>p[0]===t)
            return $('legend').querySelector('[data-trace=weight] small').textContent==='비교 '+prior[3].toFixed(1)+' g'
        }""")
        shot("live","#monitor")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        assert page.evaluate("history.length===6 && history[0].piEnd===5 && history[0].temps.length>12")
        page.reload()
        wait("connected && br && result")
        expect(live.locator('svg [data-time="5"]')).to_have_count(2)
        expect(live.locator("[data-line=steam]")).to_have_count(1)
        expect(live.locator("[data-trace=scale]")).to_have_attribute("aria-pressed","false")
        expect(live.locator("[data-line=scale]")).to_have_count(0)
        tool("all")
        expect(live.locator("[data-line=scale]")).to_have_count(1)
        tab("brew")
        page.click("#demoShot")
        wait("live.zero_wait && live.scr===3 && !run")
        wait("run?.mode==='brew' && run.temps.length>4")
        assert plot_height(live) == normal
        pick.select_option("0")
        assert not pick.locator("option").filter(has_text="Espresso").count()
        expect(live.locator("[data-line=steam]")).to_have_count(2)
        expect(live.locator("svg [data-edge]")).to_have_count(0)
        expect(live.locator("[data-trace=weight]")).to_contain_text("주입량")
        wait("run?.points.at(-1)[0]>=20")
        shot("pour","#monitor")
        page.click("#demoShot")
        wait("!run && live.scr===1")
        page.click("#demoOnline")
        tab("history")
        expect(saved.locator("[data-line=group]")).to_have_count(1)
        saved.locator("[data-compare]").select_option("0")
        expect(saved.locator("[data-line=group]")).to_have_count(2)
        assert not errors, errors
        assert set(requests) == {URL}, requests
        print("PASS", engine, "auto-tare, axis colors, filters, PI, temperature and BLE, cursor, fullscreen, overlay,"
              " legacy history, export, reload, shot + brew, offline, 320–1420px")
    finally:
        if errors:
            print(errors)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engines",nargs="*",default=["chromium","webkit"])
    parser.add_argument("--screenshots",type=Path)
    args = parser.parse_args()
    if args.screenshots:
        args.screenshots.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        for name in args.engines:
            exercise(pw,name,args.screenshots)
