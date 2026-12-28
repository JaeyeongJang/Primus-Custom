"""Build the Primus Local LCD application with signed OTA discovery.
Only modifies build/diagnostic and build/release18 (disposable). Never connects to hardware or publishes.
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

from build import R

BASE = R / 'build/diagnostic'
FW = BASE / 'naoken_fw'
PORT = BASE / 'fw_common/port_esp32'
OUT = R / 'build/release18'
BLE = 'esp-arduino-ble-scales-574151e'
BIN = 'Primus-Local-v0.18-KD360X-test.bin'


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


def prepare(device_https=True):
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
    # This build restricts local PIN sessions to profile edits, selections, scale tare and receipt probes.
    path = FW / 'src/web/nk_mirror.c'
    s = path.read_text(encoding='utf8')
    start = s.index('    /* work log 205', s.index('bool nk_mirror_qr_local('))
    end = s.index('    if (url) { wp_load(); if (WP.pin[0])', start)
    s = s[:start] + '    if (url) snprintf(url, n, "http://%s/a/check.html", addr);\n' + s[s.index('\n', end)+1:]
    s = replace(s, 'dev_load(); mp_load(); ctl = MP.ctl == 1;', 'dev_load(); mp_load(); ctl = false;')
    from local09 import edit
    s = edit(R, FW, s, replace)
    from lcd10 import apply_lcd
    apply_lcd(R, FW)
    from lcd11 import apply_design
    apply_design(R, FW)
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
    s = path.read_text(encoding='utf8')
    s = replace(s, 'httpd_resp_set_hdr(r, "Cache-Control", "max-age=86400");',
                'httpd_resp_set_hdr(r, "Cache-Control", strstr(ct, "text/html") ? "no-store" : "max-age=86400");')
    write(path, s)
    path = PORT / 'hal_esp32.cpp'
    s = replace(path.read_text(encoding='utf8'), '    if (http_alive || sta_st != 2 || !url) return false;',
                '    return false; // No placeholder HTTP requests (logs, Internet RC, OTA list).')
    # RSSI is queried by the web worker outside the LCD lock. No scanning or new connection.
    anchor = 'extern "C" const char *hal_wifi_line(void)\n{\n    static char b[200];'
    s = replace(s, anchor, 'extern "C" int pl_wifi_rssi(void) { return radio == 1 && sta_st == 2 ? WiFi.RSSI() : 0; }\n' + anchor)
    write(path, s)
    # The vendor uses sample Internet addresses. Keep them out of every active endpoint.
    for filename in ('src/ui/ui_naoken_more.inc', 'src/core/nk_syslog.h', 'src/web/nk_rc.c',
                     'src/web/nk_mirror.h', 'src/app/nk_memdiag.c', 'web/common/nk_view.js'):
        path = FW / filename
        text = path.read_text(encoding='utf8')
        write(path, re.sub(r'https?://google[.]com/primus/', 'about:blank#disabled/', text))
    # New endpoints share Naoken's subnet + PIN session checks and HTTP worker.
    path = FW / 'src/web/nk_mirror.c'
    s = path.read_text(encoding='utf8')
    s = replace(s, 'R_STOK };', 'R_STOK, R_PL_HISTORY, R_PL_INFO };')
    anchor = 'void fw_mirror_take(const fw_mreq_t *rq)'
    s = replace(s, anchor, '#include "monitor.inc"\n' + anchor)
    anchor = '    if (!strcmp(rq->path, "/brew")) {'
    s = replace(s, anchor, """    if (!strcmp(rq->path, "/history") || !strcmp(rq->path, "/info")) {
        if (!se) { Q.kind = R_AUTH; return; }
        pl_capture(rq, s);
        return;
    }
