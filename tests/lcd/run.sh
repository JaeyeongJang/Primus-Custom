#!/bin/bash
set -eu
P=$PWD
export D=${LCD_OBJECTS:-$P/build/host10}
mkdir -p "$D/obj"
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
export flags="-std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I."
find $L/src src ../fw_common/src/link ../fw_common/sim_port sim -name '*.c' ! -name 'ui_naoken.c' |xargs -P5 -n1 bash -c 'gcc $flags "-D__declspec(x)=" -c "$0" -o $D/obj/${0//\//_}.o'
gcc -std=gnu11 -O0 -g -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I. -I src/ui -rdynamic -no-pie -Wl,--wrap=ctrl_paddle_cmd -Wl,--wrap=ctrl_paddle_at_zero $P/tests/lcd/host.c $(find $D/obj -name '*.o') -o $D/test10 -lm
mkdir -p "$D/frames"
cd "$D/frames"
timeout 30 "$D/test10"
for x in home test flow profile sensors brew cards editor smart clock pouring;do
    ffmpeg -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
done
