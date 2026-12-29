#!/usr/bin/env bash
# Reuse the PC objects from tests/lcd/caramel.sh.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
unit=steam_time
define=PL_STEAM_TEST
. "$P/tests/lcd/controller_host.sh"
cd "$D"
PL_WEB=1 timeout 10 ./steam_time
for page in home shot brew; do
    ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "wand-$page" -frames:v 1 "wand-$page.png"
done
