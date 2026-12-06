#!/bin/sh
# Build the UTDeck Windows test programs for every architecture, with llvm-mingw.
#   tools/ut-probe/win/build.sh   -> build/win/wtest-{arm64,arm64ec,x86_64,i686}.exe,
#                                    build/win/vktest-{arm64,x86_64}.exe, build/win/d3d11test.exe (x86-64),
#                                    build/win/d3d9test-{i686,x86_64}.exe, build/win/gptest.exe (x86-64),
#                                    build/win/d3d12test.exe, build/win/sndtest.exe (x86-64),
#                                    build/win/setmode.exe (ARM64), build/win/vidtest.exe (i686),
#                                    build/win/syncbench-{arm64,x86_64}.exe,
#                                    build/win/kbmtest.exe, build/win/touchtest.exe (x86-64)
# llvm-mingw (mstorsjo/llvm-mingw 20261104, ucrt, Ubuntu 22.04 x86-64 host) and the Khronos Vulkan
# headers (1.4.335) are downloaded into build/toolchains/ the first time.
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../../.." && pwd)
TC_VER=20261104
TC="$REPO_DIR/build/toolchains/llvm-mingw-$TC_VER-ucrt-ubuntu-22.04-x86_64"
if [ ! -x "$TC/bin/clang" ]; then
    mkdir -p "$REPO_DIR/build/toolchains"
    curl -fsSL -o "$REPO_DIR/build/toolchains/llvm-mingw-$TC_VER.tar.xz" \
        "https://github.com/mstorsjo/llvm-mingw/releases/download/$TC_VER/llvm-mingw-$TC_VER-ucrt-ubuntu-22.04-x86_64.tar.xz"
    tar xf "$REPO_DIR/build/toolchains/llvm-mingw-$TC_VER.tar.xz" -C "$REPO_DIR/build/toolchains"
fi
VKH="$REPO_DIR/build/toolchains/Vulkan-Headers-1.4.335"
if [ ! -f "$VKH/include/vulkan/vulkan.h" ]; then
    curl -fsSL -o "$REPO_DIR/build/toolchains/vulkan-headers-1.4.335.tar.gz" \
        https://github.com/KhronosGroup/Vulkan-Headers/archive/refs/tags/v1.4.335.tar.gz
    tar xzf "$REPO_DIR/build/toolchains/vulkan-headers-1.4.335.tar.gz" -C "$REPO_DIR/build/toolchains"
fi
OUT="$REPO_DIR/build/win"
mkdir -p "$OUT"
for t in aarch64:arm64 arm64ec:arm64ec x86_64:x86_64 i686:i686; do
    cc=${t%%:*}; name=${t##*:}
    "$TC/bin/$cc-w64-mingw32-clang" -O2 -Wall -o "$OUT/wtest-$name.exe" "$REPO_DIR/tools/ut-probe/win/wtest.c"
done
for t in aarch64:arm64 x86_64:x86_64; do
    cc=${t%%:*}; name=${t##*:}
    "$TC/bin/$cc-w64-mingw32-clang" -O2 -Wall -I"$VKH/include" -o "$OUT/vktest-$name.exe" \
        "$REPO_DIR/tools/ut-probe/win/vktest.c"
done
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -o "$OUT/d3d11test.exe" "$REPO_DIR/tools/ut-probe/win/d3d11test.c" \
    -ld3d11 -ldxgi -ld3dcompiler
for t in i686 x86_64; do
    "$TC/bin/$t-w64-mingw32-clang" -O2 -Wall -o "$OUT/d3d9test-$t.exe" "$REPO_DIR/tools/ut-probe/win/d3d9test.c" -ld3d9
done
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -o "$OUT/gptest.exe" "$REPO_DIR/tools/ut-probe/win/gptest.c" -lxinput -lwinmm -ldinput8 -ldxguid -lsetupapi -lhid
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -o "$OUT/d3d12test.exe" "$REPO_DIR/tools/ut-probe/win/d3d12test.c" \
    -ld3d12 -ldxgi -ld3dcompiler
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -o "$OUT/sndtest.exe" "$REPO_DIR/tools/ut-probe/win/sndtest.c" -lwinmm
"$TC/bin/i686-w64-mingw32-clang" -O2 -Wall -o "$OUT/vidtest.exe" "$REPO_DIR/tools/ut-probe/win/vidtest.c" \
    -lstrmiids -lole32
for t in aarch64:arm64 x86_64:x86_64; do
    "$TC/bin/${t%%:*}-w64-mingw32-clang" -O2 -Wall -o "$OUT/syncbench-${t##*:}.exe" "$REPO_DIR/tools/ut-probe/win/syncbench.c"
done
# the input tests (stage 4.10): keyboard and mouse, touch; GUI programs, their events on standard output
# (kbmtest shows its picture through Direct3D 11, so that MangoHud's overlay shows on it)
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -mwindows -o "$OUT/kbmtest.exe" "$REPO_DIR/tools/ut-probe/win/kbmtest.c" \
    -ld3d11 -ldxgi -luuid
"$TC/bin/x86_64-w64-mingw32-clang" -O2 -Wall -mwindows -o "$OUT/touchtest.exe" "$REPO_DIR/tools/ut-probe/win/touchtest.c"
# setmode.exe: native ARM64; installed with UTDeck's Steam compatibility tool (steam-push.sh)
"$TC/bin/aarch64-w64-mingw32-clang" -O2 -Wall -o "$OUT/setmode.exe" "$REPO_DIR/tools/ut-probe/win/setmode.c"
ls -la "$OUT"
