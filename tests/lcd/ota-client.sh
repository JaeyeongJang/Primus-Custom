#!/bin/bash
# Use the 0.22 client with the current host-side OTA assertions.
# Keep all firmware objects from 0.22 together. Only LVGL headers/sources are shared.
set -euo pipefail
P=$PWD
export D=$P/build/ota-client22
mkdir -p "$D"
git archive 1c34711c3219722a0326bc66be9f2655a22e82b7 tools simulator firmware fonts vendor web pwa tests/lcd | tar xf - -C "$D"
# Keep the old client's screen handlers and fixtures together. Only the
# expected offer and the mocked transport refer to the new release.
cp tests/lcd/ota.inc "$D/tests/lcd/ota.inc"
cd "$D"
PYTHONPATH=tools:${PYTHONPATH:-} python -c 'import firmware,caramel;firmware.prepare();caramel.apply(firmware.FW)'
cd build/diagnostic/naoken_fw
python tools/embed_web.py
L="$P/build/diagnostic/naoken_fw/.pio/libdeps/naoken/lvgl"
. "$P/tools/host_objects.sh"
(P="$D"; primus_host_gcc -DPL_PREVIOUS_OTA -o "$D/test22")
cd "$P"
LCD_OBJECTS="$D" bash tests/lcd/ota.sh
