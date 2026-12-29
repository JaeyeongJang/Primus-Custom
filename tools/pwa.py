"""Package the exact same /a/ shell for the device, local adapter and tests."""
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'firmware/dashboard'
MIME={'primus.html':'text/html; charset=utf-8','check.html':'text/html; charset=utf-8',
      'app.webmanifest':'application/manifest+json','icon-192.png':'image/png',
      'icon-512.png':'image/png','sw.js':'application/javascript; charset=utf-8'}

def assets():
    page=(D/'index.html').read_text(encoding='utf8')
    for file in ['style.css','app.js','editor.js','sync.js']:
        token='/*'+file+'*/'
        assert page.count(token)==1
        page=page.replace(token,(D/file).read_text(encoding='utf8'))
    check=(ROOT/'firmware/check.html').read_text(encoding='utf8')
    token='/*latency.js*/'
    assert page.count(token)==check.count(token)==1
    timing=(D/'latency.js').read_text(encoding='utf8')
    items={name:html.replace(token,timing).encode()
           for name,html in [('primus.html',page),('check.html',check)]}
    items.update({name:(D/name).read_bytes() for name in MIME if name not in items})
    rev=sha256(b''.join(items.values())).hexdigest()[:16]
    items['sw.js']=items['sw.js'].replace(b'__REVISION__',rev.encode())
    return items
