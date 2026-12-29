"""Verify the offline typefaces, rim geometry and responsive monitor in Chromium."""
from math import cos, sin, radians, hypot
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

from typography import FONT_FILES

out = Path('build/simulator-tests')
out.mkdir(parents=True, exist_ok=True)


def steam_point(level, radius=224):
    # Same endpoints as the native upper-right quadrant hit test.
    angle = radians(-4 - 82 * level / 7)
    return 240 + radius * cos(angle), 240 + radius * sin(angle)


def check_steam(level, enabled=True):
    drawing = run("""()=>{
        const calls={arc:[],lineTo:[],fillText:[]},restore={}
        for(const method in calls){
            restore[method]=ctx[method]
            ctx[method]=function(...args){
                calls[method].push(method==='fillText'?[this.font,...args,this.fillStyle]:args)
                return restore[method].apply(this,args)
            }
        }
        try{paint()}finally{Object.assign(ctx,restore)}
        const upperRight=([x,y])=>x>240&&y<240
        return {
            ticks:calls.lineTo.filter(p=>upperRight(p)&&Math.abs(Math.hypot(p[0]-240,p[1]-240)-231)<.01),
            filled:calls.arc.filter(p=>p[2]===224&&p[3]>Math.PI*1.5),
            marks:calls.arc.filter(p=>upperRight(p)&&p[2]===3),
            temperature:calls.arc.filter(p=>p[2]===217&&p[3]>Math.PI*1.5),
            fonts:calls.fillText.map(a=>a[0]),
            label:calls.fillText.find(a=>a[1]==='스팀'&&a[2]>300&&a[3]<180),
            digit:calls.fillText.find(a=>a[2]>300 && a[3]>180 && a[3]<210 && a[1]!=='단')
        }
    }""")
    assert len(drawing['ticks']) == 8, drawing
    for i, (x, y) in enumerate(drawing['ticks']):
        a, b = steam_point(i, 231)
        assert hypot(x-a, y-b) < .01, (x, y, a, b)
    assert drawing['fonts'] and all('NanumSquareNeo' in f for f in drawing['fonts'])
    assert bool(drawing['temperature']) == enabled, drawing
    if not enabled:
        assert drawing.get('label') and drawing['digit'][1] == '꺼짐', drawing
    assert len(drawing['filled']) == 2, drawing
    full, fill = drawing['filled']
    assert abs((fill[4]-fill[3])/(full[4]-full[3])-level/7) < 1e-6, drawing
    assert len(drawing['marks']) == 1, drawing
    x, y = drawing['marks'][0][:2]
    a, b = steam_point(level)
    assert hypot(x-a, y-b) < .01, (level, x, y, a, b)
    return drawing['digit'][-1] if drawing['digit'] else None


def xy(x, y):
    rect = p.locator('#lcd').bounding_box()
    return rect['x'] + rect['width'] * x/480, rect['y'] + rect['height'] * y/480


def shot(name):
    p.locator('.case').screenshot(path=out / f'next-{name}.png')


def check_fonts():
    # Query the fonts Chromium actually used, not just CSS font-family.
    run("""weights=>{
        const box=document.createElement('div')
        box.id='font-check'
        box.style='position:absolute;left:-2000px;top:0'
        for(const weight of weights){
            const el=document.createElement('div')
            el.id='font-'+weight
            el.style.font=weight+' 32px NanumSquareNeo'
            el.textContent='스팀 단계 0123456789 °C · mL/s 와이파이 꺼짐'
            box.append(el)
        }
        document.body.append(box)
    }""", list(FONT_FILES))
    run('document.fonts.ready')
    cdp = p.context.new_cdp_session(p)
    cdp.send('DOM.enable')
    cdp.send('CSS.enable')
    root = cdp.send('DOM.getDocument', {'depth': 0})['root']['nodeId']
    for weight, face in FONT_FILES.items():
        node = cdp.send('DOM.querySelector', {'nodeId': root, 'selector': f'#font-{weight}'})
        used = cdp.send('CSS.getPlatformFontsForNode', node)['fonts']
        assert len(used) == 1 and used[0]['isCustomFont'], used
        assert used[0]['postScriptName'] == 'NanumSquareNeoTTF-' + face, used
    cdp.detach()
    run("$('font-check').remove()")
    assert run("""()=>{
        const elements=all('body *').filter(e=>e.offsetWidth && [...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))
        return elements.every(e=>getComputedStyle(e).fontFamily.startsWith('NanumSquareNeo'))
    }""")
    print('PASS five embedded NanumSquare Neo faces and simulator controls')


