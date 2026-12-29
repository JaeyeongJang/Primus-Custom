"""Offline browser exercise of independent steam and overlapping extractions."""
from dashboard_preview import HTML, URL
from playwright.sync_api import sync_playwright
import json, shutil
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'))
 p=b.new_page(viewport={'width':1250,'height':950},locale='ko-KR')
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html;charset=utf-8') if r.request.url==URL else r.abort())
 def wait(expr):
    try:p.wait_for_function("() => Boolean("+expr+")",timeout=8500)
    except Exception:
        print(expr,errors,p.locator('body').inner_text()[:400]);raise
 def download(css):
    with p.expect_download(timeout=4000) as item:p.locator(css).click()
    return json.loads(item.value.path().read_text())
 p.goto(URL);wait('connected')
 # Exercise 1–2 second purges around a real session. Recovery time must
 # never push a short opening over the threshold, even in a single HTTP poll.
 assert p.evaluate('''()=>{
    const burst=(session,start_ms,duration_ms)=>({
      session,boot:321,start_ms,duration_ms,driveIds:[91],status:'ready',
      points:[[0,175,190,70,5,'running',91],[duration_ms,170,175,30,5,'recovering',null],
              [duration_ms+4000,175,175,10,5,'ready',null]]})
    const shot={steamBoot:321,driveId:91,origin_ms:1000,temps:[[0,93,91,171],[6,93,91,173],[15,93,91,174]]}
    const before=burst(1,1000,1200),main=burst(2,8000,3000),after=burst(3,17000,1800)
    const saved=steamLog
    steamLog=[after,main,before]
    try{
      const series=steamSeries(shot)
      // A second pass can start before the shot, with temperature samples
      // missing from its beginning. Keep times on the original valve clock.
      const early=burst(5,500,3500)
      early.partial=true
      early.points[0][0]=1000
      steamLog.push(early)
      const record={...shot,mode:'espresso',points:[[0,0,0,0],[16,6,2,30]],piSamples:0}
      const el=document.createElement('div')
      el.id='steamRangeTest'
      showTraces(el,record)
      const markers=sel=>[...el.querySelectorAll(sel)]
      const times=key=>markers('[data-plot=temperature] [data-wand-'+key+']').map(b=>b.getAttribute('data-wand-'+key)).join()
      if(times('start')!=='-0.5,7'||times('stop')!=='3,10'||
         markers('[data-wand-active]').length!==2||markers('.piKeys button').length!==0||
         markers('.wandDuration b').map(b=>b.textContent).join()!=='3.5초,3.0초')return false
      showTraces(el,{...record,previewRate:4})
      if(times('start')!=='-2,28'||times('stop')!=='12,40'||
         markers('.wandDuration b').map(b=>b.textContent).join()!=='3.5초,3.0초')return false
      steamLog.pop()
      return !showSteamCurve(burst(4,0,2999))&&showSteamCurve(main)&&
       steamLog.find(showSteamCurve)===main&&series.spans.length===1&&series.spans[0].stop===10&&
       series.points[0][0]===7&&steamTemperature(shot).map(p=>p[3]).join()==='171,173,175,170,175,174'&&
       steamExport(steamForShot(shot)).steam.map(w=>w.usage).join()==='short,steam,short'
    }finally{steamLog=saved}
 }''')
 p.click('#demoSteam');wait("steamLog[0]?.points.length>=3")
 assert p.locator('#liveSteam').is_hidden()
 wait("steamUsage(steamLog[0])==='steam'&&!document.querySelector('#liveSteam').hidden")
 assert p.evaluate('steamLog[0].points[0][0]===0')
 base=p.locator('#plot').bounding_box()['height']
 def check_plots():
    heights=p.locator('#monitor .traceArea:visible').evaluate_all('a=>a.map(el=>el.getBoundingClientRect().height)')
    assert len(heights)>=2 and all(v==base for v in heights),heights
 def check_power(root):
    assert root.locator('[data-axis=wandPower] text').all_text_contents()==['0','25','50','75','100']
 def check_steam_area(panel,closed):
    assert not panel.locator('.wandStart,.wandEnd,.steamSummary button').count()
    assert not panel.locator('[data-plot=extraction] :is([data-wand-start],[data-wand-stop],[data-wand-active])').count()
    panel=panel.locator('[data-plot=temperature],[data-plot=steam]')
    assert panel.locator('[data-wand-start]').count()==1
    assert panel.locator('[data-wand-stop]').count()==int(closed)
    assert panel.locator('[data-wand-active]').count()==1
    assert panel.locator('[data-wand-active]').evaluate_all('''rects=>rects.every(rect=>{
      const plot=rect.ownerSVGElement
      const start=plot.querySelector('[data-wand-start]'),stop=plot.querySelector('[data-wand-stop]')
      const x=+rect.getAttribute('x'),w=+rect.getAttribute('width')
      return start.hasAttribute('stroke-dasharray')&&w>0&&Math.abs(x-start.getBBox().x)<.01&&
       (!stop||Math.abs(x+w-stop.getBBox().x)<.01)
    })''')
 check_power(p.locator('#liveSteam'))
 check_steam_area(p.locator('#liveSteam'),False)
 check_plots()
 p.click('#liveSteam [data-trace=wandPower]')
 assert p.locator('#liveSteam [data-line=wandPower]').count()==0
 check_plots()
 p.click('#liveSteam [data-tool=all]')
 p.click('#liveSteam [data-tool=wide]')
 assert p.locator('#wideView [data-line=wandPower]').count()==1
 p.click('#wideClose')
 p.locator('#liveSteam').screenshot(path='build/steam-monitor.png')
 for width in [320,390,768,1250]:
    p.set_viewport_size({'width':width,'height':990})
    p.wait_for_timeout(120)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
 p.click('#demoSteam');wait("steamLog[0].status==='ready'")
 check_steam_area(p.locator('#liveSteam'),True)
 assert p.locator('#liveSteam [data-save]').inner_text()=='측정 데이터 저장'
 first=download('#liveSteam [data-save]')
 w=first['steam'][0]
 assert w["usage"]=="steam" and not w['partial'] and len(first['steamColumns'])==7 and not w['driveIds'] and w['min_c']<175 and w['recovery_ms']>0
 print('PASS standalone',w['duration_ms'],w['min_c'],flush=True)
 p.click('#demoShot');wait('run?.driveId>0')
 p.click('#demoSteam');wait("steamLog[0].driveIds.length===1&&steamLog[0].points.length>3")
 assert not p.locator('#liveTraces [data-line=wandPower]').count()
 wait("steamUsage(steamLog[0])==='steam'&&document.querySelector('#liveTraces [data-line=wandPower]')")
 assert p.locator('#liveSteam').is_hidden()
 assert p.locator('#liveTraces .curveBlock:visible').count()==2
 plot=p.locator('#liveTraces [data-plot=temperature]')
 check_power(plot)
 check_plots()
 for key in ['boiler','group','steam','wandTarget','wandPower']:
    assert plot.locator('[data-line='+key+']').count()==1
 check_steam_area(p.locator('#liveTraces'),False)
 assert p.locator('#liveTraces .wandDuration b').inner_text().endswith('초')
 plot.locator('[data-trace=wandPower]').click()
 assert not plot.locator('[data-line=wandPower]').count()
 assert plot.locator('[data-line=steam]').count()==1
 plot.locator('[aria-pressed=true]').evaluate_all('buttons=>buttons.forEach(b=>b.click())')
 assert not plot.locator('[data-line]').count()
 check_plots()
 p.click('#liveTraces [data-tool=all]')
 check_plots()
 p.locator('#liveTraces [data-plot=temperature] .traceArea').press('Home')
 assert p.locator('#liveTraces .tracePin:visible').count()==2
 p.locator('#liveTraces [data-plot=temperature] .traceArea').press('Escape')
 wait('run?.piEnd>0')
 p.click('#demoShot');wait('!run&&result&&steamLog[0].status==="running"')
 p.click('#demoSteam');wait("steamLog[0].status==='ready'")
 p.click('nav [data-tab=history]');wait('!document.querySelector("#steamArchive").hidden')
 wait('document.querySelector("#savedTraces [data-plot=temperature] [data-line=wandPower]")')
 panel=p.locator('#savedTraces')
 tag=panel.locator('.piKeys button')
 assert tag.count()==1 and '프리인퓨전 종료' in tag.inner_text()
 check_steam_area(panel,True)
 assert panel.locator('.wandDuration b').inner_text()==p.evaluate("fmt(steamLog[0].duration_ms/1000,'초')")
 assert panel.locator('.piKeys > :nth-child(2)').evaluate("el=>el.classList.contains('wandDuration')")
 start=float(panel.locator('[data-wand-start]').get_attribute('data-wand-start'))
 stop=float(panel.locator('[data-wand-stop]').get_attribute('data-wand-stop'))
 assert abs(stop-start-p.evaluate('steamLog[0].duration_ms')/1000)<.001
 assert not panel.locator('.steamFoot [data-edge]').count()
 for width in [320,390,768,1250]:
    p.set_viewport_size({'width':width,'height':990})
    assert panel.locator('.piKeys > *').evaluate_all('(xs)=>xs.length===2&&xs[0].offsetTop===xs[1].offsetTop&&xs.every(x=>x.offsetHeight===40)')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
 tag.click()
 assert panel.locator('.tracePin:visible').count()==2
 assert abs(float(panel.locator('[data-plot=temperature] .traceArea').get_attribute('aria-valuenow'))-float(tag.get_attribute('data-edge')))<.051
 assert panel.locator('[data-trace=wandPower] b').inner_text().endswith('%')
 panel.locator('[data-tool=wide]').click()
 assert p.locator('#wideView [data-plot=temperature] [data-line=wandPower]').count()==1
 check_steam_area(p.locator('#wideView'),True)
 p.click('#wideClose')
 assert p.locator('#record [data-save]').inner_text()=='측정 데이터 저장'
 assert not p.locator('#savedSteam [data-save], #shotSteam [data-save]').count()
 shot=download('#record [data-save]')
 assert len(shot['steam'])==1 and shot['steam'][0]['driveIds']==[shot['record']['driveId']]
 assert shot['steam'][0]['points'][-1][-1] is None
 p.reload();wait('connected')
 p.click('nav [data-tab=history]');wait('document.querySelectorAll("#steamList option").length===2')
 p.select_option('#steamList',index=1)
 assert p.locator('#savedSteam [data-save]').inner_text()=='측정 데이터 저장'
 assert download('#savedSteam [data-save]')['steam']==first['steam']
 assert download('#record [data-save]')['steam']==shot['steam']
 check_steam_area(panel,True)
 p.click('nav [data-tab=home]')
 p.click('#demoShot');wait('run?.driveId>0')
 p.click('#demoSteam');wait("steamLog[0].driveIds.length===1&&steamLog[0].points.length>5")
 p.click('#demoSteam');wait('!live.steam_elapsed_s')
 p.click('#demoShot');wait('!run&&result&&!document.getElementById("demoShot").disabled')
 p.click('#demoShot');wait('run?.driveId>1')
 assert p.locator('#liveSteam').is_hidden()
 assert not p.locator('#liveTraces [data-line=wandPower],#liveTraces .wandEnd,#liveTraces [data-wand-stop],#liveTraces [data-wand-start],#liveTraces [data-wand-active],#liveTraces .wandDuration').count()
 assert not p.locator('#liveTraces [data-save]').count()
 assert p.evaluate('!exportShot(run).steam && exportShot(history[0]).steam.length===1')
 assert p.evaluate("exportShot(history[0]).steam[0].usage==='short'&&!steamSeries(history[0])")
 p.click('nav [data-tab=history]')
 wait("document.querySelector('#steamList option')?.textContent.includes('짧은 분사')")
 p.select_option('#steamList',index=0)
 assert p.locator('#savedSteam .traces').is_hidden()
 assert not p.locator('#savedSteam [data-save]').count()
 p.click('[data-source=local]')
 p.click('[data-record="0"]')
 assert download('#record [data-save]')['steam'][0]['usage']=='short'
 assert not errors,errors
 print('PASS shot + steam, JSON, reload and independent history')
 b.close()
