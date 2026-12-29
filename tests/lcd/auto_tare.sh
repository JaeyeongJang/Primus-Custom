#!/usr/bin/env bash
# Run after tests/lcd/caramel.sh using its existing PC simulator objects.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
unit=auto_tare
define=PL_AUTO_TARE_TEST
. "$P/tests/lcd/controller_host.sh"
cd "$D"
for step in shot smart first second paddle disabled no_scale empty loss timeout; do
    PL_TARE_CASE=$step timeout 10 ./auto_tare
    echo "PASS auto-tare $step"
done
