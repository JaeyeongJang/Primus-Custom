#!/bin/bash
# Use the 0.18 client with the current host-side OTA assertions.
# Run tests/lcd/caramel.sh first for the common LVGL and controller objects.
set -euo pipefail
P=$PWD
export D=$P/build/ota-client18
mkdir -p "$D"
git archive ce6312c6bfb5152a8ec2d9168fb9a1458a78f29f tools simulator firmware fonts vendor web pwa | tar xf - -C "$D"
cd "$D"
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware,caramel;firmware.prepare();caramel.apply(firmware.FW)'
cd build/diagnostic/naoken_fw
L="$P/build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl"
gcc -std=gnu11 -O0 -g -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 \
    -I src -I ../fw_common/src -I ../fw_common/sim_port -I "$L" -I "$L/include" -I. -I src/ui \
    -rdynamic -no-pie -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd \
    -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp -Wl,--wrap=ctrl_paddle_at_zero \
    "$P/tests/lcd/host.c" $(find "$P/build/host19/obj" -name '*.o') -o "$D/test18" -lm
cd "$P"
LCD_OBJECTS="$D" bash tests/lcd/ota.sh
