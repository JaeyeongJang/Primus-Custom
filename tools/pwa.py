"""Package the exact same /a/ shell for the device, local adapter and tests."""
from pathlib import Path
from primus_version import VERSION
from hashlib import sha256
from base64 import b64encode
import json
import os
import re
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'firmware/dashboard'
MIME={'primus.html':'text/html; charset=utf-8','check.html':'text/html; charset=utf-8',
      'app.webmanifest':'application/manifest+json','icon-192.png':'image/png',
      'apple-touch-icon-152x152.png':'image/png','apple-touch-icon-167x167.png':'image/png',
      'apple-touch-icon.png':'image/png',
      'icon-512.png':'image/png','regular.woff2':'font/woff2','bold.woff2':'font/woff2',
      'sw.js':'application/javascript; charset=utf-8'}

def info_schema():
    # The device and its cached dashboard can be upgraded independently.
    # Changing the order or name of any positional field changes the query.
    source = (ROOT/'firmware/monitor.inc').read_text(encoding='utf8')
    fields = []
    for group in ('PL_STATUS', 'PL_PREFS'):
        block = source.split(f'#define {group}(X)', 1)[1].split('#define', 1)[0]
        names = re.findall(r'X\(([a-z_0-9]+(?:\[\d+\])?)\)', block)
        if not names or block.count('X(') != len(names):
            raise ValueError(f'Unsupported field in {group}')
        fields.extend(names)
    if not fields or len(set(fields)) != len(fields):
        raise ValueError('Invalid /info fields')
    names = ' '.join(fields)
    return names, sha256(names.encode()).hexdigest()[:16]


def assets():
    page=(D/'index.html').read_text(encoding='utf8')
    for file in ['style.css','traces.css','timeline.css','insights.css','insights.js','app.js','steam.js','traces.js','analysis.js','timeline.js','editor.js','control.js','collection.js','replay.js','records.js','reliability.js','backup.js','ondo.js','sync.js']:
        token='/*'+file+'*/'
        assert page.count(token)==1
        page=page.replace(token,(D/file).read_text(encoding='utf8'))
    # One relay per build. The CSP and the client must always agree, and
    # neither the URL nor local storage can select an arbitrary recipient.
    env = os.environ.get('PRIMUS_ONDO_ENV', 'production')
    hosts = {'production': 'ondocoffee.kro.kr', 'develop': 'develop-develop.ondocoffee.pages.dev'}
    if env not in hosts:
        raise ValueError('PRIMUS_ONDO_ENV must be production or develop')
    assert page.count('__PL_ONDO_API__') == 2
    page = page.replace('__PL_ONDO_API__', f'https://{hosts[env]}/api/primus/')
    page = page.replace('__PL_ONDO_LABEL__', ' · 개발 서버' if env == 'develop' else '')
    names, tag = info_schema()
    assert page.count('__PL_INFO_FIELDS__') == page.count('__PL_INFO_TAG__') == 1
    page = page.replace('__PL_INFO_FIELDS__', names).replace('__PL_INFO_TAG__', tag)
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
