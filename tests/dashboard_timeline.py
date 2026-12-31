"""Drag real espresso endpoints in the offline preview and verify stored step data."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright, expect
from profile_gestures import dot_motion
from dashboard_preview import HTML, URL


def exercise(engine, out):
    browser = engine.launch(executable_path=shutil.which('chromium') if engine.name == 'chromium'
                            else engine.executable_path)
    page = browser.new_page(viewport={'width': 834, 'height': 1140}, has_touch=True, locale='ko-KR')
    page.set_default_timeout(8000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html;charset=utf-8")
               if r.request.url == URL else r.abort())
    page.goto(URL)
    page.wait_for_function('()=>connected && profiles && br && info && !busy && result && owner')
    page.evaluate("""()=>{
       clearTimeout(timer);window.writes=0
       const original=post
       post=data=>{writes++;return original(data)}
       connected=false;problem="offline";render()
    }""")
    page.evaluate('document.fonts.ready')
    page.click('nav [data-tab=espresso]')
    page.click('#newE')
    page.fill('#nm', '오후의 에스프레소')
    page.evaluate("window.panel=$('stagePanel');window.fields=[...panel.querySelectorAll('input,select')]")

    def snap(label):
        if out:
            out.mkdir(parents=True, exist_ok=True)
            page.evaluate('document.activeElement.blur()')
            page.locator('#editor').screenshot(path=out/(engine.name+'-'+label+'.png'))

    def bar(i):
        return page.locator('.stageBar[data-step="'+str(i)+'"]')

    def data():
        return page.evaluate("draft.timeline.values()")

    def check(i):
        expect(page.locator('#steps fieldset')).to_have_count(1)
        expect(bar(i)).to_have_attribute("aria-pressed", "true")
        expect(page.locator('#stageNumber')).to_have_text(str(i+1)+'단계')
        assert page.evaluate("""()=>panel===$('stagePanel')&&fields.every(el=>panel.contains(el))&&
          [...$('stepBars').children].every((e,i)=>+e.dataset.step===i)&&
          $('editor').scrollWidth<=$('editor').clientWidth+1""")

    def drag(i, to, touch=False, cancel=False, dy=0, head=False):
        page.locator('#stepPlot').scroll_into_view_if_needed()
        x, y, dest = bar(i).evaluate("""(b,t)=>{
         const p=draft.timeline,r=b.getBoundingClientRect()
         const start=stageTimes(p.rows)[+b.dataset.step]
         const x=r.left+parseFloat(b.style.getPropertyValue('--mark'))
         // Keep time drags on the line, away from the value's touch zone.
         const y=parseFloat(b.style.getPropertyValue('--dot'))>p.plot.clientHeight/2?63:p.plot.clientHeight-50
         return [x,r.top+y,x+(t-start)*p.axisWidth/p.span]
        }""", to)
        if head:
            distance=dest-x
            grip=bar(i).locator('span').bounding_box()
            x,y=grip['x']+grip['width']/2,grip['y']+grip['height']/2
            dest=x+distance
        if touch:
            client = page.context.new_cdp_session(page)
            for n in range(9):
                client.send('Input.dispatchTouchEvent', {'type': 'touchMove' if n else 'touchStart',
                    'touchPoints': [{'id': 1, 'x': x+(dest-x)*n/8, 'y': y+dy*n/8}]})
            client.send('Input.dispatchTouchEvent', {'type': 'touchCancel' if cancel else 'touchEnd',
                                                     'touchPoints': []})
            client.detach()
        else:
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(dest, y+dy, steps=10)
            if abs(dest-x)>3:
                expect(page.locator('#stepReadout')).to_have_text(f'{to:g}초')
            page.mouse.up()
        page.wait_for_function("()=>!draft.timeline.drag")

    def point(i, target, *, dx=37, touch=False, cancel=False, capture=None, covered=None):
        before, initial_times = data(), times()
        x,y,dy,limit,unit=dot_motion(page,i,target)
        scroll,plot_y=page.evaluate("[$('editor').scrollTop,$('stepPlot').getBoundingClientRect().top]")
        if touch:
            client=page.context.new_cdp_session(page)
            for n in range(9):
                client.send('Input.dispatchTouchEvent', {'type':'touchMove' if n else 'touchStart',
                    'touchPoints':[{'id':1,'x':x+dx*n/8,'y':y+dy*n/8}]})
        else:
            page.mouse.move(x,y)
            page.mouse.down()
            page.mouse.move(x+dx,y+dy,steps=8)
        check(i)
        readout=page.locator('#stepReadout')
        expected=min(limit,max(0,target))
        if dy:
            expect(readout).to_be_visible()
            expect(readout).to_contain_text(f'{expected:.1f} {unit}')
            expect(page.locator(f'#r{i}_0')).to_have_value(f'{expected:g}')
            assert page.evaluate("""()=>{
              const b=$('stepPlot').getBoundingClientRect(),h=$('stepReadout').getBoundingClientRect()
              const top=$('editor').querySelector('.dialogHeading').getBoundingClientRect().bottom
              const bottom=$('editor').querySelector('.dialogFoot').getBoundingClientRect().top
              return h.left>=b.left&&h.right<=b.right&&h.top>=Math.max(top,b.top)&&h.bottom<=Math.min(bottom,b.bottom)
            }""")
            if capture:
                snap(capture)
        else:
            expect(readout).to_be_hidden()
        # Correcting a validation warning must not move the graph under
        # the pointer, even when the dialog would otherwise re-centre.
        assert abs(page.evaluate("$('stepPlot').getBoundingClientRect().top")-plot_y)<1
        assert abs(page.evaluate("$('editor').scrollTop")-scroll)<2
        if touch:
            client.send('Input.dispatchTouchEvent', {'type':'touchCancel' if cancel else 'touchEnd',
                                                     'touchPoints':[]})
            client.detach()
        else:
            page.mouse.up()
        page.wait_for_function('()=>!draft.timeline.drag')
        expect(readout).to_be_hidden()
        # On release allow the browser to clamp scrollTop if the old
        # validation note was the only thing causing overflow.
        pos,end=page.evaluate("[$('editor').scrollTop,$('editor').scrollHeight-$('editor').clientHeight]")
        if covered:
            assert (pos<scroll if covered=='top' else pos>scroll),(covered,pos,scroll)
            assert bar(i).locator('.stageDot').evaluate("""dot=>{
              const b=dot.getBoundingClientRect()
              return document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)===dot
            }""")
        else:
            assert abs(pos-min(scroll,end))<2
        assert not page.evaluate("$('editForm').style.height")
        if not cancel:
            before[i][0]=expected
        assert times()==initial_times and data()==before,(data(),before)
        check(i)

    def times():
        return page.evaluate('stageTimes(draft.timeline.rows)')

    def enter(selector, value):
        page.fill(selector,str(value))
        page.press(selector,'Tab')

    check(0)
    expect(page.locator('#stagePanel input, #stagePanel select')).to_have_count(5)
    expect(page.locator('#editor')).not_to_contain_text('램프')
    assert times()==[30] and data()==[[9,30,30,0,0,0]]
    expect(page.locator('#stepCount')).to_have_text('1개 · 30초')
    expect(page.locator('.dropStep')).to_be_disabled()
    expect(page.locator('#profileTime')).to_have_value('30')
    assert page.evaluate("Math.abs(draft.timeline.current.x-($('stepPlot').clientWidth-22))<1")
    expect(page.locator('#stepGrid .axisTicks')).to_have_count(1)
    expect(page.locator('#stepCurve .timeTick path').first).to_be_attached()
    snap('new')
    page.select_option('#kind','1')
    assert data()==[[6,30,30,0,0,0]]
    expect(page.locator('#top')).to_have_value('6')
    page.select_option('#kind','0')
    assert data()==[[9,30,30,0,0,0]]
    def arrow(field,direction):
        return page.locator(f'#{field}Adjust [data-nudge="{direction}"]')
    expect(arrow('stageValue',1)).to_be_disabled()
    expect(arrow('stageTime',1)).to_be_disabled()
    arrow('stageValue',-1).tap()
    assert data()[0][0]==8.9
    arrow('stageTime',-1).tap()
    assert times()==[29.5] and data()[0]==[8.9,30,29.5,0,0,0]
    expect(page.locator('#holdHint')).to_contain_text('29.5–30초')
    arrow('stageTime',1).tap()
    assert times()==[30]
    page.tap('#stageOptions summary')
    arrow('profileTime',1).tap()
    expect(page.locator('#stepCount')).to_contain_text('30.5초')
    arrow('profileTime',-1).tap()
    assert times()==[30]
    page.fill('#r0_1','8.5')
    arrow('stageTime',-1).tap()
    assert times()==[8]
    page.click('#add')
    enter('#r1_0',9)
    enter('#r1_1',10)
    page.click('#previousStage')
    enter('#r0_0',2.9)
    arrow('stageValue',1).tap()
    assert data()==[[3,8,8,0,0,0],[9,22,2,0,0,0]]
    arrow('stageTime',1).tap()
    arrow('stageTime',1).tap()
    assert times()==[9,10]
    expect(arrow('stageTime',1)).to_be_disabled()
    enter('#r0_1',8)
    enter('#profileTime',32)
    page.fill('#profileTime','')
    page.locator('#profileTime').press_sequentially('30')
    page.press('#profileTime','Enter')
    assert times()==[8,10]
    expect(page.locator('#stepCount')).to_have_text('2개 · 30초')
    # Beginning on the line fixes the axis even if it crosses a dot.
    drag(1,10,dy=-90)
    assert times()==[8,10] and data()[1][0]==9
    drag(1,25,dy=102,head=True)
    assert times()==[8,25]
    assert data()==[[3,8,8,0,0,0],[9,22,17,0,0,0]],data()
    expect(page.locator('#r1_1')).to_have_value('25')
    expect(page.locator('#holdHint')).to_have_text('25–30초 · 9 bar 유지')
    assert page.evaluate('''()=>{
      const line=$('stepCurve').querySelector('path')
      const p=line.getPointAtLength(line.getTotalLength())
      const q=line.getPointAtLength(line.getTotalLength()-draft.timeline.axisWidth/6+1)
      return Math.abs(p.y-q.y)<.1&&Math.abs(p.x-34-draft.timeline.axisWidth)<.1
    }''')
    # Even a large horizontal movement on the circle cannot move a bar.
    point(1,9,dx=-170)
    point(1,6.5,dx=-115,capture='pressure')
    expect(page.locator('#holdHint')).to_have_text('25–30초 · 6.5 bar 유지')
    bar(1).press('ArrowUp')
    assert data()[1][0]==6.6 and times()==[8,25]
    bar(1).press('Shift+ArrowDown')
    assert data()[1][0]==5.6
    point(1,-1)
    point(1,11,dx=-90)
    expect(page.locator('#r1_0')).to_have_value('9')
    page.tap('#add')
    check(2)
    assert data()[:2]==[[3,8,8,0,0,0],[9,17,17,0,0,0]]
    expect(page.locator('#holdHint')).to_be_empty()
    assert page.evaluate("""()=>{
     const p=draft.timeline,b=p.current.button
     return p.span===30&&stageTimes(p.rows).at(-1)===p.span&&
      Math.abs(b.getBoundingClientRect().left+parseFloat(b.style.getPropertyValue('--mark'))-
      (p.plot.getBoundingClientRect().left+34+p.axisWidth))<1
    }""")
    point(2,6.5,dx=-90)
    page.select_option('#r2_3','2')
    page.select_option('#r2_4','1')
    page.fill('#r2_5','6.2')
    snap('append')
    drag(2,16)
    check(1)
    assert data()==[[3,8,8,0,0,0],[6.5,8,8,2,1,6.2],[9,14,9,0,0,0]],data()
    expect(page.locator('#stageRange')).to_have_text("8 – 16초")
    expect(page.locator('#stepCurve')).to_contain_text('30s')
    snap('insert')
    page.tap('#previousStage')
    check(0)
    page.tap('#nextStage')
    check(1)
    page.tap('.stageBar[data-step="2"]')
    check(2)
    page.select_option('#r2_3','1')
    page.fill('#tg','36')
    bar(1).click()
    check(1)
    expect(page.locator('#r1_5')).to_have_value('6.2')
    bar(1).press('ArrowRight')
    assert data()[1][1]==8.5 and data()[2][1:3]==[13.5,8.5]
    bar(1).press('ArrowLeft')
    drag(1,28)
    check(2)
    assert data()[2]==[6.5,5,3,2,1,6.2] and data()[1]==[9,17,17,1,0,36],data()
    drag(2,16)
    check(1)
    assert data()[-1][5]==36
    # Invalid input on an unselected marker must still block a save.
    page.fill('#r1_1','0')
    bar(0).click()
    page.click('#save')
    check(1)
    expect(page.locator('#r1_1')).to_be_focused()
    enter('#r1_1',16)
    page.fill('#r1_0','10')
    bar(2).click()
    page.click('#save')
    check(1)
    expect(page.locator('#r1_0')).to_be_focused()
    expect(page.locator('#feedback')).to_contain_text('표시한 항목을 확인하세요.')
    point(1,6.5)
    expect(page.locator('#feedback')).to_be_empty()
    expect(page.locator('#r1_0')).not_to_have_attribute('aria-invalid','true')
    # A tablet in landscape can have a partial plot behind the sticky
    # heading. A short phone screen can place zero under the save button.
    enter('#top',12)
    for width,height,side,target in [(1180,820,'top',12),(390,390,'bottom',0)]:
        page.set_viewport_size({'width':width,'height':height})
        page.evaluate("""side=>{
          window.dispatchEvent(new Event('resize'))
          const p=$('stepPlot').getBoundingClientRect(),d=$('editor')
          const top=d.querySelector('.dialogHeading').getBoundingClientRect().bottom
          const bottom=d.querySelector('.dialogFoot').getBoundingClientRect().top
          d.scrollTop+=side==='top'?p.top-top+68:p.bottom-bottom-56
        }""",side)
        point(1,target,covered=side)
        point(1,6.5)
    enter('#top',9)
    for w in [320,375,390,430,768,834,1194]:
        page.set_viewport_size({'width':w,'height':844 if w<600 else 1080})
        page.evaluate("window.dispatchEvent(new Event('resize'));$('editor').scrollTop=0")
        check(1)
        if w in (320,390,834):
            snap(str(w))
        if w==390 and engine.name=='chromium':
            point(1,4,touch=True,cancel=True)
            point(1,8,touch=True,capture='touch')
            point(1,6.5,touch=True,dx=-54)
        if w==320:
            point(1,3.5)
            point(1,6.5)
    if engine.name=='chromium':
        before=data()
        drag(1,3,touch=True,cancel=True)
        check(1)
        assert data()==before
        drag(1,4,touch=True,dy=80)
        check(0)
        assert data()[0]==[6.5,4,4,2,1,6.2]
        drag(0,16,touch=True,dy=75,head=True)
        check(1)
        assert data()==before,data()
    values=data()
    page.click('#save')
    expect(page.locator('#editor')).to_be_hidden()
    assert page.evaluate("currentRecipe(false).d.s")==values
    assert page.evaluate("currentRecipe(false).d.tg===36&&currentRecipe(false).d.linear===1&&!writes&&!Object.keys(jobs).length")
    expect(page.locator('#stepsInfoE')).not_to_contain_text('램프')
    expect(page.locator('#stepsInfoE')).to_contain_text('25 s')
    assert page.evaluate("""()=>{
       const [points,span,grid]=curve({...currentRecipe(false).d,g:[0,1],gt:11})
       return span===30&&equal(grid,[8,16,25])&&equal(points.slice(-2),[[25,9],[30,9]])
    }""")
    page.click('#changeE')
    page.evaluate("window.panel=$('stagePanel');window.fields=[...panel.querySelectorAll('input,select')]")
    check(0)
    assert data()==values
    page.select_option('#kind','1')
    expect(page.locator('#stagePanel')).to_contain_text('목표 mL/s')
    assert data()==values
    # 9 bar now falls beyond the flow axis, so drag from the visible
    # marker at 8, without keeping the extra unit of hidden offset.
    point(2,4,dx=-96,capture='flow',touch=engine.name=='chromium')
    expect(arrow('stageValue',1)).to_have_attribute('aria-label','목표 유량 0.1 mL/s 늘리기')
    arrow('stageValue',1).tap()
    assert data()[2][0]==4.1
    arrow('stageValue',-1).tap()
    assert data()[2][0]==4
    # Fast taps must be counted once, without depending on a synthesized
    # click. Mouse/keyboard activation still uses the ordinary click handler.
    for direction,expected in ((1,4.1),(1,4.2),(-1,4.1),(-1,4)):
        arrow('stageValue',direction).tap()
        assert data()[2][0]==expected
    if engine.name=='chromium':
        button=arrow('stageValue',1)
        box=button.bounding_box()
        x,y=box['x']+box['width']/2,box['y']+box['height']/2
        cdp=page.context.new_cdp_session(page)
        for event in ('touchCancel','touchEnd'):
            cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'id':1,'x':x,'y':y}]})
            if event=='touchEnd':
                cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[{'id':1,'x':x-45,'y':y}]})
            cdp.send('Input.dispatchTouchEvent',{'type':event,'touchPoints':[]})
            assert data()[2][0]==4
        cdp.detach()
    page.click('#stageOptions summary')
    enter('#top',5.5)
    point(2,7)
    point(2,4)
    page.click('#stageOptions summary')
    assert times()==[8,16,25]
    expect(page.locator('#profileTime')).to_have_value('30')
    drag(2,18)
    check(2)
    expect(page.locator('#holdHint')).to_have_text('18–30초 · 4 mL/s 유지')
    assert data()[-1]==[4,14,2,1,0,36]
    # Type absolute times, cross other markers and preserve each condition.
    enter('#r2_1',4.5)
    check(0)
    assert times()==[4.5,8,16]
    assert data()[0]==[4,4.5,4.5,1,0,36]
    bar(0).press('End')
    check(2)
    assert times()==[8,16,30]
    page.click('#add')
    assert times()==[8,16,29,30]
    page.click('.dropStep')
    assert times()==[8,16,29] and data()[-1][1:3]==[14,13]
    page.click('#stageOptions summary')
    for bad in [2, 35.2, 121, '']:
        enter('#profileTime',bad)
        page.click('#save')
        expect(page.locator('#profileTime')).to_be_focused()
        assert times()==[8,16,29]
    enter('#profileTime',16)
    assert times()==[8,15,16]
    enter('#profileTime',3)
    assert times()==[1,2,3]
    expect(page.locator('#add')).to_be_disabled()
    enter('#profileTime',35.5)
    assert times()==[1,2,3] and data()[-1][1:3]==[33.5,1]
    expect(page.locator('#add')).to_be_enabled()
    page.click('#cancel')
    assert page.evaluate("currentRecipe(false).d.s")==values
    assert page.evaluate("""()=>{
      // Boundary and densely packed markers, including identical drop times.
      for(const times of [[1],[1,2,3,4],[120],[1,60,110,119,120],[4.5,5.5,10.5]]){
       for(let j=0;j<times.length;j++)for(const t of [0,.5,1,1.5,4,45.5,120,9999]){
        const rows=times.map((end,i)=>({end,i}))
        const saved=rows.map(row=>({row,end:row.end}))
        const span=times.at(-1)
        const moved=moveStage(saved,rows[j],t,span)
        if(new Set(moved).size!==times.length||!moved.every(({end},i)=>
           Number.isInteger(2*end)&&end-(moved[i-1]?.end||0)>=1&&end<=span))return false
        const back=moveStage(saved,rows[j],times[j],span)
        if(!back.every((row,i)=>row.i===i&&row.end===times[i]))return false
       }
      }
      return !writes
    }""")
    # Copying, renaming and changing PI must not turn an old instant pause
    # into a gradual descent. Editing the curve explicitly opts into lines.
    old=[[3,4,0,0,0,0],[0,3,0,0,0,0],[8,23,2,1,0,35]]
    page.evaluate("""s=>startRecipe(false,{...template(false),s,n:'보관용'})""",old)
    page.fill('#nm','이전 프로필')
    expect(page.locator('#stageNote')).to_contain_text('직선')
    page.click('#save')
    expect(page.locator('#editor')).to_be_hidden()
    assert page.evaluate("currentRecipe(false).d.s")==old
    assert page.evaluate("!currentRecipe(false).d.linear")
    page.click('#changeE')
    page.fill('#r0_0','4')
    page.click('#save')
    expect(page.locator('#editor')).to_be_hidden()
    assert page.evaluate("currentRecipe(false).d.linear===1")
    assert page.evaluate("currentRecipe(false).d.s")==[[4,4,4,0,0,0],[0,3,3,0,0,0],[8,23,2,1,0,35]]
    # At 120 steps on a phone, rounding a dot's centre to a pixel can hit
    # the neighbouring bar. The optically closest dot must win the drag.
    page.evaluate("""()=>{
      const s=Array.from({length:120},(_,i)=>[2+i%7,1,1,0,0,0])
      s[119].splice(3,3,1,0,36)
      startRecipe(false,{...template(false),s,linear:1,n:'촘촘한 단계'})
      window.panel=$('stagePanel');window.fields=[...panel.querySelectorAll('input,select')]
    }""")
    for w,value in [(390,6.4),(320,3.5)]:
        page.set_viewport_size({'width':w,'height':900})
        page.evaluate("window.dispatchEvent(new Event('resize'));$('editor').scrollTop=0")
        for index in (0,58,119):
            point(index,value,dx=-26 if index else 25,touch=engine.name=='chromium' and w==320)
        expect(page.locator('#tg')).to_have_value('36')
        expect(page.locator('#stageNumber')).to_have_text('120단계')
        assert times()==list(range(1,121))
    page.click('#cancel')
    assert not errors,errors
    assert set(requests)=={URL},requests
    print('PASS',engine.name,'independent time / target drags, caps, keys, straight lines, hold, crossing, cancellation, save/reopen',flush=True)
    browser.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engines',nargs='*',default=['chromium','webkit'])
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    with sync_playwright() as pw:
        for name in args.engines:
            exercise(getattr(pw,name),args.out)
