#!/usr/bin/env bash
# Run after tests/lcd/caramel.sh, against the same prepared PC objects.
set -euo pipefail
P=$PWD
D=${LCD_OBJECTS:-$P/build/host23}
unit=linear_profile
define=PL_LINEAR_TEST
. "$P/tests/lcd/controller_host.sh"
cd "$D"
timeout 15 ./linear_profile
