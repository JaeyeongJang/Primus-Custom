"""Run from the checkout root. Headless Chromium, with networking disabled."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

html=Path('Primus-Simulator.html').read_text()
out=Path('build/simulator-tests')
out.mkdir(parents=True,exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    p=browser.new_page(viewport={'width':1280,'height':880},offline=True,has_touch=True)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('request',lambda r:errors.append(r.url[:100]))
    p.set_content(html)
    run=p.evaluate
    p.wait_for_function('ready && m.screen()==="Home"',timeout=5000)
    run('document.fonts.ready')
    p.locator('[data-design=classic]').click()
    for w in [360,390,1280]:
        p.set_viewport_size({'width':w,'height':880})
        assert run('document.documentElement.scrollWidth<=innerWidth')
        assert run('document.querySelector("#paddle").getBoundingClientRect().bottom<innerHeight')
        p.screenshot(path=out/f'primus-{w}.png',full_page=True)
    def touch(x,y):
        rect=p.locator('#lcd').bounding_box()
        p.touchscreen.tap(rect['x']+rect['width']*x/480,rect['y']+rect['height']*y/480)
        p.wait_for_timeout(450)
    touch(122,110)
    assert run('m.screen()')=='Number'
    touch(240,400)
    assert run('m.screen()')=='Home'
    p.locator('#steam').click()
    p.wait_for_function('s[14]===1',timeout=3000)
    p.locator('#steam').click()
    p.wait_for_function('!s[14]',timeout=3000)
    p.locator('#scale').click()
    p.wait_for_function('!s[30]',timeout=3000)
    p.locator('#scale').click()
    p.wait_for_function('s[30]===1',timeout=3000)
    p.locator('#paddle').focus()
    p.keyboard.press('End')
    p.wait_for_function('s[12]===1 && s[4]>8 && s[6]>1',timeout=6000)
    p.locator('#pause').click()
    t=run('s[0]')
    p.wait_for_timeout(120)
    assert run('s[0]')==t
    p.locator('[data-speed="2"]').click()
    p.locator('#paddle').focus()
    for _ in range(42):p.keyboard.press('ArrowLeft')
    p.wait_for_function('s[4]<6 && s[6]>5',timeout=5000)
    p.screenshot(path=out/'paddle.png',full_page=True)
    p.locator('#zero').click()
    p.wait_for_function('s[2]===0 && !wasActive',timeout=4000)
    assert run('m.reason()')=='패들 OFF'
    with p.expect_download(timeout=4000) as event:p.locator('#csv').click()
    event.value.save_as(out/'shot.csv')
    assert len((out/'shot.csv').read_text().splitlines())>20
    assert run('store.has("hs00")')
    run('boot(false)')
    assert run('store.has("hs00") && s[2]===0 && !s[3]')
    print('PASS offline layout, LCD touch, steam, scale, paddle, pause, resume, recording, CSV and soft restart')
    # Advance virtual time in-process, including the actual UI, without waiting for real shots.
    run('''async()=>{
      window.testCase=async(name)=>{
       const mm=await machine(binary,new Map()),c=mm.c
       c.advance(6100)
       function step(t){c.advance(t);if(mm.state()[3])throw Error(name+' controller error '+mm.state()[3])}
       function touch(x,y,t=60,u=x,v=y){
        step(500);c.tap(x,y,1);step(t)
        for(let j=1;j<=10;j++){c.tap(x+(u-x)*j/10,y+(v-y)*j/10,1);step(10)}
        c.tap(u,v,0);step(500)
       }
       const ok=q=>{if(!q)throw Error(name+' '+mm.screen()+' '+mm.state()+' '+mm.reason())}
       const a=i=>mm.state()[i]
       if(name==='profile'){touch(240,395);ok(a(2)===1);step(65000);ok(a(2)===0&&mm.reason()==='프로필 시간 완료')}
       if(name==='pour'){touch(240,219,530,240,315);ok(mm.screen()==='Brewing');touch(240,417);step(130000);ok(a(27)===2&&Math.abs(a(6)-270)<4)}
       if(name==='flow'){touch(99,283,520);ok(a(16)===1);c.control(0,45);step(4000);ok(a(11)===1&&a(5)>1&&a(12)===1);c.control(0,0);step(1300);ok(!a(2))}
       if(name==='target'){touch(377,280);touch(240,125);ok(a(19)===0);touch(240,125);ok(a(19)===36);touch(108,266);touch(240,400);c.control(0,88);step(12000);ok(a(2)===0&&a(6)>7&&a(6)<12)}
       if(name==='controls'){touch(122,112);touch(75,269,50,408,269);ok(a(28)===98);touch(240,400);touch(25,300,65,83,397);ok(a(17)===6)}
       if(name==='hot'){touch(159,383);ok(a(2)===3)}
       if(name==='flush'){touch(321,383);ok(a(2)===2)}
       if(name==='takeover'){touch(240,395);ok(!a(12));c.control(0,64);step(2200);ok(a(12)===1&&a(2)===1)}
       if(typeof name==='number'){ok(c.shortcut(name));step(600);ok(mm.screen()===['','Brewing','Profiles','SettingsIndex','Profiles','Smart'][name])}
      }
    }''')
    for test in ['profile','pour','flow','target','controls','hot','flush','takeover',1,2,3,4,5]:
        run('name=>testCase(name)',test)
        print('PASS',test,flush=True)
    assert not errors,errors
    browser.close()
