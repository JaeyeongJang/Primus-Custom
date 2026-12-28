#!/bin/bash
set -eu
P=$PWD
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware; firmware.prepare();import caramel;caramel.apply(firmware.FW)'
export D=${LCD_OBJECTS:-$P/build/host20}
mkdir -p "$D/obj"
cd build/diagnostic/naoken_fw
python tools/embed_web.py
L=.pio/libdeps/naoken/lvgl
if [[ ! -d $L/src ]]; then
    echo "LVGL 9.6.0 required in $PWD/$L" >&2
    exit 1
fi
export flags="-std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I."
find $L/src src ../fw_common/src/link ../fw_common/sim_port sim -name '*.c' ! -name 'ui_naoken.c' |xargs -P5 -n1 bash -c 'gcc $flags "-D__declspec(x)=" -c "$0" -o $D/obj/${0//\//_}.o'
gcc -DPL_CARAMEL_TEST -std=gnu11 -O0 -g -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I. -I src/ui -rdynamic -no-pie -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp -Wl,--wrap=ctrl_paddle_at_zero $P/tests/lcd/host.c $(find $D/obj -name '*.o') -o $D/test20 -lm
mkdir -p "$D/caramel"
cd "$D/caramel"
for config in 00 01 10 11; do
    PL_BOOT="$config" timeout 15 "$D/test20"
done
timeout 45 "$D/test20"
for x in home menu steam brew preset profile edit amount ramp themes mirror single temperature manage edit1 layout smart clock keyboard water shot pouring preinfusion schedule schedule-edit system idle maintenance alarm coffee steam-clean drain backflush steam-run paused finished stopped backflush-run idle-clock idle-dark flush-number water-3 idle-3 clean-3 pi-3 weight-grid brightness-grid flush-grid hot-grid flow-grid; do
    ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
done
