#!/bin/bash
# Run with the 0.23 client compiled on release/v0.24 with bash tests/lcd/compat_client.sh 0.23. Never contacts a machine.
set -eu
python tests/ota.py
export PL_IMAGE="$PWD/firmware/v0.24/Primus-Local-v0.24-KD360X-test.bin"
export PL_HEADER_PATH="$PWD/ota/kd360x.plm"
export PL_CURRENT_BUILD=20261229_16_7_T
export PL_EXPECT_VERSION=0.24
export PL_EXPECT_FEED="https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/ota/kd360x.plm"
export PL_EXPECT_URL="https://raw.githubusercontent.com/JaeyeongJang/Primus-Custom/main/firmware/v0.24/Primus-Local-v0.24-KD360X-test.bin"
TEST_APP="${PL_TEST_APP:-$PWD/build/bridge/0.23/host/client}"
mkdir -p build/ota13
cd build/ota13
for sc in ok corrupt digest cut build noack interrupted; do
    PL_SCENARIO=$sc timeout 25 "$TEST_APP" >"$sc.log" 2>&1 || { tail -25 "$sc.log"; exit 1; }
    tail -1 "$sc.log"
done
for x in offer list approve download writing; do
    ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
done
