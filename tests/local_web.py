"""Inspect the actual C asset table and retired UI routes without building an image."""
import gzip
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from firmware import BASE, FW, PORT
from primus_web import RETIRED
from pwa import MIME, assets

for name in RETIRED:
    assert not (BASE / name).exists(), name

web = FW / 'src/web'
source = (web / 'nk_mirror.c').read_text()
ui = FW / 'src/ui'
lcd = (ui / 'ui_naoken.c').read_text() + (ui / 'ui_naoken_more.inc').read_text()
for item in ['nk_rc_tick(', 'nk_rc_stop(', 'nk_mirror_ext(', 'nk_mirror_srv_pairs(',
             'nk_mirror_register(', 'build_mpair(', 'ui_naoken_remote(', 'ui_naoken_sched_set(',
             'ui_naoken_upd_open(', 'MK_PROF_TEMP', 'mk_prof_temp_', 'g_br_tmp_prev',
             'bn_src_make(', 'bean_pictures_used(', 'static void build_prof(', 'bp_tmp_tick(']:
    assert item not in lcd + source + (FW / 'src/app/nk_app.c').read_text(), item
for item in ('dl_ring_lit(', 'dl_ring(', 'dw_draw(', 'dl_numw(', 'dl_tab('):
    assert item not in (ui/'ui_naoken_dial.inc').read_text(), item
for item in ['"/reg"', '"/stok"', '/a/nk.js', '/a/icon.png', '/a/mobile.css', '/a/tablet.css',
             'NKView(', 'text/html', 'msg_page(', 'sreg', 'window.location']:
    assert item not in source, item
assert '"/session"' in source and '"/a/primus.html"' in source and '"/a/check.html"' in source
for path in [FW/'src/core/nk_syslog.c', FW/'src/app/nk_memdiag.c', ui/'nk_lang_en.inc', ui/'ui_naoken_more.inc']:
    for obsolete in ['PrimusLog/', 'PrimusRC/', 'google.com/primus/', 'Naoken 서버', '인터넷 원격']:
        assert obsolete not in path.read_text(), (path, obsolete)
assert 'fw_web_upload_data(' in (web / 'nk_web.c').read_text()
assert (web / 'naoken_dfu.html').is_file(), 'The independent recovery AP must stay available'

# Test the actual pre-build hook, including a second run in the same output tree.
table = web / 'nk_web_assets.c'
before = table.read_bytes()
subprocess.run([sys.executable, FW / 'tools/embed_web.py'], cwd=FW, check=True)
assert before == table.read_bytes(), 'Non-deterministic asset generation'
arrays = re.findall(r'static const uint8_t file(\d+)\[\] = \{([^}]*)\};', before.decode())
entries = re.findall(r'\{ "([^"]+)", "([^"]+)", file(\d+), sizeof file\3 \}', before.decode())
assert len(arrays) == len(entries) == len(MIME) == 11
assert {url: mime for url,mime,_ in entries} == {'/a/'+name:mime for name,mime in MIME.items()}
assert {p.relative_to(FW / 'web').as_posix() for p in (FW / 'web').rglob('*') if p.is_file()} == set(MIME)
raw = assets()
for width, name in [(152,'apple-touch-icon-152x152.png'),(167,'apple-touch-icon-167x167.png'),(180,'apple-touch-icon.png'),(512,'icon-512.png')]:
    assert raw[name][16:24]==width.to_bytes(4,'big')*2
    assert name.encode() in raw['sw.js'] and name.encode() in raw['app.webmanifest']
    for page in ['primus.html','check.html']:
        assert f'rel="apple-touch-icon" sizes="{width}x{width}" type="image/png" href="/a/{name}"'.encode() in raw[page]
total = 0
for url, mime, index in entries:
    name = url.removeprefix('/a/')
    packed = bytes(map(int, re.findall(r'\d+', dict(arrays)[index])))
    data = packed if mime=='image/png' else gzip.decompress(packed)
    assert data == (FW / 'web' / name).read_bytes() == raw[name]
    if mime.startswith('text/html'):
        assert b"'/session'" in data and b'window.NK' not in data
        assert b'/a/nk.js' not in data and b'/a/tablet.css' not in data
    total += len(packed)

route = root / 'build/test-web-route'
assert '#include "pl_routing.inc"\n' in (PORT/'web_esp32.cpp').read_text()
subprocess.run(['c++','-std=c++11','-Wall','-Werror', '-I',PORT,root/'tests/routing.cpp','-o',route],check=True)
subprocess.run([route],check=True)
print(f'PASS {len(entries)} Primus PWA assets, {total:,} embedded bytes, no legacy website or remote dispatcher')
