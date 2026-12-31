"""Source-only regression checks for the dock, compact brew polling and touch editing."""
import shutil
import sys

from playwright.sync_api import sync_playwright, expect

from dashboard_preview import HTML, URL


def exercise(browser):
    name=browser.browser_type.name
    p=browser.new_page(viewport={'width':390,'height':844},locale='ko-KR',has_touch=True)
    p.set_default_timeout(9000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html;charset=utf-8')
            if r.request.url==URL else r.abort())

    def wait(expr):
        p.wait_for_function('()=>Boolean('+expr+')')

    def ready():
        p.goto(URL)
        wait('connected && info?.edit && live?.ticket && profiles && br && detail && result')
        p.evaluate('document.fonts.ready')

    def dock():
        expect(p.locator('#stopDock')).to_be_visible()
        assert p.locator('#stopDock button:visible').evaluate_all("""keys=>keys.length>0&&keys.every(k=>{
          const b=k.getBoundingClientRect()
          return !k.disabled&&b.top>=0&&b.left>=0&&b.bottom<=innerHeight&&b.right<=innerWidth&&
            k.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
        })""")

    ready()
    p.tap('[data-motion=shot]')
    wait('run && run.points.length>3')
    expect(p.locator('#stopDock')).to_be_hidden()
    expect(p.locator('[data-motion=shot]')).to_contain_text('추출 정지')
    p.tap('[data-motion=steam]')
    wait('run && live.ops&16')
    p.tap('#liveTraces [data-tool=wide]')
    expect(p.locator('#wideTraces #stopDock [data-stop=soff]')).to_be_visible()
    for w,h in [(320,568),(390,844),(820,1100),(1280,800)]:
        p.set_viewport_size({'width':w,'height':h})
        for pos in ('0','d.scrollHeight'):
            p.evaluate("()=>{const d=$('wideTraces');d.scrollTop="+pos+"}")
            dock()
    p.tap('[data-stop=soff]')
    wait('run && !(live.ops&16) && !motionPending')
    expect(p.locator('[data-stop=soff]')).to_be_hidden()
    p.tap('[data-stop=stop]')
    wait('!run && !live.act && !motionPending')
    expect(p.locator('#stopDock')).to_be_hidden()
    p.tap('#wideClose')
    wait("!modalScroll && $('stopDock').parentNode===document.body")
    print('PASS',name,'visible stop controls on scroll, wide graph, steam-only stop and full stop')

    # A gesture crossing the end of a dose must never issue a new start.
    p.set_viewport_size({'width':390,'height':844})
    ready()
    p.evaluate("""()=>{
      const fn=window.fetch
      window.opsSent=[]
      window.fetch=(url,o)=>{if(url==='/ctl')opsSent.push(JSON.parse(o.body).cmd);return fn(url,o)}
    }""")
    p.tap('[data-motion=purge]')
    wait("dose?.kind==='purge' && !motionPending")
    button=p.locator('[data-motion=purge]')
    button.hover()
    p.mouse.down()
    wait('!dose && !live.act')
    p.mouse.up()
    p.wait_for_timeout(250)
    assert p.evaluate("opsSent.join(',')==='purge' && !dose")
    expect(button).to_be_enabled()
    button.press('Space')
    wait("dose?.kind==='purge' && !motionPending")
    button.focus()
    p.keyboard.down('Space')
    wait('!dose && !live.act')
    p.keyboard.up('Space')
    p.wait_for_timeout(250)
    assert p.evaluate("opsSent.join(',')==='purge,purge' && !dose")
    print('PASS',name,'late pointer and space releases after timed steam cannot start another cycle')

    # No extra /brew when the local plan and the LCD revision agree.
    # Changing the local revision must force one refresh, as must older LCDs.
    p.tap('nav [data-tab=brew]')
    p.evaluate("""()=>{
      const fn=window.fetch
      window.reads=0;window.legacy=false
      window.fetch=async(url,o)=>{
        if(url==='/brew')reads++
        const res=await fn(url,o)
        if(legacy&&url.startsWith('/live?')){
          const body=await res.json();delete body.brief
          return new Response(JSON.stringify(body))
        }
        return res
      }
    }""")
    p.tap('#demoShot')
    wait("run?.mode==='brew' && run.points.length>1 && !busy")
    seq=p.evaluate('reads=0;live.seq')
    wait('live.seq>='+str(seq+5))
    assert p.evaluate("reads===0 && live.brief.rev===br.ps[br.cur].rev")
    p.evaluate("br.ps[br.cur].rev='changed'")
    wait('reads===1 && br.ps[br.cur].rev===live.brief.rev')
    seq=p.evaluate('live.seq')
    wait('live.seq>='+str(seq+3))
    assert p.evaluate('reads===1')
    p.evaluate('legacy=true')
    wait("reads>=3 && run?.mode==='brew'")
    expect(p.locator('#stopDock')).to_be_hidden()
    expect(p.locator('[data-motion=shot]')).to_contain_text('브루잉 정지')
    p.tap('[data-motion=shot]')
    wait("!run && !live.act && controlCheck?.op==='brewoff' && controlCheck.confirmed")
    print('PASS',name,'brew snapshot reuse, edited preset refresh, legacy fallback and stop')

    ready()
    p.tap('nav [data-tab=espresso]')
    assert p.evaluate("""()=>{
      const list=$('profiles'),r=list.getBoundingClientRect(),a=list.querySelector('.active').getBoundingClientRect()
      return a.top>=r.top&&a.bottom<=r.bottom
    }""")
    top=p.evaluate("$('profiles').scrollTop=90;$('profiles').scrollTop")
    p.fill('#findE','xx_empty_xx')
    expect(p.locator('#espresso .empty:visible')).to_have_count(1)
    expect(p.locator('#sheetE')).to_be_hidden()
    p.fill('#findE','')
    assert abs(p.evaluate("$('profiles').scrollTop")-top)<1
    for tab,start,field,value in [('espresso','newE','nm','오늘의에스프레소프로필'),('brew','newB','r0_2','9.5')]:
        p.tap('nav [data-tab='+tab+']')
        p.tap('#'+start)
        if field!='nm':
            p.fill('#nm','필터')
        p.fill('#'+field,value)
        p.evaluate("$('editor').scrollTop=$('editor').scrollHeight")
        p.tap('#save')
        expect(p.locator('#'+field)).to_be_focused()
        p.set_viewport_size({'width':390,'height':389})
        p.wait_for_function("""()=>{
          const e=$('editor'),f=document.activeElement,b=f.getBoundingClientRect()
          return e.open&&!f.validity.valid&&b.top>=e.querySelector('.dialogHeading').getBoundingClientRect().bottom&&
            b.bottom<=e.querySelector('.dialogFoot').getBoundingClientRect().top
        }""")
        p.set_viewport_size({'width':390,'height':844})
        p.tap('#cancel')
    print('PASS',name,'selection visibility, empty-state search, list position and focused error with a small viewport')
    assert not errors,errors
    p.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for name in sys.argv[1:] or ['chromium','webkit']:
            engine=getattr(pw,name)
            browser=engine.launch(executable_path=shutil.which('chromium') if name=='chromium' else engine.executable_path)
            try:
                exercise(browser)
            finally:
                browser.close()
