"""Position, weight and recipe regression checks against the standalone preview."""
import shutil
from playwright.sync_api import sync_playwright,expect
from dashboard_preview import HTML,URL
from pwa import assets,MIME


def check_reconnect_fonts(engine):
    browser=engine.launch(executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path)
    p=browser.new_page(viewport=dict(width=820,height=1180),service_workers='block',locale='ko-KR')
    p.add_init_script("""window.fetch=()=>new Promise((_,reject)=>{window.dropConnection=()=>reject(new TypeError('offline'))})
    Object.defineProperty(navigator,'serviceWorker',{value:null})""")
    files=assets()
    def respond(route):
        name=route.request.url.split('/')[-1]
        if name in files:route.fulfill(body=files[name],content_type=MIME[name])
        else:route.abort()
    p.route('**/*',respond)
    p.goto('https://primus.test/a/primus.html')
    p.wait_for_function('()=>window.dropConnection&&!document.querySelector("#home").hidden')
    def sizes():
        p.evaluate('document.fonts.ready')
        return p.evaluate("""()=>Array.from(document.querySelectorAll('#home .machineKeys button span,#temps .metric small:first-child'),el=>{
        const s=getComputedStyle(el),r=document.createRange()
        r.selectNodeContents(el)
        return [s.fontFamily,s.fontSize,s.fontWeight,r.getBoundingClientRect().width,el.offsetHeight]
        })""")
    before=sizes()
    p.evaluate("dropConnection()")
    expect(p.locator('#offline')).to_be_visible()
    p.wait_for_timeout(300)
    after=sizes()
    assert before
    expect(p.locator('#offline')).to_contain_text('머신에 자동으로 다시 연결합니다.')
    for item in ('#monitor','#scale','#selection','#temps','.machineKeys'):
        expect(p.locator(item)).to_be_visible()
    assert p.eval_on_selector_all('#temps strong','a=>a.length===3&&a.every(el=>el.firstChild.data==="--")')
    expect(p.locator('.machineKeys button:enabled,#tare:enabled,#autoTare:enabled')).to_have_count(0)
    p.click('[data-tab=device]')
    p.eval_on_selector_all('#device details','a=>a.forEach(el=>el.open=true)')
    p.wait_for_function('()=>document.querySelectorAll("#deviceCards .row").length>65',timeout=3000)
    assert p.eval_on_selector_all('#deviceCards .row','a=>a.every(el=>el.lastElementChild.textContent==="-")')
    expect(p.locator('#raw')).to_have_text('-')
    expect(p.locator('[data-probe]:enabled')).to_have_count(0)
    browser.close()
    assert before==after,(engine.name,before,after)
    assert all("NanumSquareNeo" in t[0] for t in before)