def check_levels():
    for level in range(1, 8):
        # Begin one division away. Both endpoints must be reachable by a drag.
        p.mouse.move(*xy(*steam_point(level + 1 if level < 7 else level - 1)))
        p.mouse.down()
        p.mouse.move(*xy(*steam_point(level)), steps=6)
        wait(f'm.c.number(3,0)==={level}')
        check_steam(level)
        p.mouse.up()
        wait(f's[29]==={level} && s[24] && m.screen()==="Home"')
        check_steam(level)
        if level in (1, 4, 7):
            shot(f'steam-level-{level}')
    run('boot(false)')
    wait('ready && s[29]===7 && s[24]')
    bright = check_steam(7)
    p.mouse.move(*xy(360, 170))
    p.mouse.down()
    wait('!s[24]')
    p.mouse.up()
    assert check_steam(7, enabled=False) != bright
    p.mouse.move(*xy(*steam_point(6)))
    p.mouse.down()
    p.mouse.move(*xy(*steam_point(4)), steps=6)
    p.mouse.up()
    wait('s[29]===4 && !s[24]')
    assert check_steam(4, enabled=False) != bright
    shot('steam-off')
    p.mouse.move(*xy(360, 170))
    p.mouse.down()
    wait('s[24]')
    p.mouse.up()
    assert check_steam(4) == bright
    print('PASS 7 steam intervals, live preview, release, retained setting, off')


def setup_controls():
    # Advance the real simulator clock between presses for deterministic
    # keyboard and palette tests without depending on host rendering speed.
    run("""()=>{
        window.advanceTest=ms=>{m.c.advance(ms);s=m.state();paint();show()}
        window.startTest=async id=>{
            await boot(true)
            cancelAnimationFrame(frameId)
            advanceTest(280)
            if(id){m.c.shortcut(id);advanceTest(630)}
        }
        window.tapTest=(x,y,ms=65)=>{
            const r=lcd.getBoundingClientRect()
            const e={clientX:r.x+(x+.5)*r.width/480,clientY:r.y+(y+.5)*r.height/480}
            touch(e,1);advanceTest(ms);touch(e,1);touch(e,0);advanceTest(840)
        }
        window.labelsTest=()=>{
            const draw=ctx.fillText,labels=[]
            ctx.fillText=function(t,...args){
                if(!this.font.includes('NanumSquareNeo')||args.length!==2)
                    throw Error('Unexpected canvas typography: '+this.font+' / '+t)
                labels.push(String(t))
                return draw.call(this,t,...args)
            }
            try{paint()}finally{ctx.fillText=draw}
            return labels
        }
    }""")


def check_home_holds():
    for x, y, field in [(116, 170, 23), (360, 170, 24), (116, 275, 16), (360, 275, 19)]:
        run('startTest(0)')
        assert run(f'face.hit({x},{y}).hold') == 500
        before = run(f's[{field}]')
        run(f'tapTest({x},{y},500)')
        assert run(f'm.screen()==="Home" && s[{field}]!=={before}')
    run('startTest(0)')
    run('tapTest(360,170,499)')
    assert run('m.screen()==="Number" && m.c.number(14,0)===2 && s[24]===1')
    run('startTest(0)')
    run('tapTest(360,170,1500)')
    assert run('m.screen()==="Home" && !s[24]')
    run('tapTest(360,170,500)')
    assert run('m.screen()==="Home" && s[24]===1')
    run('tapTest(401,80,500)')
    assert run('m.screen()==="Number" && m.c.number(14,0)===2 && s[24]===1')
    # The original LCD still has its own one-second steam hold.
    run('startTest(0)')
    run('tabs[0].click();tapTest(357,112,999)')
    assert run('m.screen()==="Number" && s[24]===1')
    run('startTest(0)')
    run('tapTest(357,112,1000)')
    assert run('m.screen()==="Home" && !s[24]')
    run('tabs[1].click()')
    print('PASS home holds, 499/500 ms steam boundary, rim editor and classic 999/1000 ms')


