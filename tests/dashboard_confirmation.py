"""Receipt/readback, timeout and stale response tests with no hardware access."""
from pathlib import Path
import os
import shutil
import sys

from playwright.sync_api import sync_playwright, expect
from dashboard_preview import URL, HTML


def exercise(browser):
    page = browser.new_page(viewport={'width': 1370,'height': 1050},locale='ko-KR')
    page.set_default_timeout(7000)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/*', lambda r: r.fulfill(body=HTML,content_type='text/html;charset=utf-8')
               if r.request.url==URL else r.abort())
    page.goto(URL)
    def wait(expr):
        page.wait_for_function('()=>!!('+expr+')')
    def key(name):
        if name=='stop':
            return page.locator('#stopDock [data-stop=stop]')
        return page.locator('[data-motion='+name+']')
    def snap(name,selector):
        if os.getenv("SHOTS"):
            page.locator(selector).screenshot(path=Path(os.environ["SHOTS"])/(name+'.png'))
    wait('connected && live.ops & 1 && info')
    page.locator('#controlDetails summary').click()
    expect(page.locator('#controlRows')).to_contain_text("허용됨")
    # Hold a real GET on the wire, allow the POST to return and release
    # the old snapshot. Only the next fresh GET may dismiss the stop dock.
    page.evaluate("""()=>{
      const send=window.fetch
      window.logCommands=[]
      window.fetch=async(url,init)=>{
        if(url==='/ctl'){
          logCommands.push(JSON.parse(init.body).cmd)
          if(window.noAck)throw Error('test network')
          if(window.holdPost)await new Promise(r=>{window.releasePost=r})
        }
        const response=await send(url,init)
        if(url.startsWith('/live?')&&window.holdLive){
          await new Promise(r=>{window.releaseLive=r})
          window.releaseLive=null
        }
        return response
      }
    }""")
    key('steam').click()
    wait("controlCheck?.confirmed&&live.ops&16")
    expect(page.locator('#controlSummary')).to_contain_text("시작 확인")
    page.click("nav [data-tab=espresso]")
    page.evaluate("window.holdLive=true")
    wait("window.releaseLive")
    page.evaluate("window.holdPost=true")
    key('stop').click()
    wait("window.releasePost")
    expect(page.locator('#stopState')).to_have_text("정지 요청 중")
    expect(key('stop')).to_be_disabled()
    page.evaluate("holdPost=false;releasePost()")
    wait("!motionPending")
    expect(page.locator('#controlSummary')).to_contain_text("접수")
    expect(page.locator('#stopState')).to_have_text("정지 확인 중")
    page.evaluate("window.old=releaseLive;releaseLive()")
    wait("window.releaseLive&&releaseLive!==old")
    assert page.evaluate("!controlCheck.done")
    expect(page.locator('#stopDock')).to_be_visible()
    page.evaluate("holdLive=false;releaseLive()")
    wait("controlCheck.confirmed&&!live.act")
    expect(page.locator('#controlSummary')).to_contain_text("정지 확인")
    expect(page.locator('#stopDock')).to_be_hidden()
    assert page.evaluate("live.heat&&live.steam&&logCommands.join()==='steam,stop'")
    wait("Date.now()>=cooldown")
    page.click('nav [data-tab=home]')
    snap('confirmed','.machineBox')
    # Accepted stop, but none of the new board frames arrived on time.
    # No new action (including partial replacement) may hide this warning.
    page.click('#demoSteam')
    wait('machineActivity().steam')
    page.click('nav [data-tab=espresso]')
    page.evaluate("window.holdLive=true")
    wait("window.releaseLive")
    key('stop').click()
    wait("!motionPending&&controlCheck.ack&&controlCheck.uncertain")
    expect(page.locator('#stopDock')).to_be_visible()
    expect(page.locator('#stopAlert')).to_contain_text("직접 정지")
    expect(page.locator('#controlRows')).to_contain_text("접수됨")
    assert page.evaluate("logCommands.join()==='steam,stop,stop'&&!controlCheck.done")
    page.evaluate("holdLive=false;releaseLive()")
    wait("controlCheck.confirmed&&!machineActivity().steam")
    expect(page.locator('#stopDock')).to_be_hidden()
    assert page.evaluate("logCommands.length===3")
    # A failed stop remains visible, even with a revoked controller grant.
    page.click('#demoSteam')
    wait('machineActivity().steam')
    page.evaluate('window.noAck=true')
    key('stop').click()
    expect(page.locator('#stopAlert')).to_contain_text("직접 정지")
    page.click('#demoAccess')
    page.click('#demoChange')
    wait("!live.ctl")
    expect(page.locator('#stopAlert')).to_be_visible()
    expect(page.locator('#stopDock [data-stop=stop]')).to_be_disabled()
    page.locator('#demoOnline').click()
    wait('!connected')
    expect(page.locator('#stopAlert')).to_be_visible()
    snap('offline-stop','#stopDock')
    page.click('#demoOnline')
    wait("connected&&machineActivity().steam")
    assert page.evaluate("logCommands.join()==='steam,stop,stop,stop'")
    page.click('#demoSteam')
    wait('controlCheck.confirmed&&!machineActivity().steam')
    expect(page.locator('#stopDock')).to_be_hidden()
    expect(page.locator('#controlRows')).to_contain_text("응답 미확인")
    expect(page.locator('#controlRows')).to_contain_text("읽기 전용")
    assert page.evaluate("logCommands.length===4")
    print('PASS',browser.browser_type.name,'real dispatch sequence, stale poll, failed stop, revocation and reconnect without retries')
    # Stale/invalid telemetry must not confirm a stop. A targeted stop may
    # complete while a second operation continues. A reboot is distinct.
    assert page.evaluate("""()=>{
      clearTimeout(timer)
      const check=(op,l,applied)=>{
        const n=++controlPoll
        live={link_ok:1,act:1,ops:2,wand:{boot:21},uptime_ms:300,ctl:1,ticket:'12345678'}
        setDose(null);beginControlCheck(op);controlReceipt(true,'accepted',null,applied)
        live={...live,act:0,ops:0,uptime_ms:301,...l}
        checkController(n+1,performance.now())
        return controlCheck.confirmed===true
      }
      return !check('stop',{link_ok:0})&&!check('stop',{uptime_ms:300})&&
       !check('stop',{pump_cmd:12})&&!check('stop',{board_ms:300,pump_cmd:0},300)&&
       !check('stop',{board_ms:301,pump_cmd:0},302)&&!check('stop',{pump_cmd:0},300)&&
       !check('stop',{board_ms:303,pump_cmd:0},300)&&!check('stop',{board_ms:301,uptime_ms:850,pump_cmd:0},300)&&
       check('stop',{board_ms:301,pump_cmd:0},300)&&laterTick(3,4294967293)&&
       !check('stop',{drive:{running:1}})&&!check('stop',{ops:2})&&
       !check('stop',{act:0,scr:3,brief:{st:1}})&&!check('stop',{steam_elapsed_s:0})&&
       !check('stop',{wand:{boot:22}})&&check('soff',{act:1,ops:2})&&
       check('brewoff',{act:4,ops:18,pump_cmd:0})&&!check('brewoff',{act:1})&&
       !check('brewoff',{pump_cmd:15})&&!check('brewoff',{scr:3,brief:{st:1}})&&
       check('endpurge',{act:1,ops:2})&&check('endflush',{})&&check('endhot',{})&&
       check('heat',{heat:1})&&check('hoff',{heat:0})&&check('sheat',{steam:1})&&check('shoff',{steam:0})
    }""")
    # Reload during a lost receipt. The warning survives in this tab,
    # while the next page has no command credentials or request to replay.
    page.reload()
    wait('connected&&info&&!live.ctl')
    page.click('#pairButton')
    wait('live.pair')
    page.click('#demoAccess')
    page.click('#demoChange')
    wait("connected&&live.ctl&&live.ops&4")
    page.click('#demoSteam')
    wait("machineActivity().steam")
    page.click("nav [data-tab=espresso]")
    page.evaluate("""()=>{
      const send=window.fetch
      window.fetch=(url,init)=>url==='/ctl'?Promise.reject(Error('lost')):send(url,init)
    }""")
    key('stop').click()
    expect(page.locator('#stopAlert')).to_contain_text('직접 정지')
    page.add_init_script("""window.addEventListener('DOMContentLoaded',()=>{
      const send=window.fetch
      window.commandCount=0
      window.freeze=true
      window.fetch=async (url,init)=>{
        if(url==='/ctl')commandCount++
        if(url.startsWith('/live?')&&window.freeze&&controlCheck?.uptime!=null)
          await new Promise(resolve=>{window.releaseSecond=resolve})
        return send(url,init)
      }
    },true)""")
    page.reload()
    wait("controlCheck?.restored&&connected&&window.releaseSecond")
    expect(page.locator('#stopAlert')).to_contain_text('직접 정지')
    expect(key('shot')).to_be_disabled()
    assert page.evaluate("!controlCheck.done&&sessionStorage.getItem(stopNoticeKey)==='1'&&commandCount===0")
    page.evaluate("freeze=false;releaseSecond()")
    wait('controlCheck.confirmed')
    expect(page.locator('#stopDock')).to_be_hidden()
    expect(page.locator('#controlSummary')).to_contain_text('현재 정지 상태')
    assert page.evaluate('sessionStorage.getItem(stopNoticeKey)===null&&commandCount===0')
    print('PASS',browser.browser_type.name,'unconfirmed stop across reload, two new reads, zero repeated requests')
    assert not errors,errors
    page.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium','webkit']:
            engine=getattr(pw,name)
            browser=engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            try:
                exercise(browser)
            finally:
                browser.close()
