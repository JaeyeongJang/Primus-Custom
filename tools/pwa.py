"""Package the exact same /a/ shell for the device, local adapter and tests."""
from pathlib import Path
from primus_version import VERSION
from hashlib import sha256
from base64 import b64encode
import json
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'firmware/dashboard'
MIME={'primus.html':'text/html; charset=utf-8','check.html':'text/html; charset=utf-8',
      'app.webmanifest':'application/manifest+json','icon-192.png':'image/png',
      'apple-touch-icon-152x152.png':'image/png','apple-touch-icon-167x167.png':'image/png',
      'apple-touch-icon.png':'image/png',
      'icon-512.png':'image/png','regular.woff2':'font/woff2','bold.woff2':'font/woff2',
      'sw.js':'application/javascript; charset=utf-8'}

def assets():
    page=(D/'index.html').read_text(encoding='utf8')
    for file in ['style.css','traces.css','timeline.css','app.js','steam.js','traces.js','analysis.js','timeline.js','editor.js','control.js','collection.js','replay.js','records.js','reliability.js','backup.js','sync.js']:
        token='/*'+file+'*/'
        assert page.count(token)==1
        page=page.replace(token,(D/file).read_text(encoding='utf8'))
    # Keep the font copyright notice and OFL with embedded and standalone pages.
    license=(ROOT/'fonts/OFL.txt').read_text(encoding='utf8')
    assert '</script' not in license.lower()
    page=page.replace('<script>',f'<script type="text/plain" id="font-license">{license}</script>\n<script>',1)
    check=(ROOT/'firmware/check.html').read_text(encoding='utf8')
    pages={'primus.html':page,'check.html':check}
    for file in ['base.css','session.js','latency.js','offline.js']:
        token='/*'+file+'*/'
        script=(D/file).read_text(encoding='utf8')
        for name,html in pages.items():
            assert html.count(token)==1
            pages[name]=html.replace(token,script)
    items={name:html.replace('__PL_VERSION__',VERSION).encode() for name,html in pages.items()}
    items.update({name:(D/name).read_bytes() for name in MIME if name not in items})
    items['sw.js']=items['sw.js'].replace(b'__PL_VERSION__',VERSION.encode())
    rev=sha256(b''.join(items.values())).hexdigest()[:16]
    fingerprints={k:b64encode(sha256(v).digest()).decode() for k,v in items.items() if k!='sw.js'}
    items['sw.js']=items['sw.js'].replace(b'__REVISION__',rev.encode()).replace(
        b'__FINGERPRINTS__',json.dumps(fingerprints,separators=(',',':')).encode())
    return items