def check_palettes():
    for theme in range(8):
        run('startTest(3)')
        run('m.c.wheel(500);advanceTest(250);tapTest(200,223)')
        assert run('m.screen()') == 'Themes'
        run(f'tapTest({111 + 86*(theme % 4)},{194 + 88*(theme // 4)});tapTest(240,395)')
        assert run(f'm.screen()==="Home" && m.c.number(0,0)==={theme}')
        check_steam(5)
        assert run('labelsTest()').count('그룹') == 1
        run('tapTest(240,326)')
        assert run('m.screen()') == 'Temperature'
        labels = run('labelsTest()')
        assert labels.count('그룹헤드') == 2 and '그룹' not in labels, labels
        if theme in (3, 6):
            shot('temperature-cream' if theme == 3 else 'temperature')
        run('tapTest(240,280)')
        assert run('m.c.number(1,0)') == 5
        run('tapTest(240,280)')
        assert run('m.c.number(1,0)') == 7
    print('PASS 8 palettes, steam geometry, both group head labels and sensor toggle')


def check_ring(content):
    # The ring is drawn last. Compare it to the content, and the side cards
    # to the flat background captured before the first control is drawn.
    # Side cards may reach the bezel. Tabs and keys must leave room.
    ring, top, left, right = run("""()=>{
        const arc=ctx.arc,fill=ctx.fillRect
        const pixels=()=>new Uint32Array(ctx.getImageData(0,0,960,960).data.buffer)
        let bg,content
        ctx.fillRect=function(x,y,w,h){
            fill.call(this,x,y,w,h)
            if(!x&&!y&&w===480&&h===480)bg=pixels()
        }
        ctx.arc=function(x,y,r,...args){
            if(x===240&&y===240&&r===229)content=pixels()
            return arc.call(this,x,y,r,...args)
        }
        try{paint()}finally{ctx.arc=arc;ctx.fillRect=fill}
        if(!bg||!content)throw Error('Missing circular inset')
        const now=pixels()
        let ring=0,top=0,left=0,right=0
        for(let y=0;y<960;y++)for(let x=0;x<960;x++){
            const i=y*960+x
            if(now[i]===bg[i])continue
            const radius=Math.hypot(x+.5-480,y+.5-480)/2
            if(radius>228&&radius<230&&now[i]!==content[i])ring++
            if(radius>219&&radius<227&&y<232)top++
            if(radius>232&&radius<238&&Math.abs(y-480)<110){
                if(x>480)right++
                else left++
            }
        }
        return [ring,top,left,right]
    }""")
    assert ring > 1000 and not top, (content, ring, top)
    if content == 'cards':
        assert left > 0 and right > 0, (left, right)
    else:
        assert left == 0 and right == 0, (left, right)


def check_cards():
    run('startTest(2)')
    check_ring('cards')
    shot('profile')
    # Check both ends and both sides of the dividers on the 280 px strip.
    for x, tab in [(104, 0), (194, 1), (193, 0), (376, 2), (286, 1), (287, 2), (240, 1)]:
        run(f'tapTest({x},87)')
        assert run('m.c.number(30,0)') == tab, (x, tab)
    run('tapTest(433,210)')
    assert run('m.c.number(36,0)') == 1
    run('startTest(1)')
    run('tapTest(240,67)')
    check_ring('cards')
    shot('presets')
    print('PASS both inset rings and side cards beyond the ring')


