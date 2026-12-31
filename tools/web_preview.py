"""Build a network-isolated, single HTML preview of the embedded dashboard."""
import argparse
import base64
from pathlib import Path
import re

from pwa import ROOT, assets
from primus_version import VERSION


def preview(*, review=False):
    files = assets()
    html = files['primus.html'].decode()
    html = re.sub(r'<link rel="(?:manifest|apple-touch-icon)"[^>]+>\n','',html)
    html, count = re.subn(r"connect-src [^;]+;", "connect-src 'none';", html)
    assert count == 1, 'Preview must not contact the production relay'
    html = html.replace("worker-src 'self'", "worker-src 'none'")
    html = html.replace("img-src 'self' data:; font-src 'self'", "img-src data:; font-src data:")
    for filename, mime in [('regular.woff2','font/woff2'),('bold.woff2','font/woff2'),('icon-192.png','image/png')]:
        url = 'data:'+mime+';base64,'+base64.b64encode(files[filename]).decode()
        html = html.replace('/a/'+filename,url)
    html = html.replace('primus-local','primus-preview-local').replace('primus08.shots','primus-preview-shots')
    html = html.replace('primus-profile-updates','primus-preview-changes')
    html = html.replace('/a/check.html','#demo').replace("location.replace('#demo')","location.reload()")
    html = html.replace('Primus · 로컬 대시보드','Primus · 웹 미리보기')
    html = html.replace('LOCAL '+VERSION,'WEB PREVIEW')
    html = html.replace('href="#demo" class="stamp" title="연결 진단 열기"',
                        'href="#demo" class="stamp" title="미리보기 설정"')
    html = html.replace('>연결 진단</a>','>미리보기 설정</a>')
    offline = (ROOT/'firmware/dashboard/offline.js').read_text()
    assert html.count(offline)==1
    html = html.replace(offline, "async function prepareOffline(){document.documentElement.classList.add('neo')}")
    html = html.replace("화면 저장 완료 · 대시보드를 즐겨찾기에 추가하면 머신을 끈 뒤에도 동기화된 기록과 프로필을 볼 수 있습니다.",
                        "미리보기는 실제 머신과 통신하지 않습니다. 저장 내용은 이 브라우저의 체험용 데이터입니다.")
    html = html.replace('<body>', '''<body>
<div id="demo"><b>미리보기 · 가상 머신</b>
<button id="demoReview" disabled type="button">스마트 결과</button>
<button id="demoHeat" type="button">예열 시연</button>
<button id="demoLcd" type="button" title="가상 LCD 모드 전환 · 홈, 스마트 추출, 브루잉">LCD · 홈</button>
<button id="demoShot" type="button" title="선택한 프로필의 예시 그래프를 표시합니다. 에스프레소는 최대 120초, 브루잉은 4배속으로 시연합니다.">추출 시연</button>
<button id="demoSteam" type="button">스팀 시연</button>
<button id="demoFlush" type="button">물흘리기 시연</button>
<button id="demoHot" type="button">온수 시연</button>
<button id="demoCup" type="button" title="가상 저울 위의 컵을 내리거나 빈 컵을 올립니다.">컵 내리기</button>
<button id="demoOnline" type="button">연결 끊기</button>
<button id="demoAccess" type="button">가상 LCD · 허용된 기기</button></div>
<dialog id="demoDevices" aria-labelledby="demoDevicesTitle">
 <div class="flex"><span class="eyebrow">가상 LCD · 웹 연결</span><button type="button" class="soft" id="demoClose">닫기</button></div>
 <h2 id="demoDevicesTitle">허용된 기기</h2>
 <div id="demoDeviceRow" class="flex"><b id="demoDeviceName"></b><button type="button" class="action" id="demoChange"></button></div>
 <p class="sub" id="demoGuide"></p>
</dialog>''')
    html = html.replace('</style>', '''
#demo{background:#302e29;color:white;display:flex;gap:12px;align-items:center;justify-content:center;flex-wrap:wrap;padding:9px 10px;font-size:12px}
#demo button{border:1px solid #918a76;border-radius:6px;padding:6px 10px;font-weight:400}
#demoReview{background:#faf6eb;color:#302e29;border-color:#faf6eb}
#demoDevices{width:394px;padding:22px}
#demoDevices h2{margin:10px 0 16px;font-size:23px}
#demoDevices .soft{min-height:36px;padding:5px 14px}
#demoDeviceRow{padding:12px 14px;background:var(--bg);border-radius:9px;margin:0 0 14px}
#demoChange.bad{background:#f7e6de;color:#9b3a21}
#demoAccess.waiting{background:#ffdfbb;border-color:#ffdfbb;color:#302e29}
@media(max-width:480px){#demo{font-size:11px;gap:6px}#demo button{padding:6px}}
@media(max-width:370px){#demo b{width:100%;text-align:center}}
</style>''')
    fallback = 'try{await restore()}catch{db=null;storeError()}'
    assert html.count(fallback) == 1
    html = html.replace(fallback, 'try{await restore()}catch{usePreviewMemory()}')
    html = html.replace('await restoreGraphs(cachedItems)', 'await restoreGraphs(cachedItems);await restorePreview()')
    html = html.replace('if(db&&window.BroadcastChannel)', 'if(db&&!(db instanceof Map)&&window.BroadcastChannel)')
    if review:
        html = html.replace('<div id="demo">','<div id="demo" data-review>')
        html = html.replace('primus-preview-local','primus-preview-review')
    fixture = (ROOT/'demo/dashboard.js').read_text(encoding='utf8')
    # Install the fixture before the asynchronous database restore can poll.
    html = html.replace('<script>', '<script>'+fixture+'\n</script>\n<script>',1)
    assert 'navigator.serviceWorker' not in html and not re.search(r"""["'(]/a/""", html)
    return html


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', nargs='?', type=Path, default=ROOT/'build/Primus-Web-Preview.html')
    parser.add_argument('--review', action='store_true', help='Open with the synthetic smart result and controls expanded.')
    args = parser.parse_args()
    output = args.path
    output.parent.mkdir(exist_ok=True,parents=True)
    output.write_text(preview(review=args.review),encoding='utf8')
    print(output)
