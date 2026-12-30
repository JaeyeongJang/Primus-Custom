#!/usr/bin/env bash
# Uses only host simulator objects from tests/lcd/caramel.sh.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
B=$P/build/response
mkdir -p "$B"
PYTHONPATH=tools python - <<'PY'
from firmware import R, replace
from smart_drive import controller
from zipfile import ZipFile
with ZipFile(R/'vendor/Naoken_src_20261227_194_9.zip') as z:
    raw=z.read('naoken_fw/src/core/ctrl.c').decode().replace('\r\n','\n')
# The current Smart sample collector uses the drive logger's scale encoder.
# Bring only that pure conversion into the old controller fixture.
trace=(R/'firmware/drive_trace.inc').read_text()
encoder=trace[trace.index('static int16_t pl_fixed('):trace.index('static int pl_age(')]
anchor='static void pl_capture_smart('
(R/'build/response/base.c').write_text(replace(controller(raw,replace),anchor,encoder+anchor))
PY
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
. "$P/tools/host_objects.sh"
primus_host_objects "$D/obj"
for i in "${!sources[@]}"; do
    if [[ ${sources[i]} == src/core/ctrl.c ]]; then unset 'objects[i]'; fi
done
flags=(-std=gnu11 -O1 -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DPL_RESPONSE_TEST
    -DHAL_WEB_MIRROR=1 "-D__declspec(x)=" -I src -I src/core -I src/ui -I ../fw_common/src -I ../fw_common/sim_port -I "$L" -I "$L/include" -I.)
gcc "${flags[@]}" -O0 -c "$P/tests/lcd/host.c" -o "$B/host.o"
for kind in before after; do
    file=$PWD/src/core/ctrl.c; extra=()
    if [[ $kind == before ]]; then file=$B/base.c; extra=(-DPL_RESPONSE_BASE); fi
    gcc "${flags[@]}" "${extra[@]}" "-DRESPONSE_SOURCE=\"$file\"" -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_paddle_at_zero \
     -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp "$B/host.o" "$P/tests/lcd/response.c" "${objects[@]}" -lm -o "$B/$kind"
done
cd "$P"
python tests/lcd/response.py
