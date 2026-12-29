"""Create the current contact sheet and a local comparison with simulator captures."""
from pathlib import Path
import os
from primus_version import VERSION
import base64
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NATIVE = Path(os.environ.get('LCD_OBJECTS',ROOT/'build/host23'))/'caramel'
REFERENCE = ROOT/'build/simulator-tests'
RELEASE = ROOT/'firmware'/('v'+VERSION)

def uri(p):
    mime='image/png' if p.suffix=='.png' else 'font/woff2'
    return 'data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode('ascii')

screens=[
    ('home','home','홈'),('profile','profile','에스프레소 프로필'),('steam','steam','스팀 설정'),
    ('brew','brew-ready','브루잉'),('preset','brew-presets','브루잉 프리셋'),('edit1','brew-edit','주입 단계 편집'),
    ('temperature','temperature','온도 상세'),('menu','settings','설정'),('themes','themes','커스터마이즈'),
    ('manage','profile-menu','프로필 관리'),('keyboard','keyboard','키패드'),('smart','smart','스마트 추출'),
    ('clock','clock','대기 시계'),('amount','pour-weight','주입량'),('pouring','brew-timed','브루잉 진행'),
]
style="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Primus Local """+VERSION+""" · KD360X</title>
<style>@font-face{font-family:Neo;src:url("""+uri(ROOT/'fonts/cBd.woff2')+""")}
*{box-sizing:border-box}body{margin:0;background:#f8f4ed;color:#31251e;font:16px/1.6 Neo,sans-serif}
main{max-width:1020px;margin:auto;padding:30px 3vw}h1{font-size:clamp(22px,4vw,34px);margin:0}
p{color:#806451;margin:4px 0 14px;font-size:clamp(13px,2vw,17px)}
nav,section{display:grid;grid-template-columns:1fr 1fr;gap:4%;text-align:center}
nav{position:sticky;top:0;background:#f8f4edfa;color:#865730;z-index:2;padding:14px 0;border-bottom:1px solid #d1c2ad;font-size:clamp(13px,2.1vw,21px)}
h2{text-align:center;margin:25px 0 14px;font-size:clamp(16px,2vw,20px)}
section{padding-bottom:30px;border-bottom:1px solid #d1c2ad}
figure{aspect-ratio:1;margin:0;overflow:hidden;border-radius:50%;box-shadow:0 6px 14px #35261832}
img{width:100%;display:block}section figure:first-child img{width:106%;margin:-3%}
article{display:grid;grid-template-columns:repeat(3,1fr);gap:36px;text-align:center;margin-top:26px;font-size:21px}
article img{width:384px;margin:0 auto 16px;border-radius:50%;border:9px solid #282624;box-shadow:0 0 0 2px #565049,0 7px 17px #44220030}
</style>"""

def preview():
    RELEASE.mkdir(exist_ok=True)
    sheet=style+'<main style="max-width:none;padding:36px 42px"><h1>Primus Local &nbsp; '+VERSION+'</h1><p>KD360X &nbsp; / &nbsp; 캐러멜 &nbsp; · &nbsp; 펌웨어 LCD 코드로 PC에서 실행한 화면</p><article>'
    for name,_,label in screens[:6]:
        sheet+=f'<div><img src="{uri(NATIVE/(name+".png"))}">{label}</div>'
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=shutil.which('chromium')) as browser:
            page=browser.new_page(viewport={'width':1400,'height':720},offline=True)
            page.set_content(sheet+'</article></main></html>')
            page.evaluate('document.fonts.ready')
            assert page.evaluate('Array.from(document.images).every(i=>i.naturalWidth===480)')
            page.screenshot(path=RELEASE/'LCD.png',full_page=True)
            if not (REFERENCE/'next-home.png').exists():
                return
            comparison=style+'<main><h1>Primus Local &nbsp; '+VERSION+'</h1><p>PC에서 실행한 두 화면입니다. 센서값과 상태, 선택한 항목은 다를 수 있어요.</p><nav><div>시뮬레이터 · 캐러멜 11</div><div>'+VERSION+' · 펌웨어 LCD 코드</div></nav>'
            for name,ref,label in screens:
                comparison+=f'<h2>{label}</h2><section>'
                for p in (REFERENCE/f'next-{ref}.png',NATIVE/f'{name}.png'):
                    comparison+=f'<figure><img alt="{label}" src="{uri(p)}"></figure>'
                comparison+='</section>'
            comparison+='</main></html>'
            page.set_content(comparison)
            assert page.evaluate('Array.from(document.images).every(i=>i.naturalWidth>0)')
            (ROOT/f'build/Primus-{VERSION}-Compare.html').write_text(comparison,encoding='utf8')

if __name__=='__main__':
    preview()
