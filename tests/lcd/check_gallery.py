"""Verify both the offline viewer and individual capture dimensions."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[2]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
    for width,height in [(390,844),(1280,920)]:
        page=browser.new_page(viewport={'width':width,'height':height},offline=True)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content((root/'firmware/design/Primus-LCD.html').read_text())
        page.locator('nav').get_by_role('button',name='설정', exact=True).click()
        page.screenshot(path=root/f'build/LCD-{width}.png')
        assert page.locator('h1').inner_text()=='설정'
        page.locator('nav button').first.click()
        names=set()
        for i in range(60):
            page.locator('#screen').evaluate('(img)=>img.decode()')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('#screen').evaluate('(img)=>img.naturalWidth===480&&img.naturalHeight===480')
            names.add(page.locator('#thumbs .on').get_attribute('data-id'))
            page.keyboard.press('ArrowRight')
        assert len(names)==60 and not errors and page.locator('h1').inner_text()=='홈·압력'
        print(f'PASS offline LCD viewer at {width}px: all {len(names)} screens')
        page.close()
    page=browser.new_page(viewport={'width':1440,'height':1300},offline=True)
    page.set_content((root/'firmware/design/Primus-LCD.html').read_text())
    page.evaluate("""() => {
      const groups = [...document.querySelectorAll('nav button')];
      const frames = {};
      for(const group of groups) {
        group.click();
        for(const thumb of document.querySelectorAll('#thumbs button')) {
          frames[thumb.dataset.id] = thumb.querySelector('img').src;
        }
      }
      const titles = {
        home:'홈', profile:'에스프레소 프로필', shot:'추출 중', history:'히스토리',
        brew:'브루잉', 'pour-edit':'주입 단계 편집', pouring:'브루잉 진행', sensors:'온도 상세',
        settings:'설정', scale:'저울 연동', timer:'예약 편집', clock:'대기 시계'
      };
      document.querySelector('main').innerHTML =
        '<header><b>PRIMUS LOCAL</b><small>KD360X　 /　LCD 디자인 시안　 ·　 0.11</small></header><section>'+
        Object.entries(titles).map(([id,title])=>'<div><img src="'+frames[id]+'">'+title+'</div>').join('')+'</section>';
    }""")
    page.add_style_tag(content="""
    body{background:#100f0e}
    main{max-width:none;padding:36px 52px 32px}
    header{margin:0 0 38px;padding:0 0 22px}
    header b{font-size:23px} small{font-size:20px}
    section{display:grid;grid-template-columns:repeat(4,1fr);gap:36px 28px;text-align:center;font-size:21px}
    section img{width:300px;height:300px;display:block;margin:0 auto 15px;border-radius:50%;
    box-shadow:0 0 0 4px #050504,0 0 0 5px #514638}
    """)
    page.evaluate('Promise.all([...document.images].map(im=>im.decode()))')
    page.locator('main').screenshot(path=root/'firmware/design/screens.png')
    browser.close()
