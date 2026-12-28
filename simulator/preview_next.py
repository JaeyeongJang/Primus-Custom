"""Generate the LCD overview from check_next.py browser captures."""
import base64
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

def inline(file):
    return base64.b64encode(Path(file).read_bytes()).decode()

screens = [
    ('home','홈 · 중앙 저울'), ('settings','설정 · 다섯 줄'), ('cream-update','펌웨어 업데이트 · 크림 테마'),
    ('themes','테마 색상'), ('layout','화면 구성 · 크림 테마'), ('config','길게 누르기'),
    ('heat','목표 온도'), ('smart-value-2','스마트 추출 · 목표 무게'), ('autooff','자동 꺼짐'),
    ('brew7','브루잉 · 주입량 조절'), ('step7','브루잉 · 차수 편집'), ('clock','가열 종료 후 대기 시계'),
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
