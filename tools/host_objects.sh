# Source this from the prepared naoken_fw directory. Derive both compilation
# and linking from the same list, so removed sources can't return via stale .o.
primus_host_objects() {
    local src dir="$1"
    sources=()
    objects=()
    while IFS= read -r -d '' src; do
        sources+=("$src")
        objects+=("$dir/${src//\//_}.o")
    done < <(find "$L/src" src ../fw_common/src/link ../fw_common/sim_port sim \
                -name '*.c' ! -name 'ui_naoken.c' -print0)
}

primus_host_gcc() {
    export flags="-std=gnu11 -O0 -g -ffunction-sections -fdata-sections -w -DFW_SIM_DLL=1 -DLV_CONF_INCLUDE_SIMPLE -DHAL_WEB_MIRROR=1 -I src -I ../fw_common/src -I ../fw_common/sim_port -I $L -I $L/include -I."
    mkdir -p "$D/obj"
    primus_host_objects "$D/obj"
    printf '%s\0' "${sources[@]}" | xargs -0 -P5 -n1 bash -c \
        'gcc $flags "-D__declspec(x)=" -c "$0" -o "$D/obj/${0//\//_}.o"'
    gcc "$@" $flags -I src/ui -rdynamic -no-pie \
        -Wl,--wrap=ctrl_update_ack -Wl,--wrap=ctrl_paddle_cmd \
        -Wl,--wrap=ctrl_flow_disp_hist -Wl,--wrap=ctrl_flow_disp -Wl,--wrap=ctrl_paddle_at_zero \
        "$P/tests/lcd/host.c" "${objects[@]}" -lm
}
