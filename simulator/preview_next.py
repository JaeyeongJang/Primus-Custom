"""Generate the LCD overview from check_next.py browser captures."""
import base64
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

def inline(file):
    return base64.b64encode(Path(file).read_bytes()).decode()

screens = [
    ('home','에스프레소 홈'), ('paddle-warning','패들 복귀 안내'), ('heat','목표 온도 상세'),
    ('settings','설정'), ('pi','프리인퓨전'), ('profile-menu','프로필 관리'),
    ('themes','테마 색상'), ('layout','화면 구성 · 크림 테마'), ('brightness','디스플레이 밝기'),
    ('flush-time','물흘리기'), ('hot-water','온수 정량'), ('soak','적심 세기'),
    ('soak-end','적심 종료'), ('soak-pause','정지 대기'), ('brew-heat','브루잉 목표 온도'),
    ('pour-start','주입 시작 시각'), ('pour-weight','주입량'), ('pour-flow','주입 유량'),
    ('clean-ready','커피 회로 세척'), ('clean-run','스팀 회로 세척 · 크림 테마'), ('backflush-run','백플러싱'),
]
html = """<!doctype html><meta charset="UTF-8"><style>
@font-face{font-family:Neo;src:url(data:font/woff2;base64,"""+inline('fonts/cBd.woff2')+""")}
body{margin:0;background:#f7f3ec;color:#503423;font:20px Neo;padding:44px 52px}
header{display:flex;align-items:center;justify-content:space-between;
border-bottom:1px solid #ded3c8;padding-bottom:24px;margin-bottom:31px}
b{font:bold 26px Arial;letter-spacing:4px}
span{color:#8a6550;font-size:18px}
main{display:grid;grid-template-columns:repeat(3,1fr);gap:37px 22px;text-align:center}
img{width:98%;display:block;margin:0 auto 20px;border-radius:100%;box-shadow:0 10px 20px -10px #32221865}
</style><header><b>PRIMUS</b><span>KD360X　 /　 신버전 LCD　 ·　 캐러멜</span></header><main>"""
for name, title in screens:
    data = inline(f'build/simulator-tests/next-{name}.png')
    html += f'<div><img src="data:image/png;base64,{data}">{title}</div>'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    page = browser.new_page(viewport={'width':1300,'height':820},offline=True)
    page.set_content(html+'</main>')
    page.evaluate('document.fonts.ready')
    page.screenshot(path='simulator/next-preview.png',full_page=True)
    browser.close()
