#!/bin/bash
set -eu
P=$PWD
PYTHONPATH=tools python -c 'import firmware; firmware.prepare()'
export D=${LCD_OBJECTS:-$P/build/host11}
mkdir -p "$D/obj"
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
if [[ ! -d $L/src ]]; then
    echo "LVGL 9.6.0 required in $PWD/$L" >&2
    exit 1
fi
export flags="-std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I."
find $L/src src ../fw_common/src/link ../fw_common/sim_port sim -name '*.c' ! -name 'ui_naoken.c' |xargs -P5 -n1 bash -c 'gcc $flags "-D__declspec(x)=" -c "$0" -o $D/obj/${0//\//_}.o'
gcc -std=gnu11 -O0 -g -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I. -I src/ui -rdynamic -no-pie -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp -Wl,--wrap=ctrl_paddle_at_zero $P/tests/lcd/host.c $(find $D/obj -name '*.o') -o $D/test11 -lm
for state in 00 01 10 11; do
    PL_BOOT=$state timeout 30 "$D/test11"
done
mkdir -p "$D/frames" "$D/catalog"
(cd "$D/frames"; timeout 30 "$D/test11"; PL_QR=1 timeout 30 "$D/test11")
cd "$D/catalog"
CATALOG=1 timeout 30 "$D/test11"
for x in *; do
    if [[ -f "$x" && $x != *.* ]]; then
        ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
    fi
done
cd "$P"
python tests/lcd/gallery.py "$D/catalog" firmware/design/Primus-LCD.html
python tests/lcd/integrity.py
python tests/lcd/check_gallery.py
