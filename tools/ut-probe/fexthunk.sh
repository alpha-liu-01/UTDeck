#!/bin/sh
# Test (stage 7.5, L13): run an x86-64 program of the x86 system under Steam's FEX, as a Linux game's
# driver runs today (emulated x86-64 Mesa) or with FEX's GL thunk (the program's libGL calls handed to
# UTDeck's ARM64 Mesa: zink's GLX and Turnip from the installed runtime, through the phone's glvnd libGL).
#   fexthunk.sh off|gl|vk|glvk PROGRAM [ARGS...]
# gl: the GL (GLX) thunk; vk: the Vulkan thunk (the program's Vulkan calls to the runtime's ARM64 loader
# and Turnip); glvk: both.
# PROGRAM: a name in the x86 system's /usr/bin, or a full path. XLIB (optional): folders put first on the
# library path in both modes (a game's own libraries).
set -eu
mode=$1; shift
F=/home/phablet/.local/share/Steam/steamapps/common/FEX-Emu
R=/home/phablet/utdeck-probe/fex-rootfs/Ubuntu_24_04
G=$(readlink -f /home/phablet/utdeck-probe/wine/runtime)/lib/gpu
# FEX_PORTABLE: FEX finds its data (ThunksDB.json) next to its binary, as Steam's tool runs it
export XDG_RUNTIME_DIR=/run/user/32011 DISPLAY=${DISPLAY:-:0} FEX_ROOTFS=$R FEX_PORTABLE=1
unset WAYLAND_DISPLAY LD_PRELOAD VK_DRIVER_FILES VK_ICD_FILENAMES MESA_LOADER_DRIVER_OVERRIDE LD_LIBRARY_PATH
[ -n "${XLIB:-}" ] && export LD_LIBRARY_PATH=$XLIB
case "$mode" in
gl) db='"GL": 1' ;;
vk) db='"Vulkan": 1' ;;
glvk) db='"GL": 1, "Vulkan": 1' ;;
off) db= ;;
*) echo "mode: off, gl, vk or glvk" >&2; exit 1 ;;
esac
if [ -n "$db" ]; then
    echo "{\"ThunksDB\": {$db}}" > /tmp/fex-thunks-$mode.json
    export FEX_THUNKHOSTLIBS=$F/usr/lib/aarch64-linux-gnu/fex-emu/HostThunks
    export FEX_THUNKGUESTLIBS=$F/usr/share/fex-emu/GuestThunks
    export FEX_THUNKCONFIG=/tmp/fex-thunks-$mode.json
    # the host side (ARM64): zink's GLX first, the Vulkan loader and Turnip of the runtime
    # /usr/lib/x86_64-linux-gnu first: FEX overlays a thunked library only when it is opened by the path
    # in its ThunksDB (@PREFIX_LIB@), and the x86 system's ld.so.cache names /lib/x86_64-linux-gnu
    export LD_LIBRARY_PATH=${XLIB:+$XLIB:}/usr/lib/x86_64-linux-gnu:$G/glx:$G/gl:$G/loader VK_DRIVER_FILES=$G/vulkan/icd.json
    export MESA_LOADER_DRIVER_OVERRIDE=zink __GLX_VENDOR_LIBRARY_NAME=mesa
fi
p=$1; shift; case "$p" in /*) ;; *) p=$R/usr/bin/$p ;; esac
exec "$F/usr/bin/FEX" "$p" "$@"
