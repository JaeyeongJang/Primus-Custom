#!/bin/bash
# Run after tests/lcd/caramel.sh with the same LCD_OBJECTS directory.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
. "$P/tools/host_objects.sh"
primus_host_objects "$D/obj"
gcc -DPL_CARAMEL_TEST -DPL_PERF_TEST -std=gnu11 -O2 -ffunction-sections -fdata-sections -w \
 -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src \
 -I ../fw_common/sim_port -I "$L" -I "$L/include" -I. "-D__declspec(x)=" -I src/ui -rdynamic -no-pie \
 -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_flow_disp_hist \
 -Wl,--wrap=ctrl_steam_display_s -Wl,--wrap=ctrl_steam_running \
 -Wl,--wrap=ctrl_flow_disp -Wl,--wrap=ctrl_paddle_at_zero -Wl,--wrap=lv_obj_invalidate_area \
 "$P/tests/lcd/host.c" "${objects[@]}" -lm -o "$D/performance"
cd "$D"
./performance
