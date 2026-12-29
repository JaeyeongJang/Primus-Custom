#!/usr/bin/env bash
# Prepare only the PC/LVGL client. Never call PlatformIO, flash or publish.
set -euo pipefail
ROOT=$PWD
VERSION=$1
P=$ROOT/build/bridge/$VERSION
D=$P/host
export P D
mkdir -p "$D"
if [[ $VERSION == 0.23 ]]; then
    # Use the actual 0.23 read path, not a renamed build of the new parser.
    git archive a1af73ed283309ee519414f06d0391268ede68d8 tools simulator firmware fonts vendor web pwa tests/lcd |
        tar xf - -C "$P" --exclude='firmware/v*'
    cp tests/lcd/{ota.inc,compat_store.inc} "$P/tests/lcd"
    python - "$P/tests/lcd/host.c" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
src=p.read_text().replace('#include "ota.inc"', '#include "ota.inc"\n#include "compat_store.inc"')
src=src.replace(' fw_dll_start(&host);',''' if(getenv("PL_RESTORE"))restore_sample_store();
 fw_dll_start(&host);
 if(getenv("PL_SAVE")){check_sample_store();return 0;}''')
p.write_text(src)
PY
else
    python - "$P" "$VERSION" <<'PY'
from pathlib import Path
import re,shutil,sys
dest=Path(sys.argv[1])
major,minor=sys.argv[2].split('.')
for name in ('tools','tests/lcd','simulator','firmware','fonts','vendor','web','pwa'):
    shutil.copytree(name,dest/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns('v[0-9]*.*','*.bin','__pycache__'))
p=dest/'firmware/ota/channel.h'
s=p.read_text()
for k,v in [('MAJOR',major),('MINOR',minor)]:
    s,n=re.subn('^#define PL_'+k+' [0-9]+$', '#define PL_'+k+' '+v,s,flags=re.M)
    assert n==1
p.write_text(s)
PY
fi
cd "$P"
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware,caramel;firmware.prepare();caramel.apply(firmware.FW)'
cd build/diagnostic/naoken_fw
python tools/embed_web.py
grep -Fq "LOCAL $VERSION" web/primus.html
grep -Fq "LOCAL $VERSION" web/check.html
L="$ROOT/build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl"
. "$ROOT/tools/host_objects.sh"
primus_host_gcc -DPL_PREVIOUS_OTA -DPL_COMPAT_TEST -Wl,--wrap=ctrl_smart_result -o "$D/client"
