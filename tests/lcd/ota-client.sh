#!/bin/bash
# Reuse the actual 0.23 PC client from the upgrade compatibility tests.
set -euo pipefail
bash tests/lcd/compat_client.sh 0.23
bash tests/lcd/ota.sh