def check_brewing():
    run('startTest(1)')
    def taps(*points):
        for x, y in points:
            run(f'tapTest({x},{y})')
    def check_total(screen, grams):
        assert run(f'm.screen()==="{screen}" && m.c.number(42,0)==={grams}'), run('labelsTest()')

    check_total('Brewing', 270)
    assert '4회 주입   ·   예상 01:58' in run('labelsTest()')
    shot('brew-ready')
    taps((240, 60))
    assert '270 g  ·  01:58' in run('labelsTest()')
    shot('brew-presets')
    taps((159, 405), (348, 60), (132, 189), (350, 118))
    check_total('BrewStep', 270)  # The bloom has a fixed start and cannot be removed.
    shot('brew-bloom')
    taps((420, 189))
    shot('brew-edit')
    taps((157, 255))
    assert run('m.screen()==="Number" && m.c.number(10,0)===0')
    taps((375, 202))
    assert run('m.c.number(10,0)===2.5')
    shot('brew-ramp')
    taps((240, 400), (403, 118))
    check_total('BrewStep', 330)
    taps((350, 118))
    check_total('BrewStep', 270)
    taps((159, 405), (195, 265), (240, 189), (375, 202))
    assert any('275 g' in label for label in run('labelsTest()'))
    shot('brew-amount')
    taps((240, 400), (159, 405))
    check_total('Brewing', 270)
    taps((195, 265), (240, 189), (375, 202), (240, 400), (240, 417))
    check_total('Brewing', 275)
    run('startTest(1)')
    taps((240, 417))
    run('advanceTest(4000)')
    assert run('s[27]===1 && !m.c.number(78,0)')
    shot('brew-live')
    run('advanceTest(11000)')
    assert run('m.c.number(45,0)===1')
    shot('brew-wait')
    run('for(let i=0;i<23;i++)advanceTest(5000)')
    assert run('s[27]===2')
    shot('brew-done')
    run('startTest(0)')
    run('m.c.homeScale(1);advanceTest(1800);m.c.shortcut(1);advanceTest(850)')
    assert run('s[20] && m.screen()==="Brewing"')
    taps((240, 417))
    run('advanceTest(4200)')
    assert run('s[27]===1 && m.c.number(78,0)')
    assert '누적 주입량' not in run('labelsTest()')
    shot('brew-timed')
    print('PASS brewing timing, locked bloom, ramp, add/remove, undo/save, live and time-only')


def check_key_bounds():
    drawn, touch = run("""()=>{
        const drawn=[],touch=[],draw=ctx.roundRect
        const clearance=(x,y,w,h,r)=>{
            const dx=Math.max(Math.abs(240-x),Math.abs(240-x-w))
            const dy=Math.max(Math.abs(240-y),Math.abs(240-y-h))
            return 229-Math.hypot(dx-r,dy-r)-r
        }
        ctx.roundRect=function(x,y,w,h,r){
            if(h===40)drawn.push(clearance(x,y,w,h,r))
            return draw.call(this,x,y,w,h,r)
        }
        try{paint()}finally{ctx.roundRect=draw}
        for(let i=0;i<34;i++){
            const w=m.c.number(117,i)
            if(w<0)continue
            // Native ev_tx_touch extends two pixels beyond each key.
            touch.push(clearance(m.c.number(115,i)-2,m.c.number(116,i)-2,w+4,46,0))
        }
        return [drawn,touch]
    }""")
    assert len(drawn) == len(touch) == 30 and min(drawn) >= 14 and min(touch) >= 9, (drawn,touch)
    # Test through the actual event listeners with a finger held down.
    for key in (0, 9, 10, 18, 19, 25):
        x, y = run(f'[m.c.number(115,{key})+m.c.number(117,{key})/2,m.c.number(116,{key})+21]')
        p.mouse.move(*xy(x, y))
        p.mouse.down()
        run('advanceTest(80)')
        assert run('m.c.number(118,0)') == key
        check_ring('keys')
        p.mouse.up()
        run('advanceTest(170)')
    print(f'PASS 30 key regions, clearance {min(drawn):.1f} px drawn / {min(touch):.1f} px hit, 6 outer presses')


