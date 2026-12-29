#!/bin/bash
set -euo pipefail
P=$PWD
PYTHONPATH=tools python -c 'import firmware; firmware.prepare()'
export D=${LCD_OBJECTS:-$P/build/host11}
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
if [[ ! -d $L/src ]]; then
    echo "LVGL 9.6.0 required in $PWD/$L" >&2
    exit 1
fi
. "$P/tools/host_objects.sh"
primus_host_gcc -o "$D/test11"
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
