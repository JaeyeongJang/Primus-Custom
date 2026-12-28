"""Build a private, unsigned Naoken LCD application for local read-only tests.
Only modifies build/diagnostic and build/release (disposable). Never connects to hardware or publishes.
"""
import gzip
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import zipfile

from build import R, bundle

BASE = R / 'build/diagnostic'
FW = BASE / 'naoken_fw'
PORT = BASE / 'fw_common/port_esp32'
OUT = R / 'build/release'
BLE = 'esp-arduino-ble-scales-574151e'
BIN = 'Primus-Local-v0.7-KD360X-test.bin'


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def checked(name, expected):
    path = R / 'vendor' / name
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, name)
    return path


def replace(s, old, new):
    require(s.count(old) == 1, 'Unexpected input at ' + old[:70])
    return s.replace(old, new)


def write(path, data):
    if isinstance(data, str):
        data = data.encode()
    if not path.exists() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def prepare():
    naoken = checked('Naoken_src_20261227_194_9.zip',
                     '6d3737f29f0db6d2f46e61f280e7f5b6dbec19358bf95edca4e5a6a328646998')
    scales = checked(BLE + '.tar.gz',
                     'a1ef8c198be3a5d058494e1f7adb5b1dca172eb51b20163a49afa8f6fef86a64')
    with zipfile.ZipFile(naoken) as z:
        for p in z.namelist():
            if not p.endswith('/'):
                write(BASE / p, z.read(p))
    with tarfile.open(scales) as tar:
        for f in tar:
            if f.isfile():
                write(BASE / f.name, tar.extractfile(f).read())
    write(BASE / BLE / 'library.json',
          '{"name":"esp-arduino-ble-scales","version":"0.0.1","frameworks":"arduino","license":"MIT"}\n')
    ini = FW / 'platformio.ini'
    data = re.sub(r'lvgl=symlink:.*', 'lvgl/lvgl@9.6.0', ini.read_text(encoding='utf8'))
    data = re.sub(r'esp-arduino-ble-scales=symlink:.*',
                  'esp-arduino-ble-scales=symlink://../' + BLE, data)
    require('D:/temp/' not in data, 'Dependencies')
    write(ini, data)
    # This build only accepts local PIN sessions and disallows all web commands.
    path = FW / 'src/web/nk_mirror.c'
    s = path.read_text(encoding='utf8')
    start = s.index('    if (url) { wp_load(); if (WP.pin[0])')
    s = s[:start] + '    if (url) snprintf(url, n, "http://%s/a/check.html?v=07", addr);\n' + s[s.index('\n', start)+1:]
    s = replace(s, 'dev_load(); mp_load(); ctl = MP.ctl == 1;', 'dev_load(); mp_load(); ctl = false;')
    s = replace(s, '    if (v == ctl) return;', '    if (v || v == ctl) return;')
    s = replace(s, 'bool nk_mirror_ext(void) { return MP.pad[0] == 1; }',
                'bool nk_mirror_ext(void) { return false; }')
    s = replace(s, 'if (nk_mirror_ext() == v) return;', 'if (v || nk_mirror_ext() == v) return;')
    start = s.index('    if (!on || !srv_up || !dev_ok)', s.index('bool nk_mirror_qr('))
    s = s[:start] + '    return false; /* Account QR disabled in the local test */' + s[s.index('\n}', start):]
    s = replace(s, '    int bu = bm_cookie_ok(rq);', '    int bu = 0;')
    anchor = '    if (!strcmp(rq->path, "/")) {'
    s = replace(s, anchor, '''    if (!strcmp(rq->path, "/reg") || !strcmp(rq->path, "/stok") ||
        (!strcmp(rq->path, "/") && (strstr(rq->query, "t=") || strstr(rq->query, "b=")))) {
        Q.kind = R_404; return;
    }
''' + anchor)
    write(path, s)
    path = PORT / 'web_esp32.cpp'
    s = replace(path.read_text(encoding='utf8'), '    httpd_register_uri_handler(msrv, &up);',
                '    (void)up; // Local diagnostics only. No POST /ctl route.')
    s = replace(s, 'httpd_resp_set_hdr(r, "Cache-Control", "max-age=86400");',
                'httpd_resp_set_hdr(r, "Cache-Control", strstr(ct, "text/html") ? "no-store" : "max-age=86400");')
    write(path, s)
    path = PORT / 'hal_esp32.cpp'
    s = replace(path.read_text(encoding='utf8'), '    if (http_alive || sta_st != 2 || !url) return false;',
                '    return false; // No placeholder HTTP requests (logs, Internet RC, OTA list).')
    write(path, s)
    # The vendor uses sample Internet addresses. Keep them out of every active endpoint.
    for filename in ('src/ui/ui_naoken_more.inc', 'src/core/nk_syslog.h', 'src/web/nk_rc.c',
                     'src/web/nk_mirror.h', 'src/app/nk_memdiag.c', 'web/common/nk_view.js'):
        path = FW / filename
        text = path.read_text(encoding='utf8')
        write(path, re.sub(r'https?://google[.]com/primus/', 'about:blank#disabled/', text))
    # No changes to the board protocol, machine control, safety or DFU code.
    html = bundle(True)
    html = replace(html, 'const allowed=online()&&l?.ctl', 'const allowed=false')
    html = replace(html, '머신에서 원격 조작을 허용하세요.', '통신 시험판 · 실제 조작은 머신에서만 가능합니다.')
    html = replace(html, "set('play',recording?", "set('play',!demo?'읽기 전용':recording?")
    html = replace(html, 'sim=simulate(plan);paint(true)\n</script>', '''sim=simulate(plan);paint(true)
if(embedded && location.hash==='#monitor'){
  $('connect').click()
  $('ok').click()
}
</script>''')
    write(FW / 'web/primus.html', html)
    write(FW / 'web/check.html', (R / 'firmware/check.html').read_bytes())
    path = FW / 'tools/embed_web.py'
    anchor = "o = ['/* nk_web_assets.c"
    items = ''.join(f"items.append(('/a/{name}', 'text/html; charset=utf-8', rd('{name}')))\n"
                    for name in ['primus.html', 'check.html'])
    write(path, replace(path.read_text(encoding='utf8'), anchor, items + anchor))