def check_keyboard():
    run('startTest(2)')
    run('tapTest(240,125);tapTest(240,272);tapTest(240,395);tapTest(240,395)')
    assert run('m.screen()') == 'TextInput'
    assert 'ㅂ' in run('labelsTest()')
    shot('keyboard')
    check_key_bounds()
    # Erasing a composed syllable may take several keystrokes.
    run('for(let i=0;i<72&&m.c.number(120,0);i++)tapTest(321,383)')
    assert run('m.c.number(120,0)') == 0
    run('tapTest(240,395)')
    assert '이름을 입력하세요' in run('labelsTest()')
    # 11 Hangul syllables fit the character count but overflow the native
    # name field. Reject without losing input, then save exactly 32 bytes.
    run('for(let i=0;i<11;i++){tapTest(176,173);tapTest(326,217)}')
    assert run('m.str(m.c.word(68,0))') == '거'*11
    assert '33 / 32' in run('labelsTest().join(" ")')
    run('tapTest(240,395)')
    assert run('m.screen()==="TextInput" && m.c.number(121,0)')
    shot('keyboard-limit')
    run('for(let i=0;i<3&&m.c.number(120,0)>10;i++)tapTest(321,383);tapTest(170,310)')
    assert 'q' in run('labelsTest()')
    run('tapTest(112,310);tapTest(60,172);tapTest(222,310);tapTest(60,172)')
    name = '거'*10 + 'Q1'
    assert run('m.str(m.c.word(68,0))') == name
    run('tapTest(240,395)')
    assert run('m.screen()') == 'Profiles'
    assert name in run('labelsTest()')
    run('tapTest(159,383)')
    assert run('m.screen()') == 'Home'
    assert run('m.profile()') == name and name in run('labelsTest()')
    shot('name-home')
    run('tapTest(240,395)')
    assert run('m.screen()') == 'Shot'
    assert name in run('labelsTest()')
    check_steam(5)
    shot('name-shot')
    print('PASS Korean composition, alphabet, symbols, empty name, 33/32 byte boundary, shot')


def check_targets():
    def goal(actual, saved):
        state = run('[s[19],m.c.number(125,0)]')
        assert state == [actual, saved], state
        if run('m.screen()') != 'Home':
            return
        arcs = run("""()=>{
            const list=[],draw=ctx.arc
            ctx.arc=function(...args){
                if(args[2]===224&&Math.abs(args[3]-86*Math.PI/180)<.001)list.push(args)
                return draw.apply(this,args)
            }
            try{paint()}finally{ctx.arc=draw}
            return list
        }""")
        shown = actual or saved
        assert len(arcs) == (2 if shown else 1), arcs
        if shown:
            full, fill = arcs
            assert abs((fill[4]-fill[3])/(full[4]-full[3])-shown/100) < 1e-6, arcs
        labels = run('labelsTest()')
        assert '목표 무게' in labels
        if not actual or run('s[20]'):
            assert '꺼짐' in labels and 'g' not in labels
        else:
            assert str(shown) in labels and 'g' in labels

    run('startTest(0)')
    run('tapTest(365,281,680)')
    goal(0, 36)
    shot('weight-paused')
    run('tapTest(116,166,680)')
    assert run('!s[23] && !s[24]')
    labels = run('labelsTest()')
    assert all(t in labels for t in ('목표 온도','스팀','목표 무게'))
    assert labels.count('꺼짐') == 3 and not any(t in labels for t in ('°C','단','g'))
    check_steam(5, enabled=False)
    shot('all-paused')
    run('tapTest(116,166)')
    assert '92' in run('labelsTest()')
    shot('boiler-off-detail')
    run('tapTest(240,400);tapTest(366,166)')
    assert '5' in run('labelsTest()')
    shot('steam-off-detail')
    run('startTest(0)')
    # The scale shortcut measures actual finger time, not the virtual clock.
    p.mouse.move(*xy(240, 278))
    p.mouse.down()
    p.wait_for_timeout(620)
    p.mouse.up()
    run('advanceTest(350)')
    assert run('s[20]')
    goal(36, 0)
    shot('scale-message')
    run('startTest(0)')
    run('tapTest(365,281);tapTest(240,266);tapTest(375,202);tapTest(240,125)')
    goal(0, 50.5)
    assert '50.5' in run('labelsTest()')
    shot('weight-paused-detail')
    run('tapTest(240,400)')
    run('(async()=>{await boot(false);cancelAnimationFrame(frameId);advanceTest(610)})()')
    goal(0, 50.5)
    run('tapTest(365,281);tapTest(375,202);tapTest(240,400)')
    goal(51, 0)
    run('tapTest(365,281);tapTest(240,125);tapTest(72,266);tapTest(240,400)')
    goal(0, 0)
    shot('weight-zero')
    run('(async()=>{await boot(false);cancelAnimationFrame(frameId);advanceTest(610)})()')
    goal(0, 0)
    run('tapTest(365,281,680)')
    goal(51, 0)
    print('PASS retained boiler/weight, scale off, detail switch, 0 g, restart and adjustment')


