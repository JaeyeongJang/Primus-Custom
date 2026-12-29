"""Exercise the new LCD through the actual browser controls, offline."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

out=Path('build/simulator-tests')
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    p=browser.new_page(viewport={'width':1280,'height':880},offline=True,has_touch=True)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('request',lambda r:errors.append(r.url[:100]))
    p.on('console',lambda e:errors.append(e.text[:200]) if e.type=='error' else None)
    p.set_content(Path('Primus-Simulator.html').read_text())
    run=p.evaluate
    def wait(expr):
        p.wait_for_function(expr,timeout=5500)
    def screen(name):
        wait(f'ready && m.screen()==="{name}"')
        assert not errors,errors
    def xy(x,y):
        b=p.locator('#lcd').bounding_box()
        return (b['x']+b['width']*x/480,b['y']+b['height']*y/480)
    def tap(x,y,hold=0,end=None):
        if hold or end:
            p.mouse.move(*xy(x,y))
            p.mouse.down()
            p.wait_for_timeout(hold or 50)
            if end:p.mouse.move(*xy(*end),steps=8)
            p.wait_for_timeout(70)
            p.mouse.up()
        else:p.touchscreen.tap(*xy(x,y))
        p.wait_for_timeout(560)
        assert not errors,errors
    def shot(name):
        p.locator('.case').screenshot(path=out/f'next-{name}.png')
    def get_draw_calls(method):
        return run("""method=>{
            const ctx=document.querySelector('#lcd').getContext('2d'),calls=[]
            const original=ctx[method]
            ctx[method]=function(...args){
                calls.push(args)
                return original.apply(this,args)
            }
            try{paint()}finally{ctx[method]=original}
            return calls
        }""",method)
    def assert_grid(values):
        labels=[r[0] for r in get_draw_calls('fillText') if 296<=r[2]<300]
        assert labels==list(map(str,values)),labels
    def pill():
        return next(r for r in get_draw_calls("roundRect") if r[1]==89 and r[3]==44)
    def cards():
        return [r for r in get_draw_calls("roundRect") if r[3]==128]
    def tab(name):
        p.locator(f'[data-design={name}]').click()
        assert run('next')==(name=='next')
    def restart():
        run('boot(true)')
        screen('Home')
        p.wait_for_timeout(230)
    screen('Home')
    run('document.fonts.ready')
    # The wand clock is independent of the espresso clock, even on its result screen.
    run('pause(true)')
    def steam_frame(cmd,ms,seconds,mode):
        run(f'() => {{ {cmd};m.c.advance({ms});s=m.state();paint() }}')
        screen(mode)
        assert run('m.c.number(133,0)')==seconds
        if seconds>=0:
            assert f'{seconds//60:02}:{seconds%60:02}' in [r[0] for r in get_draw_calls('fillText')]
    steam_frame('',1000,-1,'Home')
    steam_frame('m.c.control(1,0)',200,0,'Home')
    steam_frame('',6000,6,'Home')
    shot('steam-only')
    steam_frame('m.c.control(0,60)',6000,12,'Shot')
    assert (240,110) in [tuple(a[:2]) for a in get_draw_calls('moveTo')]
    assert any(a[0]=='00:12' and a[1]==338 for a in get_draw_calls('fillText'))
    shot('steam-shot')
    steam_frame('m.c.control(0,0)',1300,13,'Shot')
    assert run('!s[2] && s[14]')
    assert any(a[2]==217 for a in get_draw_calls('arc'))
    shot('post-shot-steam')
    steam_frame('m.c.control(1,0)',300,-1,'Shot')
    assert run('m.c.number(134,0)')==13
    steam_frame('m.c.control(0,60)',1500,-1,'Shot')
    assert run('s[2]===1 && m.c.number(134,0)===-1')
    shot('next-shot-clear')
    run('pause(false)')
    restart()
    run('pause(true)')
    steam_frame('m.c.control(0,60)',3000,-1,'Shot')
    steam_frame('m.c.control(1,0)',1300,1,'Shot')
    steam_frame('m.c.control(1,0)',300,-1,'Shot')
    assert run('s[2]===1 && !s[14]')
    assert run('m.c.number(134,0)')==1
    assert '00:01' in [r[0] for r in get_draw_calls('fillText')]
    shot('steam-held')
    run('pause(false)')
    tap(338,123);screen('Shot')
    assert run('m.c.number(134,0)')==-1
    restart()
    run('pause(true)')
    steam_frame('m.c.control(1,0)',2200,2,'Home')
    steam_frame('m.c.control(1,0)',200,-1,'Home')
    assert run('m.c.number(134,0)')==2
    run('pause(false)')
    tap(388,194);screen('Home')
    assert run('m.c.number(134,0)')==-1
    tap(388,194);screen('Number')
    assert '짧게 스팀' not in [r[0] for r in get_draw_calls('fillText')]
    shot('steam-detail')
    tap(330,199,end=(127,199));screen('Number');wait('m.c.number(14,0)===6')
    assert abs(run('m.c.number(10,0)')-1.5)<.001
    assert not any("0.5초 ~" in str(r[0]) for r in get_draw_calls("fillText"))
    shot('steam-duration')
    tap(72,266);wait('m.c.number(10,0)===0.5')
    tap(408,266);wait('m.c.number(10,0)===3')
    tap(105,202);wait('Math.abs(m.c.number(10,0)-2.9)<.01')
    tap(140,196,end=(350,196));wait('m.c.number(14,0)===2')
    tap(240,400);screen('Home')
    run('boot(false)');screen('Home')
    tap(360,164);screen('Number')
    tap(320,68,end=(160,68));wait('m.c.number(14,0)===6')
    assert abs(run('m.c.number(10,0)')-2.9)<.01 and not run('s[14]')
    tap(240,400);screen('Home')
    print('PASS steam detail, swipe, limits and saved duration',flush=True)
    restart()
    print('PASS independent steam clock in either start/stop order')
    for width in [320,390,1280]:
        p.set_viewport_size({'width':width,'height':880})
        assert run('next && document.documentElement.scrollWidth<=innerWidth')
        p.screenshot(path=out/f'next-{width}.png',full_page=True)
    shot('home')
    profile_box=pill()
    # A quick swipe works from every corner, even across the scale badge.
    for x,y,dx,dy,expected in [(168,139,0,100,'Brewing'),(312,139,-110,0,'Home'),
                               (168,301,0,-110,'Profiles'),(312,301,115,0,'Smart'),
                               (240,278,90,0,'Smart')]:
        restart()
        before=run('m.c.number(97,0)')
        tap(x,y,end=(x+dx,y+dy));screen(expected)
        assert not run('s[20]')
        if expected=='Home':assert before!=run('m.c.number(97,0)')
    restart()
    tap(240,278,550,(240,160));screen('Profiles')
    assert not run('s[20]')
    restart()
    print('PASS central swipes and scale drag priority')
    # Check the preview while the pointer is down, then the persisted value.
    for start,end,field,state in [
        ((50,152),(93,104),2,28), ((403,115),(430,141),3,29),
        ((55,311),(114,411),4,17), ((441,310),(389,381),5,19)
    ]:
        before=run(f's[{state}]')
        p.mouse.move(*xy(*start));p.mouse.down()
        p.mouse.move(*xy(*end),steps=6)
        wait(f'm.c.number({field},0)!=={before}')
        preview=run(f'm.c.number({field},0)')
        p.mouse.up()
        wait(f's[{state}]==={preview}')
        screen('Home')
        p.wait_for_timeout(420)
    restart()
    tap(240,278,690);wait('s[20] && $("scale").disabled && $("tare").disabled')
    assert pill()==profile_box
    shot('scale-message')
    p.wait_for_timeout(1600);shot('scale-off')
    tap(240,278,690);wait('!s[20] && s[30]')
    p.locator('#scale').click();wait('!s[30] && !s[20] && $("tare").disabled')
    p.wait_for_timeout(1700);shot('scale-lost')
    p.locator('#scale').click();wait('s[30] && !$("tare").disabled')
    print('PASS live adjustment on all four arcs, scale off, disconnected and linked')
    restart()
    for x,y,kind in [(80,80,1),(401,80,2),(80,405,3),(401,404,5)]:
        before=run('[s[16],s[17],s[19],s[23],s[24],s[28],s[29]]')
        p.mouse.move(*xy(x,y));p.mouse.down()
        screen('Number')
        p.mouse.up();p.wait_for_timeout(440)
        assert run('m.c.number(14,0)')==kind
        assert run('[s[16],s[17],s[19],s[23],s[24],s[28],s[29]]')==before
        tap(240,400);screen('Home')
    tap(240,209,550,(240,364));screen('Brewing')
    tap(86,141,end=(132,141));wait('m.c.number(41,0)===92')
    tap(114,121,end=(114,86));wait('m.c.number(41,0)===97')
    tap(195,273,end=(195,236));wait('m.c.number(46,1)===95')
    tap(281,248,end=(281,271));wait('m.c.number(46,2)===70')
    tap(348,67);screen('BrewStep')
    tap(119,103,end=(119,154));wait('m.c.number(41,0)===90')
    for _ in range(3):tap(403,127)
    wait('m.c.number(43,0)===7 && m.c.number(45,0)===6')
    tap(65,319);tap(289,322,end=(115,322));wait('m.c.number(45,0)===6')
    tap(60,189);wait('m.c.number(45,0)===5')
    shot('step7')
    tap(240,417);screen('Brewing');wait('m.c.number(41,0)===90')
    shot('brew7')
    tap(430,260);wait('m.c.number(44,0)===3')
    tap(130,260,end=(300,260));wait('m.c.number(44,0)===0')
    print('PASS four stationary rim holds, brewing temperature and seven pours')
    for mask in (1,0,2,3):
        restart()
        p.locator('[data-go="5"]').click()
        screen('Smart')
        if mask==3:
            assert not any(r[0] in ('사용','해제') for r in get_draw_calls('fillText'))
            tap(155,205);tap(325,205);screen('Smart')
            assert 'sim:goals' not in run('Array.from(store.keys())')
            shot('smart')
        for x,bit in [(155,1),(325,2)]:
            if mask&bit:continue
            tap(x,182);screen('Number');wait(f'm.c.number(98,0)==={bit}')
            tap(290,125);wait(f'!(store.get("sim:goals")[0]&{bit})')
            tap(240,400);screen('Smart')
        if mask==1:shot('time')
        tap(240,395);screen('Shot');wait(f's[2]===1 && m.c.smartMask()==={mask}')
        run('m.c.advance(12000);s=m.state();paint()')
        assert run('s[2]===1 && m.c.number(94,0)')==(36 if mask&2 else 0)
        labels=[r[0] for r in get_draw_calls('fillText') if r[1]==358 and 346<=r[2]<348]
        assert labels==(['목표 36 g'] if mask&2 else []),labels
        if mask==1:shot('meters')
        if mask==2:shot('meters-goal')
        run('m.c.advance(30000);s=m.state();paint()')
        if mask==0:
            assert run('s[2]===1 && s[6]>36')
            run('m.c.advance(85000);s=m.state();paint()')
            assert run('!s[2] && m.reason().includes("120")')
        elif mask==1:assert run('!s[2] && s[6]>36 && s[6]<46')
        else:assert run('!s[2] && s[6]>32 && s[6]<38')
        run('m.c.advance(2100);s=m.state();paint()')
        tap(240,395);screen('Shot')
        assert run('s[2]===1 && m.c.smartMask()')==mask and run('s[2]===1')
        assert run('m.c.number(94,0)')==(36 if mask&2 else 0)
    print('PASS smart time, manual with timeout, weight and paired goals')
    restart()
    tap(120,170);screen('Number');shot('heat')
    tap(80,266,end=(408,266));wait('s[28]===98')
    tap(240,400);screen('Home')
    tap(360,164);screen('Number');assert_grid(range(1,8));shot('steam')
    tap(400,266);wait('s[29]===7')
    tap(240,400);screen('Home')
    tap(360,170,620);wait('!s[24]')
    tap(360,170,620);wait('s[24]===1')
    restart()
    tap(360,303,620);wait('s[19]===0')
    tap(360,303);screen('Number');assert_grid(range(0,101,10));shot('weight-grid')
    tap(240,125);wait('s[19]>0')
    tap(240,400);screen('Home')
    tap(360,303,620)
    assert run('s[19]===0')
    tap(450,302,end=(388,395));screen('Home')
    assert run('s[19]===0 && m.c.number(125,0)>0')
    v=run('m.c.number(125,0)')
    tap(363,276,620)
    assert run('s[19]')==v
    print('PASS paused weight drag')
    tap(25,300,end=(83,397));wait('s[17]===6')
    tap(115,298,640);wait('s[16]===1')
    tap(117,302);screen('Number');assert_grid(range(1,10));tap(408,266);wait('s[18]===9')
    tap(184,125);wait('s[16]===0');assert_grid(range(1,13))
    tap(240,400);screen('Home')
    tap(240,326);screen('Temperature');tap(240,277);wait('m.c.number(1,0)===5')
    tap(240,400);screen('Home')
    print('PASS gauges, long presses, sensors, detail sliders',flush=True)
    tap(240,222);screen('SettingsIndex');shot('settings')
    tap(159,383);screen('Home')
    tap(240,209);screen('SettingsIndex')
    run('m.c.wheel(300);paint()');wait('m.c.number(24,0)>0')
    tap(240,395);screen('Home')
    tap(240,209);screen('SettingsIndex')
    run('m.c.wheel(-300);paint()');wait('m.c.number(24,0)===0')
    print('PASS settings index back and home before and after scroll')
    tap(128,135);screen('Preinfusion');shot('pi');tap(159,383);screen('SettingsIndex')
    p.locator('#lcd').hover();p.mouse.wheel(0,700);wait('m.c.number(24,0)===180')
    tap(168,217);screen('Themes');shot('themes')
    tap(369,194);wait('m.c.number(0,0)===3');wait('m.c.number(1,0)===5')
    tap(344,115);shot('startup-choices')
    for i in [1,2,0]:
        tap(118+i*122,225)
        assert run("store.get('pl-boot-ui')[0]")==i
        assert run('m.c.number(1,0)===5 && m.c.number(0,0)===3')
        run('face.startup(.72)')
        shot(f'startup-{i}')
    tap(240,115);tap(154,257);wait('m.c.number(1,0)===7');shot('layout')
    tap(159,383);screen('SettingsIndex');tap(240,400);screen('Home');shot('cream')
    tap(360,167);screen('Number');tap(375,213);wait('s[29]===6')
    tap(240,400);screen('Home')
    tap(240,209);screen('SettingsIndex')
    run('m.c.wheel(300);paint()')
    tap(180,259);screen('System');wait('m.c.number(25,0)===45')
    tap(180,300);screen('Update');shot('cream-update')
    tap(240,395);screen('Home')
    print('PASS menu scroll, themes, sensor layout and rebuild',flush=True)
    restart()
    tap(367,111);screen('Profiles');shot('profile')
    original=run('m.profile()')
    tap(433,210);wait('m.c.number(36,0)===1')
    assert run('m.profile()')!=original
    tap(211,221,end=(338,221));wait('m.c.number(36,0)===0')
    assert run('m.profile()')==original
    tap(50,215);wait('m.c.number(36,0)===m.c.number(37,0)-1')
    tap(435,215);wait('m.c.number(36,0)===0')
    tap(137,80);wait('m.c.number(30,0)===0')
    tap(335,80);wait('m.c.number(30,0)===2')
    tap(240,80);wait('m.c.number(30,0)===1')
    tap(240,125);wait('m.str(m.c.view())==="Menu"')
    shot('profile-menu');tap(240,272);screen('ProfileKind')
    tap(240,395);screen('Editor');shot('editor')
    tap(160,232);screen('Number')
    restart()
    tap(240,222,560);screen('Home');assert run('!s[2]')
    tap(240,222,550,(240,83));screen('Profiles');wait('m.c.number(30,0)===2')
    restart()
    tap(240,222,550,(385,225));screen('Smart')
    restart()
    enabled=run('m.c.number(97,0)')
    tap(240,222,550,(80,222));screen('Home')
    assert run('m.c.number(97,0)')!=enabled
    restart()
    p.mouse.move(*xy(240,222));p.mouse.down();p.wait_for_timeout(570)
    shot('guide');p.mouse.move(*xy(240,364),steps=6);shot('guide-down')
    p.mouse.up();screen('Brewing');p.wait_for_timeout(500);shot('brewing')
    tap(240,67);shot('presets')
    tap(240,220,end=(122,220));assert run('m.c.number(40,0)===0')
    tap(159,405);assert run('m.c.number(40,0)===0')
    tap(240,67);tap(430,212);tap(240,417);wait('m.c.number(40,0)===1')
    tap(240,67);tap(52,220);tap(240,220);wait('m.c.number(40,0)===0')
    print('PASS carousel selection, four directions and brewing preset preview',flush=True)
    tap(348,67);screen('BrewStep');shot('step')
    tap(420,189);wait('m.c.number(45,0)===1')
    tap(240,417);screen('Brewing')
    ready_cards=cards()
    assert len(ready_cards)==4
    shot('pour-ready')
    tap(240,417);wait('s[27]===1')
    p.wait_for_timeout(1100)
    assert cards()==ready_cards
    shot('pour-live')
    tap(240,417,650);wait('s[27]===3')
    assert cards()==ready_cards
    print('PASS profiles, editor, brew steps, start and hold to stop',flush=True)
    restart()
    tap(159,383);wait('s[2]===3')
    restart()
    tap(321,383);wait('s[2]===2')
    restart()
    p.locator('[data-go="5"]').click()
    screen('Smart');shot('smart')
    tap(155,130);screen('Number')
    restart()
    tap(240,395);screen('Shot');wait('s[2]===1 && points.length>3')
    p.locator('#pause').click()
    frozen=run('[s[0],points.length,m.profile()]')
    tab('classic');tab('next')
    assert run('[s[0],points.length,m.profile()]')==frozen
    p.locator('[data-speed="5"]').click()
    wait('points.length>90')
    shot('live')
    tap(240,395);wait('!s[2] && store.has("hs00")')
    tap(159,383);screen('Home')
    p.locator('[data-go="4"]').click()
    screen('Profiles');wait('m.c.number(30,0)===2 && !m.c.number(31,0)')
    shot('history')
    restart()
    p.locator('#paddle').focus();p.keyboard.press('End')
    wait('s[12] && s[4]>5')
    tab('classic');tab('next');wait('s[12] && s[4]>5')
    p.locator('#zero').click();wait('!s[2]')
    assert not errors,errors
    print('PASS profile run, tab continuity, history, manual paddle')
    # Settings shortcuts, value editors and the two auto-off wake gestures.
    def settings():
        restart()
        tap(240,209);screen('SettingsIndex')
        assert run('m.c.number(26,0)===5*m.c.number(22,0)')
    def system():
        settings()
        run('m.c.wheel(300);paint()')
        tap(220,259);screen('System')
        assert run('!Array.from({length:6},(_,i)=>m.str(m.c.word(10,i))).includes("테마 설정")')
    system();shot('system')
    tap(220,301);screen('Update');wait('m.str(m.c.view())==="List"');shot('update')
    tap(159,383);screen('System')
    tap(210,261);screen('Number');tap(80,266,end=(240,266))
    wait('m.c.number(10,0)===55');tap(375,202);wait('m.c.number(10,0)===60')
    tap(240,395);screen('Home')
    for dark in [False,True]:
        system()
        tap(200,135);screen('AutoOff')
        tap(270,154,end=(150,154));wait('m.c.number(82,0)===10')
        tap(345,105);wait('m.c.number(82,0)===20')
        tap(160,233);wait('m.c.number(83,0)')
        if dark:
            tap(339,283);wait('m.c.number(84,0)')
        else:shot('autooff')
        tap(239,332)
        wait('!s[23] && !s[24]')
        if dark:
            wait('m.c.number(99,0)===1 && !s[21]')
            p.mouse.dblclick(*xy(225,207),delay=75)
            wait('!m.c.number(99,0) && s[21]>0')
        else:
            screen('Clock');shot('clock')
            run('m.c.advance(60500);s=m.state()')
            wait('s[21]===10')
            tap(240,215)
        screen('Home');wait('!s[23] && !s[24] && s[21]>10')
    print('PASS system, themed update, home, timer, clock, dimming and screen-off wake')
    settings()
    tap(220,302);screen('Schedule');tap(220,219);screen('ScheduleEdit')
    tap(224,268,end=(389,265));wait('m.c.number(91,0)===98');shot('schedule')
    tap(198,105);screen('Number');tap(408,266);tap(159,383)
    screen('ScheduleEdit');wait('m.c.number(87,0)===23')
    tap(240,395);screen('Home')
    restart()
    p.locator('[data-go="5"]').click();screen('Smart')
    for x,bit,value in [(155,1,60),(325,2,80)]:
        tap(x,128);screen('Number');wait(f'm.c.number(98,0)==={bit}')
        tap(408,266);wait(f'm.c.number(10,0)==={value}')
        tap(105,202);wait(f'm.c.number(10,0)<{value}')
        tap(290,125);wait(f'!(store.get("sim:goals")[0]&{bit})')
        shot('smart-value-'+str(bit))
        tap(240,400);screen('Smart')
        tap(x,125);screen('Number');tap(290,125)
        wait(f'store.get("sim:goals")[0]&{bit}')
        tap(240,400);screen('Smart')
    print('PASS schedule and both smart goal sliders, editing while disabled')
    for cleaning in [False,True]:
        settings()
        if cleaning:
            run('m.c.wheel(300);paint()')
            tap(211,177);screen('Cleaning');tap(202,135)
        else:
            tap(211,259);screen('Extraction');tap(213,260)
        screen('Number')
        tap(408,266)
        wait('m.c.number(10,0)===m.c.number(12,0)')
        assert run('m.str(m.c.word(4,0))')==('150' if cleaning else '높음')
        tap(105,202)
        assert run('m.str(m.c.word(4,0))')==('100' if cleaning else '중간')
        tap(159,383);screen('Cleaning' if cleaning else 'Extraction')
        tap(240,395);screen('Home')
    print('PASS discrete sliders, back and home')
    restart()
    run('setPaddle(65)');wait('s[12] && s[2]===1')
    run('m.c.advance(32000);s=m.state();paint()');wait('!s[2]')
    tap(159,383);screen('Home')
    wait('m.str(m.c.word(1,0)).includes("원위치")');shot('paddle-warning')
    assert pill()==profile_box
    run("setPaddle(0)");wait('!m.str(m.c.word(1,0)).includes("원위치") && s[6]>0')
    tap(240,278);wait('s[6]===0')
    for y,kind,initial in [(178,0,0),(223,1,20),(268,2,10),(313,3,30)]:
        settings()
        run('m.c.wheel(400);paint()')
        if kind==1:
            tap(210,223);screen('Themes');tap(369,194);wait('m.c.number(0,0)===3')
            tap(159,383);screen('SettingsIndex');run('m.c.wheel(400);paint()')
        tap(210,178);screen('Cleaning')
        if kind==0:shot('clean')
        tap(200,y);screen('Run')
        wait(f'm.str(m.c.view())==="Run" && m.c.number(106,0)==={kind} && m.c.number(107,0)==={initial}')
        if kind==0:shot('clean-ready')
        if kind==3:shot('backflush')
        for delta in [1,2]:
            tap(240,395);wait(f'm.c.number(107,0)==={initial+delta}')
            if kind==1 and delta==1:
                assert run('m.c.number(0,0)===3')
                shot('clean-run')
        if kind==3:
            shot('backflush-run')
        else:
            tap(159,383);wait(f'm.c.number(107,0)!=={initial+2}')
    print('PASS paddle warning, themed coffee and steam cleaning, drain and backflush')
    # Check tick labels on the canvas and values after leaving each editor.
    def slider(name,title,x,y,parent,step):
        tap(x,y);screen('Number')
        assert run('m.str(m.c.word(3,0))')==title,title
        assert abs(run('m.c.number(13,0)')-step)<0.001
        labels=[r[0] for r in get_draw_calls('fillText') if 296<=r[2]<300]
        dots=[r[0] for r in get_draw_calls('arc') if r[1]==266 and abs(r[2]-2.3)<.01]
        assert len(labels)>2 and len(labels)==len(dots),(title,labels,dots)
        grids={'브루잉 목표 온도':range(70,99,4),'디스플레이 밝기':range(10,101,10),
               '물흘리기':[1,*range(2,21,2)],'온수 정량':range(0,301,50),
               '적심 세기':[i/2 if i%2 else i//2 for i in range(1,13)],
               '정지 대기':range(0,31,5),'적심 종료':[1,*range(5,31,5)],
               '이번 주입량':[5,*range(50,501,50)],'주입 유량':[0.5,*range(1,10),'최대']}
        if title in grids:assert_grid(grids[title])
        tap(90,266,end=(240,266))
        middle=run('m.c.number(10,0)')
        assert run('m.c.number(11,0)<m.c.number(10,0) && m.c.number(10,0)<m.c.number(12,0)')
        tap(375,202)
        assert abs(run('m.c.number(10,0)')-middle-step)<.001,title
        tap(105,202)
        assert abs(run('m.c.number(10,0)')-middle)<.001,title
        shot(name)
        back=(240,400) if parent in ['BrewStep','Brewing'] else (159,383)
        tap(*back);screen(parent)
        tap(x,y);screen('Number')
        assert abs(run('m.c.number(10,0)')-middle)<.001,title
        tap(*back);screen(parent)
        print('PASS slider',title,labels)
    system()
    slider('brightness','디스플레이 밝기',210,268,'System',5)
    settings();tap(240,178);screen('WaterSteam')
    slider('flush-time','물흘리기',200,155,'WaterSteam',1)
    slider('hot-water','온수 정량',200,200,'WaterSteam',10)
    settings();tap(240,133);screen('Preinfusion')
    if not run('m.c.number(53,0)'):tap(240,133)
    slider('soak','적심 세기',200,223,'Preinfusion',.1)
    slider('soak-end','적심 종료',200,268,'Preinfusion',1)
    slider('soak-pause','정지 대기',200,313,'Preinfusion',1)
    restart();p.locator('[data-go="1"]').click();screen('Brewing')
    slider('brew-heat','브루잉 목표 온도',113,120,'Brewing',1)
    tap(348,67);screen('BrewStep')
    tap(420,189);wait('m.c.number(45,0)===1')
    slider('pour-start','주입 시작 시각',132,190,'BrewStep',5)
    slider('pour-weight','이번 주입량',240,190,'BrewStep',5)
    slider('pour-flow','주입 유량',348,190,'BrewStep',.5)
    slider('step-heat','브루잉 목표 온도',120,105,'BrewStep',1)
    browser.close()
