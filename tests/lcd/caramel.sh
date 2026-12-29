#!/bin/bash
set -euo pipefail
P=$PWD
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware; firmware.prepare();import caramel;caramel.apply(firmware.FW)'
export D=${LCD_OBJECTS:-$P/build/host23}
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
if [[ ! -d $L/src ]]; then
    echo "LVGL 9.6.0 required in $PWD/$L" >&2
    exit 1
fi
. "$P/tools/host_objects.sh"
primus_host_gcc -DPL_CARAMEL_TEST -o "$D/test23"
mkdir -p "$D/caramel"
cd "$D/caramel"
for config in 00 01 10 11; do
    PL_BOOT="$config" timeout 15 "$D/test23"
done
PL_WEB=1 timeout 15 "$D/test23"
timeout 45 "$D/test23"
for x in startup-a startup-b startup-c startup-selection heat-start heat-both heat-steam home menu steam purge brew preset profile edit amount ramp themes mirror single temperature manage edit1 layout smart smart-time smart-time-off smart-weight smart-weight-off smart-time-only smart-weight-only smart-manual smart-confirm clock keyboard water shot pouring preinfusion schedule schedule-edit system idle maintenance alarm coffee steam-clean drain backflush steam-run paused finished stopped backflush-run idle-clock idle-dark flush-number water-3 idle-3 clean-3 pi-3 weight-grid brightness-grid flush-grid hot-grid flow-grid; do
    ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
done