def check_monitor():
    run('startTest(0)')
    run("""()=>{
        const values={padval:'100%',padMode:'유량 · 9.0 mL/s',time:'600.0',bar:'12.0',
            flow:'9.0',grams:'1500.0',status:'다음 주입 대기'}
        for(const [key,value] of Object.entries(values))$(key).textContent=value
        duration=600;weightTop=1520
    }""")
    for width in [320, 340, 357, 358, 360, 375, 380, 381, 390, 412, 421, 450,
                  480, 481, 500, 768, 860, 861, 960, 1024, 1180, 1280]:
        p.set_viewport_size({'width': width, 'height': 880})
        checks = run("""()=>{
            const draw=g.fillText
            let chartOK=true
            g.fillText=function(t,x,y){
                const metrics=this.measureText(t)
                if(!this.font.includes('NanumSquareNeo') || x-metrics.actualBoundingBoxLeft<0 ||
                   x+metrics.actualBoundingBoxRight>chart.clientWidth)chartOK=false
                return draw.call(this,t,x,y)
            }
            try{plot()}finally{g.fillText=draw}
            const tops=selector=>all(selector).map(el=>el.getBoundingClientRect().top)
            const fits=selector=>all(selector).every(e=>e.scrollWidth<=e.clientWidth+1)
            return [document.documentElement.scrollWidth<=innerWidth,chartOK,
                fits('.metrics>div,.row,.card,.shortcuts,header,#padval'),
                $('padMode').offsetHeight<20,
                new Set(tops('.metrics b')).size===1,new Set(tops('.metrics i')).size===1]
        }""")
        assert all(checks), (width, checks)
        if width == 320:
            p.screenshot(path=out / 'next-mobile-wide-values.png', full_page=True)
    print('PASS 22 screen widths, paddle 100%, 600.0 s, 1500.0 g and chart bounds')


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    p = browser.new_page(viewport={'width': 1280, 'height': 880}, offline=True, has_touch=True)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('request', lambda r: errors.append(r.url[:100]))
    p.on('console', lambda e: errors.append(e.text[:200]) if e.type == 'error' else None)
    p.set_content(Path('Primus-Simulator.html').read_text())
    run = p.evaluate
    def wait(expression):
        p.wait_for_function(expression, timeout=5500)
    wait('ready')
    check_fonts()
    check_levels()
    setup_controls()
    check_home_holds()
    check_palettes()
    check_cards()
    check_brewing()
    check_keyboard()
    check_targets()
    check_monitor()
    assert not errors, errors
    browser.close()
