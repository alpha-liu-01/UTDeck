#!/bin/sh
# UTDeck stage 3.1: put the runtime's DXVK and VKD3D-Proton into a Wine prefix, as winetricks does:
# the 64-bit builds into system32 (DXVK's ARM64EC or ARM64X build, VKD3D-Proton's ARM64X build: x86-64
# games load them as native ARM64 code), the 32-bit ones into syswow64. Wine keeps using its own copies
# unless a program is run with WINEDLLOVERRIDES naming them native, for example
#   WINEDLLOVERRIDES="d3d11,dxgi,d3d10core,d3d9,d3d8=n;d3d12,d3d12core=n"
#
#   . /home/phablet/utdeck-probe/wine/env.sh; prefix-dlls.sh      (uses $WINEPREFIX and the wine in PATH)
#   prefix-dlls.sh --dxvk-if-changed    only DXVK, and only if the prefix has another DXVK than the one
#                                       chosen now (game-run.sh, before every game)
#   prefix-dlls.sh --choice             print the DXVK chosen now (2.7.1 or 3.2) and why
#
# Which DXVK (stage 6.3): a runtime with lib/dxvk3 has DXVK 3.2 as well as 2.7.1 (lib/dxvk). DXVK 3 needs
# 8-bit and 16-bit storage buffers, which Turnip gives only from the Adreno 7xx generation on (Mesa's
# freedreno_devices.py: storage_8bit in a7xx_base only). UTDECK_DXVK (a game's utdeck-env, or the
# defaults) is 3, 2 or auto (the default): auto takes 3.2 where KGSL names an Adreno of generation 7 or
# later (/sys/class/kgsl/kgsl-3d0/gpu_model, for example "Adreno750v2"), and 2.7.1 otherwise, also
# where the GPU cannot be read. The DXVK in a prefix is recorded in $WINEPREFIX/utdeck-dxvk.
set -eu
RT=$(cd "$(dirname "$(command -v wine)")/.." && pwd)
S=$WINEPREFIX/drive_c/windows/system32
W=$WINEPREFIX/drive_c/windows/syswow64
MARK=$WINEPREFIX/utdeck-dxvk

# The Adreno generation (6, 7, ...) from KGSL's model name, or nothing.
adreno_gen() {
    m=$(cat /sys/class/kgsl/kgsl-3d0/gpu_model 2>/dev/null) || return 0
    m=${m#*[Aa]dreno}; m=${m# }
    case "$m" in [0-9]*) printf '%s' "${m%"${m#?}"}" ;; esac
}
# Prints "VERSION REASON": the DXVK to use now.
choice() {
    want=${UTDECK_DXVK:-auto}
    if [ ! -d "$RT/lib/dxvk3" ]; then
        echo "2.7.1 (this runtime has no DXVK 3)"; return
    fi
    case "$want" in
    3) echo "3.2 (UTDECK_DXVK=3)" ;;
    2) echo "2.7.1 (UTDECK_DXVK=2)" ;;
    *) g=$(adreno_gen)
       if [ -n "$g" ] && [ "$g" -ge 7 ]; then echo "3.2 (auto: $(cat /sys/class/kgsl/kgsl-3d0/gpu_model))"
       elif [ -n "$g" ]; then echo "2.7.1 (auto: $(cat /sys/class/kgsl/kgsl-3d0/gpu_model))"
       else echo "2.7.1 (auto: the GPU's model not readable)"; fi ;;
    esac
}
copy_dxvk() {
    case "$1" in
    3.2) cp "$RT"/lib/dxvk3/arm64x/*.dll "$S/"; cp "$RT"/lib/dxvk3/x32/*.dll "$W/" ;;
    *)   cp "$RT"/lib/dxvk/arm64ec/*.dll "$S/"; cp "$RT"/lib/dxvk/x32/*.dll "$W/" ;;
    esac
    echo "$1 $(head -1 "$RT/BUILD-INFO" 2>/dev/null)" > "$MARK"
}

[ -d "$S" ] && [ -d "$W" ] || { echo "no prefix at $WINEPREFIX (run wineboot first)" >&2; exit 1; }
[ -d "$RT/lib/dxvk" ] || { echo "$RT has no lib/dxvk: not a UTDeck runtime" >&2; exit 1; }
c=$(choice); v=${c%% *}
case "${1:-}" in
--choice)
    echo "$c" ;;
--dxvk-if-changed)
    # The same version from the same runtime: nothing to do (the files are already there).
    if [ "$(cat "$MARK" 2>/dev/null)" != "$v $(head -1 "$RT/BUILD-INFO" 2>/dev/null)" ]; then
        copy_dxvk "$v"
        echo "DXVK $c put into $WINEPREFIX"
    fi ;;
*)
    copy_dxvk "$v"
    cp "$RT"/lib/vkd3d-proton/arm64x/*.dll "$S/"
    cp "$RT"/lib/vkd3d-proton/x86/*.dll "$W/"
    echo "DXVK $c and VKD3D-Proton from $RT copied into $WINEPREFIX"
    grep -E "^(dxvk3?|vkd3d-proton):" "$RT/BUILD-INFO" || true ;;
esac
