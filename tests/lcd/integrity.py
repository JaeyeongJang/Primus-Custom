"""Verify native control, mainboard protocol, and brewing stop paths against the vendor ZIP."""
import sys
from pathlib import Path
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'tools'))
from ota13 import update_core
from firmware import replace
build = root/'build/diagnostic'
with ZipFile(root/'vendor/Naoken_src_20261227_194_9.zip') as vendor:
    checked = []
    for name in vendor.namelist():
        if not name.startswith(('naoken_fw/src/core/', 'fw_common/src/link/')):
            continue
        if not name.endswith(('.c', '.h')) or name.endswith(('/nk_build.h', '/nk_syslog.h')):
            continue
        expected = vendor.read(name)
        if name.endswith('/nk_update.c'):
            expected = update_core(expected.decode().replace('\r\n','\n'),replace).encode()
        if name.endswith('/prefs.c'):
            expected = expected.replace(b'stepf(p->max_flow, 1, NK_PAD_FMAX, 0.5f)',
                                        b'stepf(p->max_flow, 1, 9.0f, 0.1f)')
        if name.endswith('/profiles.c'):
            expected += b'\n' + (root/'firmware/history.inc').read_bytes()
        assert expected == (build/name).read_bytes(), name
        checked.append(Path(name).name)
    assert 'ctrl.c' in checked and 'profiles.c' in checked and 'proto.c' in checked
    path = 'naoken_fw/src/ui/ui_naoken_more.inc'
    source = vendor.read(path).decode().replace('\r\n', '\n')
    part = source[source.index('#define BW_STOP_HOLD_MS'):source.index('static float bw_left(int i)')]
    assert part in (build/path).read_text()
print(f'PASS {len(checked)} core/link files including the history reader, native brewing stop handlers')