def exercise(engine):
    browser=engine.launch(executable_path=shutil.which('chromium') if engine.name=='chromium' else engine.executable_path)
    p=browser.new_page(locale="ko-KR",viewport=dict(width=1280,height=1100))
    errors=[]
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.set_default_timeout(8500)
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html;charset=utf-8') if r.request.url==URL else r.abort())
    p.goto(URL)
    p.wait_for_function("()=>connected && info && br && result && detail && profiles")
    p.evaluate('document.fonts.ready')
    for w in (1280,961,781,768,420,390,320):
        p.set_viewport_size(dict(width=w,height=950))
        p.wait_for_timeout(120)
        assert p.evaluate("""()=>{
          const live=$('liveTraces'),btn=live.querySelector('[data-trace=pressure]')
          const pos=n=>{
           $('status').textContent='연결됨 · '+n+' ms'
           const range=document.createRange()
           range.selectNodeContents(live.querySelector('.traceHelp span'))
           return [...$('tabs').children].map(el=>el.getBoundingClientRect().x).concat(range.getBoundingClientRect().y)
          }
          const before=pos(8)
          btn.click()
          const after=pos(1298)
          const ok=$('status').scrollWidth<=$('status').clientWidth+1&&document.documentElement.scrollWidth<=innerWidth&&
            getComputedStyle(btn.firstElementChild).textDecorationLine==='none'&&!live.querySelector('[data-tool=clear]')
          btn.click()
          return ok&&before.every((v,i)=>Math.abs(v-after[i])<.5)
        }"""),(engine.name,w)
    assert p.evaluate("""()=>{
      const frame=i=>({...live,state:2,hb:93,t_hw:80+i,t_gp:73+i*.5,uptime_ms:1000*i})
      const eta=Array.from({length:11},(_,i)=>preheatETA(frame(i)))
      const ok=eta[0].includes('계산')&&eta[10]==='약 30초 남음'&&
       preheatETA({...frame(11),hb:94}).includes('계산')&&preheatETA({...frame(12),heat:0})===''&&
       preheatETA({...frame(13),state:3})===''&&preheatETA({...frame(14),link_ok:0})===''
      return ok
    }""")
    expect(p.locator('#scale .scaleBattery')).to_have_text('86%')
    expect(p.locator('#monitorFoot .scaleBattery')).to_have_text('86%')
    p.click('nav [data-tab=device]')
    assert not p.locator('#deviceCards .row').count()
    for w,columns in [(1920,3),(1280,3),(1024,3),(820,2),(768,2),(390,1),(320,1)]:
        p.set_viewport_size(dict(width=w,height=980))
        assert p.evaluate("""n=>{
          const grid=$('deviceCards'), card=grid.firstElementChild
          return [...grid.children].filter(x=>x.offsetTop===card.offsetTop).length===n&&
            grid.scrollWidth<=grid.clientWidth+1&&document.documentElement.scrollWidth<=innerWidth
        }""",columns),(engine.name,w)
    p.locator('#deviceCards summary').nth(1).click()
    expect(p.locator('#deviceCards .scaleBattery')).to_have_text('86%')
    assert p.evaluate("""()=>{
      const original=info
      try{
        for(const [scale_link,battery,expected] of [[2,0,'0%'],[2,20,'20%'],[2,100,'100%'],
          [2,-1,'미수신'],[2,255,'미수신'],[2,null,'미수신'],[0,86,'미연결']]){
          info={...original,scale_link,battery}
          device()
          const e=$('deviceCards').querySelector('.scaleBattery')
          if(e.textContent!==expected||e.classList.contains('low')!==['0%','20%'].includes(expected))return false
        }
        return true
      }finally{info=original;device()}
    }""")
    p.click('nav [data-tab=home]')
    p.click('#demoHeat')
    expect(p.locator('#eta')).to_contain_text('계산')
    p.click('#demoHeat')
    expect(p.locator('#eta')).to_be_empty()
    p.click('nav [data-tab=espresso]')
    p.click('#newE')
    p.fill('#nm','한 단계')
    expect(p.locator('#steps fieldset')).to_have_count(1)
    expect(p.locator('.stageBar')).to_have_count(1)
    expect(p.locator('#r0_1')).to_have_value('30')
    p.fill('#r0_1','8')
    p.click('#add')
    p.fill('#r1_1','16')
    p.click('#add')
    p.fill('#r2_0','6.5')
    p.select_option('#r2_3','1')
    p.fill('#tg','35')
    p.click('.stageBar[data-step="1"]')
    p.click('[aria-label="2단계 삭제"]')
    assert p.input_value('#r1_0')=='6.5' and p.input_value('#tg')=='35'
    p.click('.stageBar[data-step="0"]')
    p.click('[aria-label="1단계 삭제"]')
    expect(p.locator('.dropStep')).to_be_disabled()
    assert p.input_value('#r0_0')=='6.5' and p.input_value('#tg')=='35'
    p.click('#save')
    expect(p.locator('#editor')).to_be_hidden()
    assert p.evaluate("currentRecipe(false).d.s.length===1 && currentRecipe(false).d.tg===35")
    p.click('nav [data-tab=brew]')
    expect(p.locator('#preset .pourColumn')).to_have_count(4)
    assert p.evaluate("""()=>{
      const chart=$('preset')
      const cols=[...chart.querySelectorAll('.pourColumn')]
      return !chart.querySelector('.pourBars')&&cols.every((el,i)=>el.querySelector('time').textContent===clock(br.ps[preset].s[i])
          && el.querySelector('b').textContent===br.ps[preset].g[i]+' g')
    }""")
    p.click('#newB')
    p.click('[aria-label="적심 삭제"]')
    assert p.input_value('#r0_1')=='0' and p.input_value('#r0_0')=='100' and p.input_value('#r1_1')=='75'
    assert not errors,errors
    print('PASS',engine.name,'stable layout, battery, 1–3 columns, legend, ETA, editable steps and pour graph')
    browser.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for engine in [pw.chromium,pw.webkit]:
            check_reconnect_fonts(engine)
            exercise(engine)
