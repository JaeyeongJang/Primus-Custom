#!/bin/bash
# Use the 0.20 client with the current host-side OTA assertions.
# Keep all firmware objects from 0.20 together. Only LVGL headers/sources are shared.
set -euo pipefail
P=$PWD
export D=$P/build/ota-client20
mkdir -p "$D"
git archive b2b7e1dc536ebae551c4f20ad1af9e572dd9bcff tools simulator firmware fonts vendor web pwa | tar xf - -C "$D"
cd "$D"
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware,caramel;firmware.prepare();caramel.apply(firmware.FW)'
cd build/diagnostic/naoken_fw
python tools/embed_web.py
L="$P/build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl"
. "$P/tools/host_objects.sh"
primus_host_gcc -DPL_PREVIOUS_OTA -o "$D/test20"
cd "$P"
LCD_OBJECTS="$D" bash tests/lcd/ota.sh
