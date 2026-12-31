#!/bin/bash
# Run after tests/lcd/caramel.sh (PC objects only). Keep the same planner and
# plant for both runs. Only the Smart driver changes from release 0.31.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
B=$P/build/smart32
mkdir -p "$B"
git show 4579e02:firmware/smart_drive.inc >"$B/driver031.inc"
python - <<'PY'
from pathlib import Path
src=Path('build/diagnostic/naoken_fw/src/core/ctrl.c').read_text()
driver=Path('firmware/smart_drive.inc').read_text()
assert src.count(driver)==1, "refresh the generated PC controller first"
folder=Path('build/smart32')
(folder/'before.c').write_text(src.replace(driver,(folder/'driver031.inc').read_text()))
PY
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
. "$P/tools/host_objects.sh"
primus_host_objects "$D/obj"
for i in "${!sources[@]}"; do
    if [[ ${sources[i]} == src/core/ctrl.c ]]; then unset 'objects[i]'; fi
done
flags=(-std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DPL_RESPONSE_TEST
    -DHAL_WEB_MIRROR=1 "-D__declspec(x)=" -I src -I src/core -I src/ui -I ../fw_common/src -I ../fw_common/sim_port -I "$L" -I "$L/include" -I.)
gcc "${flags[@]}" -c "$P/tests/lcd/host.c" -o "$B/host.o"
for kind in before after; do
    file=$PWD/src/core/ctrl.c
    if [[ $kind == before ]]; then file=$B/before.c; fi
    gcc "${flags[@]}" "-DSMART_SOURCE=\"$file\"" -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_paddle_at_zero \
     -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp "$B/host.o" "$P/tests/lcd/smart_capture.c" "${objects[@]}" -lm -o "$B/$kind"
done
cd "$P"
python tests/lcd/smart_capture.py "$@"