def verify(data):
    require(len(data) < 0x640000 and data[0] == 0xe9 and data[23] == 1, 'Image header / size')
    require(struct.unpack_from('<H', data, 12)[0] == 9 and data[3] >> 4 == 4, 'ESP32-S3, 16 MB')
    require(hashlib.sha256(data[:-32]).digest() == data[-32:], 'ESP image SHA-256')
    require(data[48:80].rstrip(b'\0') == version(data), 'Version mismatch')
    for name in ['primus.html', 'check.html']:
        raw = (FW / 'web' / name).read_bytes()
        require(('/a/' + name).encode() in data and gzip.compress(raw, 9, mtime=0) in data, name)
    require(b'/a/check.html?v=07' in data, 'LCD QR target')
    for marker in [b'http://google.com/primus/', b'https://google.com/primus/']:
        require(marker not in data, 'Unexpected HTTP URL')


def version(data):
    matches = re.findall(rb'NKBUILD:(\d{8}_\d+_\d+_T)\x00', data)
    require(len(matches) == 1, 'Expected one Naoken test build')
    return matches[0]


def main():
    prepare()
    subprocess.run([sys.executable, '-m', 'platformio', 'run', '-j', '5'], cwd=FW,
                   env={**os.environ, 'NK_NO_PUBLISH': '1'}, check=True)
    image = (FW / '.pio/build/naoken/firmware.bin').read_bytes()
    tag = version(image).decode()
    path = BASE / 'app-test.bin'
    write(path, image)
    sys.path.insert(0, str(FW / 'tools'))
    import nk_publish
    nk_publish.patch_app_desc(str(path), tag)
    data = path.read_bytes()
    verify(data)
    digest = hashlib.sha256(data).hexdigest()
    write(OUT / BIN, data)
    write(OUT / (BIN + '.sha256'), digest + '  ' + BIN + '\n')
    print(tag, len(data), digest, OUT / BIN)


if __name__ == '__main__':
    main()
