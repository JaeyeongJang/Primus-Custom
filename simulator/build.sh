#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export R=$PWD O=$PWD/build/simobj
export CC=${WASI_SDK_PATH:-$R/build/wasi}/bin/clang
mkdir -p "$O"
cd build/diagnostic/naoken_fw
L=.pio/libdeps/naoken/lvgl
export opts="-std=gnu11 -Oz -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -Isrc -Isrc/ui -I../fw_common/src -I../fw_common/sim_port -I$L -I$L/include -I. -ffunction-sections -fdata-sections"
if [[ ${1:-} != fast ]]; then
 find $L/src src ../fw_common/src/link ../fw_common/sim_port sim -name '*.c' ! -name 'ui_naoken.c' |xargs -P4 -n1 bash -c '"$CC" $opts "-D__declspec(x)=" -c "$0" -o "$O/${0//\//_}.o"'
fi
shopt -s dotglob
python "$R/simulator/ports.py" "$O"
"$CC" $opts -Isrc/core -c "$O/sim_smart.c" -o "$O/src_core_mk_smart.c.o"
"$CC" $opts -Isrc/core -c "$R/simulator/idle.c" -o "$O/src_core_ctrl.c.o"
"$CC" -I"$O" $opts -mexec-model=reactor -Wl,-z,stack-size=2097152 -Wl,--strip-all -Wl,--gc-sections "$R/simulator/host.c" "$O"/*.o -o "$R/build/simulator.wasm"
cd "$R"
python simulator/pack.py
