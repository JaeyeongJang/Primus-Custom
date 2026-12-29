#!/bin/bash
# Run with the 0.21 client compiled by tests/lcd/ota-client.sh. Never contacts a machine.
set -eu
python tests/ota.py
export PL_IMAGE="$PWD/firmware/v0.22/Primus-Local-v0.22-KD360X-test.bin"
export PL_HEADER_PATH="$PWD/ota/kd360x.plm"
TEST_APP="${LCD_OBJECTS:-$PWD/build/ota-client21}/test21"
mkdir -p build/ota13
cd build/ota13
for sc in ok corrupt digest cut build noack interrupted; do
    PL_SCENARIO=$sc timeout 25 "$TEST_APP" >"$sc.log" 2>&1 || { tail -25 "$sc.log"; exit 1; }
    tail -1 "$sc.log"
done
for x in offer list approve download writing; do
    ffmpeg -threads 1 -loglevel error -y -f rawvideo -video_size 480x480 -pix_fmt rgb565le -i "$x" -frames:v 1 "$x.png"
done
