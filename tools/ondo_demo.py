from pathlib import Path
import base64, re, sys, subprocess, tempfile
R = Path(__file__).resolve().parents[1]
base = Path(sys.argv[1]).resolve()
work = tempfile.TemporaryDirectory()
stage = Path(work.name)
subprocess.run([sys.executable, str(R/'tools/ondo_patch.py'), str(base), str(stage)], check=True)
D = base/'page'
def src(f):
    # Never bundle an existing Firebase environment in an offline demo.
    if f == 'assets/js/config.js':
        return ''
    path = stage/'page'/f
    return (path if path.is_file() else D/f).read_text(encoding='utf-8')
def enc(f):return base64.b64encode(f.read_bytes()).decode()
h=src('index.html')
h=h.replace('<title>온도</title>','<title>온도 · 커피 일지 붙여넣기 체험판</title><meta http-equiv="Content-Security-Policy" content="connect-src \'none\'; font-src data:; img-src data: blob:; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; base-uri \'none\'">')
h=h.replace('href="assets/images/ondo-icon.png"','href="data:,"').replace('src="assets/images/ondo-icon.png"','src="data:image/png;base64,'+enc(D/'assets/images/ondo-icon.png')+'"')
def inlinecss(m):
 css=src(m[1])
 if 'styles.css' in m[1]:
  css=css[css.index(':root'):]
  for name,w in [('bRg','300 500'),('cBd','600 900')]:
   data=enc(R/'fonts'/(name+'.woff2'))
   css=f'@font-face{{font-family:NanumSquareNeo;font-weight:{w};src:url(data:font/woff2;base64,{data})}}'+css
 return '<style>'+css+'</style>'
def inlinejs(m):
 s=src(m[1])
 if m[1].endswith('/share.js'):
  s=s[:s.index('      try {')] + "      $('#qr-status').textContent='체험판에서는 아래 레시피 코드를 사용하세요.';\n"+s[s.index('    }\n    return { share };'):]
 s=s.replace('ondo-local','ondo-primus-local-preview')
 return '<script>'+s.replace('</script>','<\\/script>')+'</script>'
h=re.sub(r'<link rel="stylesheet" href="(assets/[^"?]+)(?:\?[^"]*)?"\s*/?>',inlinecss,h)
h=re.sub(r'<script src="(assets/[^"?]+)(?:\?[^"]*)?"></script>',inlinejs,h)
h=h.replace('<main>', '''<main><p style="background:#e5e8dd;padding:10px 14px;border-radius:8px;line-height:1.6;font-size:13px">온도 · 로컬 체험판　커피 일지 → 커피 기록 → 프리머스 추출 결과 붙여넣기. 이 파일에서 만든 기록은 운영 계정에 동기화되지 않습니다.</p>''')
h=h.replace('</head>','<style>#login,#settings,.ai-open-button{display:none!important}</style></head>')
h = re.sub(r'(?m)^[ \t]+$', '', h)
(R/'demo').mkdir(exist_ok=True)
(R/'demo/Ondo-Journal-Demo.html').write_text(h+'\n<!-- '+(R/'fonts/OFL.txt').read_text(encoding='utf-8')+' -->',encoding='utf-8')
work.cleanup()
