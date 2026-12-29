"""Build the Primus Local LCD application with signed OTA discovery.
Only modifies disposable source and release directories in build/. Never connects to hardware or publishes.
"""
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
from primus_version import RELEASE, VERSION, BASE_URL, OUTPUT, LEGACY_LIST, channel_name, artifact_name

BASE = R / 'build/diagnostic'
FW = BASE / 'naoken_fw'
PORT = BASE / 'fw_common/port_esp32'
OUT = OUTPUT
BLE = 'esp-arduino-ble-scales-574151e'
BIN = artifact_name(RELEASE)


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
    from primus_web import RETIRED, configure as install_web, local_slots
    with zipfile.ZipFile(naoken) as z:
        native = z.read('naoken_fw/src/web/nk_mirror.c').decode().replace('\r\n', '\n')
        # Retire only known generated files in a reused source tree.
        for name in RETIRED:
            (BASE / name).unlink(missing_ok=True)
        for p in z.namelist():
            if p in RETIRED or p in ('naoken_fw/src/web/nk_mirror.c', 'naoken_fw/src/web/nk_mirror.h',
                                     'naoken_fw/tools/embed_web.py'):
                continue
            if p.endswith('/'):
                continue
            data = z.read(p)
            path = BASE / p
            if path.parent == FW / 'src/core' and path.name in ('profiles.c', 'profiles.h', 'prefs.c', 'prefs.h'):
                data = local_slots(path.name, data)
            write(path, data)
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
    model_header = FW / 'src/core/mk_smart.h'
    write(model_header, replace(model_header.read_text(), '} mk_smart_t;',
          '    unsigned goal_mask; float stop_comp;\n} mk_smart_t;'))
    from linear_profile import install as install_linear_profile
    install_linear_profile(FW, replace, write)
    from smart_drive import controller, header
    for name, adapt in [('ctrl.c', controller), ('ctrl.h', header)]:
        path = FW / 'src/core' / name
        write(path, adapt(path.read_text(encoding='utf8'), replace))
    from response import install as response_control
    for name in ('ctrl.c', 'ctrl.h', 'pressure.c', 'pressure.h'):
        path = FW / 'src/core' / name
        write(path, response_control(name, path.read_text(encoding='utf8'), replace))
    from local09 import apply_local
    apply_local(FW, replace)
    from lcd10 import apply_lcd
    apply_lcd(R, FW)
    from lcd11 import apply_design
    apply_design(R, FW)
    from lcd_interactions import install as interactions
    interactions(FW,replace)
    # Registered BOOKOO scales use ScaleLink, not the generic scale library.
    # 03 0B payload, byte 14 (one-based), after the existing XOR check.
    # https://github.com/BooKooCode/OpenSource/blob/main/bookoo_mini_scale/protocols.md#receiving-weight
    path = PORT / 'ble_scale_direct.cpp'
    anchor = '        float g = ((buf[7] << 16) | (buf[8] << 8) | buf[9]) / 100.0f;'
    write(path, replace(path.read_text(), anchor,
          '        extern volatile int ble_scale_battery;\n'
          '        ble_scale_battery = buf[13] <= 100 ? buf[13] : -1;\n' + anchor))
    path = PORT / 'ble_scale.cpp'
    anchor = '                    set_link(1, dw.kind); s_tare_req = s_dot7_req = false;'
    write(path, replace(path.read_text(), anchor,
          '                    ble_scale_battery = -1;  // New device, before subscribing.\n' + anchor))
    path = PORT / 'hal_esp32.cpp'
    s = path.read_text(encoding='utf8')
    # RSSI is queried by the web worker outside the LCD lock. No scanning or new connection.
    anchor = 'extern "C" const char *hal_wifi_line(void)\n{\n    static char b[200];'
    s = replace(s, anchor, 'extern "C" int pl_wifi_rssi(void) { return radio == 1 && sta_st == 2 ? WiFi.RSSI() : 0; }\n' + anchor)
    write(path, s)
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
    # Continue the published counter even for a build made directly from
    # the prepared project. Isolated PC fixtures have no public feeds.
    if (R/LEGACY_LIST).is_file():
        from cryptography.hazmat.primitives import serialization
        from ota_release import TRUST, build_seed
        public = serialization.load_pem_public_key(TRUST.read_bytes())
        write(FW/'tools/build_number.txt', build_seed(RELEASE, public))
    install_web(FW, PORT, replace, write, device_https, native)
    from local_log import apply as install_local_log
    install_local_log(FW, replace, write)
    from lcd_cleanup import apply as clean_lcd
    clean_lcd(FW, replace, write)
    if device_https:
        from device_https import configure
        configure(FW, PORT, replace, write)


def verify(data, private=False):
    require(len(data) < 0x640000 and data[0] == 0xe9 and data[23] == 1, 'Image header / size')
    require(struct.unpack_from('<H', data, 12)[0] == 9 and data[3] >> 4 == 4, 'ESP32-S3, 16 MB')
    require(hashlib.sha256(data[:-32]).digest() == data[-32:], 'ESP image SHA-256')
    require(data[48:80].rstrip(b'\0') == version(data), 'Version mismatch')
    from pwa import MIME
    from embed_primus import pack_asset
    for name, mime in MIME.items():
        raw = (FW / 'web' / name).read_bytes()
        require(('/a/' + name).encode() in data and pack_asset(raw, mime) in data, name)
    require(b'https://%s/a/check.html\x00' in data, 'LCD QR target must be unversioned')
    if not private:
        for value in [b'/primus.cer', b'pl_tls1', b'primus-%.8s']:
            require(value in data, 'Missing on-device HTTPS identity')
    for value in [f"PL-KD360X-{VERSION}".encode(), (BASE_URL+channel_name(RELEASE)).encode()]:
        require(value in data, "OTA channel")
    for removed in (b'/a/nk.js', b'/a/tablet.css', b'/a/mobile.css', b'/a/icon.png',
                    b'NKView(NK.kind)', b'/stok\x00', b'/reg\x00', b'PrimusLog/', b'PrimusRC/'):
        require(removed not in data, f'Retired asset or endpoint {removed!r}')
    require(b'/session\x00' in data, 'Local session endpoint')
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
