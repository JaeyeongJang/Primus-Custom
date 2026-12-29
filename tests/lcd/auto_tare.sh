#!/usr/bin/env bash
# Run after tests/lcd/caramel.sh using its existing PC simulator objects.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host21}
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
. "$P/tools/host_objects.sh"
primus_host_objects "$D/obj"
for i in "${!sources[@]}"; do
    if [[ ${sources[i]} == src/core/ctrl.c ]]; then unset 'objects[i]'; fi
done
gcc -std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE \
    -DHAL_WEB_MIRROR=1 -DPL_AUTO_TARE_TEST "-D__declspec(x)=" \
    -I src -I src/ui -I ../fw_common/src -I ../fw_common/sim_port -I "$L" -I "$L/include" -I. \
    -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_paddle_at_zero \
    -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp \
    "$P/tests/lcd/host.c" "$P/tests/lcd/auto_tare.c" "${objects[@]}" -lm -o "$D/tare-test"
cd "$D"
for step in shot smart first second paddle disabled no_scale empty loss timeout; do
    PL_TARE_CASE=$step timeout 10 ./tare-test
    echo "PASS auto-tare $step"
done
