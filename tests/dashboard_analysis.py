"""Check goals, measurement quality, the two stores and JSON without a machine."""
import argparse
import json
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright, expect
from dashboard_preview import HTML, URL


def exercise(browser, out, traces):
    name=browser.browser_type.name
    page=browser.new_page(viewport={'width':1370,'height':1150},locale='ko-KR', timezone_id='Asia/Seoul')
    page.set_default_timeout(12000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.route("**/*",lambda r:r.fulfill(body=HTML,content_type="text/html;charset=utf-8") if r.request.url==URL else r.abort())
    def wait(expr):
        page.wait_for_function("()=>!!("+expr+")")
    def snap(tag,sel):
        if out:page.locator(sel).screenshot(path=out/f'{name}-{tag}.png')
    page.goto(URL)
    wait('connected&&info&&history.length===5&&result')
    page.evaluate('document.fonts.ready')
    page.click('#demoReview')
    wait("result?.smart&&$('controlDetails').open")
    panel=page.locator('#liveAnalysis')
    expect(panel).to_contain_text('스마트 추출 결과')
    expect(panel).to_contain_text('예측 정지')
    expect(page.locator('#metrics')).to_be_hidden()
    expect(panel).to_contain_text('-1.00 s')
    expect(panel).to_contain_text('+0.2 g')
    expect(panel).to_contain_text('+0.35 g')
    for width in (320,390,834,1024,1370):
        page.set_viewport_size({'width':width,'height':1190})
        assert page.evaluate("""()=>{
          const box=$('liveAnalysis')
          return box.scrollWidth<=box.clientWidth&&[...box.querySelectorAll('div,strong,b,small')].every(e=>e.scrollWidth<=e.clientWidth+1)
        }"""),width
        if width in (390,1370):snap('smart-'+str(width),'#liveAnalysis .smartAnalysis')
    assert page.evaluate("""()=>{
      const r=result,o=r.outcome
      for(const status of ['no_scale','pending','cup_moved','scale_lost','unstable','interrupted','other']){
        const bad={...r,outcome:{...o,status}}
        const a=smartAnalysis(bad)
        if(shotWeight(bad)!==o.stop_g||a.weight_error_g!=null||a.runoff_g!=null||a.prediction_error_g!=null||
           a.settled_g!=null||analysisPanel(bad).includes('36.2'))return false
      }
      const prev=info
      try{
        const finish=[0,360,8100,380,200,4,-32768]
        const x={mode:'espresso',points:[[0,0,0,0]],driveId:2,completedShot:1}
        const poll={wait:4,work:5,ms:120,retried:false}
        const l={hist_n:80,drive:{id:2,origin_ms:10000},uptime_ms:18100}
        info={signal_ms:17900,wifi_dbm:-62,scale_stage:6,scale_error:0,frames:89,links:3,
              age_ms:17,registered:'private'}
        recordPoll(x,l,poll,100)
        recordPoll(x,{...l,uptime_ms:18800},poll,2800)
        if(x.linkSamples.length!==1||x.linkSamples[0].ms!==7900||
           x.linkSamples[0].wifi_dbm!==-62||x.pollDelays[0].machine_gap_ms!==700||
           x.pollDelays[0].gap_ms!==2700||JSON.stringify(x).includes('private'))return false
        const issues=['missing_sample','link_changed','tare_changed','stale_sample','invalid_weight','weight_mismatch']
        for(const [i,issue] of issues.entries()){
          x.outcome=readFinish({finish,scale_diag:[i+1,150,17,21,54,1,13]})
          const o=exportShot(x).record.outcome
          if(o.scale_diag.issue!==issue||o.scale_diag.clock_ahead_ms!==13||
            o.scale_diag.issue_ms!==150||o.settled_g!=null||shotWeight(x)!==38||
            !analysisPanel({...x,smart:true}).includes(scaleIssueText(o))||
            finishRows(x).at(-1)[1]!==scaleIssueText(o))return false
        }
        if(!scaleIssueText(readFinish({finish})).includes('원인 미기록')||
           readFinish({finish,scale_diag:[99,0,0,0,0,0,0]}).scale_diag)return false
      }finally{info=prev}
      for(const mask of [0,1,2,3]){
        const a=smartAnalysis({...r,outcome:{...o,target_s:mask&1?25:null,target_g:mask&2?36:null}})
        if(num(a.weight_error_g)!==!!(mask&2)||num(a.time_error_s)!==!!(mask&1))return false
      }
      const x={mode:'espresso',name:'프로필',points:[],drive:[[0,'profile']]}
      if(smartAnalysis(x)||analysisPanel(x))return false
      for(const rev of ['00000001','00000001','00000002'])
       captureContext(x,{uptime_ms:200,prof:x.name,drive:{local:'1.0',origin_ms:100,profile:{cur:0,rev}}})
      const data=exportShot(x)
      if(data.profile_revisions.length!==2||data.methods[0]!=='profile'||data.local_version!=='1.0')return false
      return readFinish({finish:[0,0,0,0,0,0,0]})===null &&
       !readFinish({finish:[30,360,25000,333,141,2,360],tail:[[100,335],[90,337]]})
    }""")
    for p in traces:
        r=json.loads(p.read_text())['record']
        assert page.evaluate("""r=>{
          const a=smartAnalysis(r)
          return a&&a.weight_error_g===null&&a.time_error_s===null&&a.stop_s===null&&
           a.settled_g===null&&a.stop_reason===r.end&&analysisPanel(r).includes('안정 무게 기록 없음')
        }""",r)
    page.click('nav [data-tab=history]')
    page.click('[data-source=local]')
    page.click('[data-record="2"]')
    expect(page.locator('#record .smartAnalysis')).to_contain_text('안정 무게')
    with page.expect_download() as download:page.click('[data-save=json]')
    data=json.loads(download.value.path().read_text())
    a=data['smart_analysis']
    assert data['source']=='browser' and data['methods']==['smart']
    assert a['time_error_s']==-1 and a['weight_error_g']==.2 and a['predicted_extra_g']==1.85 and a['runoff_g']==2.2 and a['prediction_error_g']==.35
    page.click('[data-source=machine]')
    wait('cloud.length>=3')
    page.click('[data-record="2"]')
    wait("archive?.smart&&archive?.outcome?.status==='stable'")
    expect(page.locator('#record .smartAnalysis')).to_contain_text('예측 정지')
    for width,height in [(1180,820),(820,1180)]:
        page.set_viewport_size({'width':width,'height':height})
        sizes=page.locator('.recordTop :is(.origin.machine,#pinShot)').evaluate_all('xs=>xs.map(x=>x.offsetHeight)')
        assert sizes==[40,40],sizes
    snap('machine-tags','.recordTop')
    page.set_viewport_size({'width':1370,'height':1150})
    with page.expect_download() as download:page.click('[data-save=json]')
    archived=json.loads(download.value.path().read_text())
    assert 'pump_cmd_pct' not in archived['columns']
    expect(page.locator('#record .row').filter(has_text="최종 무게")).to_contain_text("36.2 g")
    expect(page.locator('#record .row').filter(has_text="정지 시 무게")).to_contain_text("34.0 g")
    assert archived['source']=='machine' and archived['smart_analysis']==a,(archived['smart_analysis'],a)
    snap('machine-smart','#record')
    page.reload()
    wait('connected&&info&&cloud.some(r=>r.smart)')
    page.click('#demoOnline')
    wait('!connected')
    page.click('nav [data-tab=history]')
    page.click('[data-source=machine]')
    # Only completed downloads are visible offline. Resolve by name, as
    # background fetches for earlier slots may still be pending at reload.
    page.locator('#records [data-record]').filter(has_text='스마트 추출').first.click()
    expect(page.locator('#record .smartAnalysis')).to_contain_text('+0.2 g')
    page.click('[data-source=local]')
    page.click('[data-record="2"]')
    expect(page.locator('#record .smartAnalysis')).to_contain_text('+0.2 g')
    assert not errors,errors
    print('PASS',name,'4 target masks, no stale final, changed revisions, exports and offline results from both sources, legacy traces',len(traces))
    page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engines',nargs='*')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--legacy',type=Path,action='append',default=[])
    args=parser.parse_args()
    if args.out:args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        for name in args.engines or ['chromium','webkit']:
            engine=getattr(pw,name)
            browser=engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            try:
                exercise(browser,args.out,args.legacy)
            finally:
                browser.close()