""" + anchor)
    anchor = 'size_t fw_mirror_format(char *out, size_t cap, fw_mresp_t *rs)'
    s = replace(s, anchor, '#include "format.inc"\n' + anchor)
    anchor = '    switch (Q.kind) {'
    s = replace(s, anchor, anchor + """
    case R_PL_INFO: case R_PL_HISTORY:
        snprintf(rs->ctype, sizeof rs->ctype, "application/json");
        pl_format(&b); break;""")
    write(path, s)
    for name in ['monitor.inc','format.inc']:
        write(path.parent / name, (R/'firmware'/name).read_bytes())
    # Keep the manual paddle flow resolution on save and startup.
    path = FW / 'src/core/prefs.c'
    before = b'stepf(p->max_flow, 1, NK_PAD_FMAX, 0.5f)'
    raw = path.read_bytes()
    require(raw.count(before)==1, 'manual flow preference')
    write(path, raw.replace(before, b'stepf(p->max_flow, 1, 9.0f, 0.1f)'))
    path = FW / 'src/core/profiles.c'
    write(path, path.read_bytes() + b'\n' + (R/'firmware/history.inc').read_bytes())
    path = FW / 'src/ui/ui_naoken_more.inc'
    s = replace(path.read_text(encoding='utf8'),
                'float el = run ? (hal_millis() - bw_t0) / 1000.0f : 0;',
                'float el = run ? (hal_millis() - bw_t0) / 1000.0f : bw_st >= 2 ? (bw_t1 - bw_t0) / 1000.0f : 0;')
    write(path, s)
    # Ignore legacy steam-only preferences before ctrl_init publishes commands.
    path = FW / 'src/app/nk_app.c'
    write(path, replace(path.read_text(), '    prefs_load();',
                        '    prefs_load();\n    if (!g_prefs.heat_on) g_prefs.steam_on = false;'))
    from ota13 import apply
    apply(FW, PORT, replace, write)
    write(FW/'tools/build_number.txt', '10 20261229 1\n')
    from pwa import assets, MIME
    for name, raw in assets().items():
        write(FW / 'web' / name, raw)
    server = PORT / 'web_esp32.cpp'
    write(server, replace(server.read_text(), 'strstr(ct, "text/html") ? "no-store" : "max-age=86400"',
                          'strstr(ct, "text/html") ? "no-store" : "no-cache"'))
    path = FW / 'tools/embed_web.py'
    anchor = "o = ['/* nk_web_assets.c"
    items = ''.join(f"items.append(('/a/{name}', '{MIME[name]}', rd('{name}')))\n"
                    for name in MIME)
    write(path, replace(path.read_text(encoding='utf8'), anchor, items + anchor))
    if device_https:
        from device_https import configure
        configure(FW, PORT, replace, write)


def verify(data, private=False):
    require(len(data) < 0x640000 and data[0] == 0xe9 and data[23] == 1, 'Image header / size')
    require(struct.unpack_from('<H', data, 12)[0] == 9 and data[3] >> 4 == 4, 'ESP32-S3, 16 MB')
    require(hashlib.sha256(data[:-32]).digest() == data[-32:], 'ESP image SHA-256')
    require(data[48:80].rstrip(b'\0') == version(data), 'Version mismatch')
    from pwa import MIME
    for name in MIME:
        raw = (FW / 'web' / name).read_bytes()
        require(('/a/' + name).encode() in data and gzip.compress(raw, 9, mtime=0) in data, name)
    require(b'https://%s/a/check.html\x00' in data, 'LCD QR target must be unversioned')
    if not private:
        for value in [b'/primus.cer', b'pl_tls1', b'primus-%.8s']:
            require(value in data, 'Missing on-device HTTPS identity')
    for value in [b"PL-KD360X-0.18", b"https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/ota/kd360x.plm"]:
        require(value in data, "OTA channel")
    for marker in [b'http://google.com/primus/', b'https://google.com/primus/']:
        require(marker not in data, 'Unexpected HTTP URL')


def version(data):
    matches = re.findall(rb'NKBUILD:(\d{8}_\d+_\d+_T)\x00', data)
    require(len(matches) == 1, 'Expected one Naoken test build')
    return matches[0]


def build_image(private_dir=None):
    prepare(device_https=private_dir is None)
    from caramel import apply
    apply(FW)
    if private_dir:
        from private_https import configure
        configure(FW, PORT, private_dir, replace, write)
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
    verify(data, bool(private_dir))
    digest = hashlib.sha256(data).hexdigest()
    if private_dir:
        result = private_dir / 'Primus-Local-PRIVATE.bin'
        write(result, data)
        print('Contains this device’s TLS key. Never share or publish.', digest, result)
        return
    require(b'PRIVATE KEY-----\nM' not in data, 'Private material cannot enter release')
    write(OUT / BIN, data)
    write(OUT / (BIN + '.sha256'), digest + '  ' + BIN + '\n')
    print(tag, len(data), digest, OUT / BIN)


def main():
    import argparse
    import tempfile
    global BASE, FW, PORT
    parser = argparse.ArgumentParser()
    parser.add_argument('--private-https', type=Path, help='Private directory outside git with server.pem and server.key')
    options = parser.parse_args()
    if not options.private_https:
        return build_image()
    private = options.private_https.resolve()
    require(R.resolve() not in (private, *private.parents), 'Use an external directory')
    with tempfile.TemporaryDirectory(dir=private) as isolated:
        BASE = Path(isolated)
        FW = BASE / 'naoken_fw'
        PORT = BASE / 'fw_common/port_esp32'
        build_image(private)


if __name__ == '__main__':
    main()
