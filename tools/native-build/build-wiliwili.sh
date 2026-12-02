#!/bin/sh
# UTDeck stage 7.2: wiliwili (a video client drawn with the GPU, one of stage 7's test programs) as a native
# Linux ARM64 program for Ubuntu Touch 24.04, from its source, since its own Linux ARM64 builds are
# flatpaks (Ubuntu Touch has no flatpak) and a .deb for an older Ubuntu on the Nintendo Switch.
#
#   tools/native-build/build-wiliwili.sh [gles3|gl3]   -> build/native/wiliwili-linux-arm64-<variant>/
#
# The same choices as wiliwili's own flatpak recipe (.flatpak-manifest.yml): the desktop platform, GLFW
# with Wayland and X11 (wiliwili's video code includes both; on the phone GLFW picks Wayland), EGL,
# the system's curl. The variant is
# the OpenGL flavour: gles3 (OpenGL ES 3, which the phone's own Android driver offers through libhybris,
# and Mesa too) or gl3 (desktop OpenGL 3, which needs Mesa: zink on Turnip). Built against Ubuntu noble's
# arm64 libraries with UBports 24.04-2.x's (utdeck-native-cross), the archives the phone itself uses.
#
# Output: bin/wiliwili, resources/, lib/ with only the libraries the phone does not have (mpv and what
# it needs that Ubuntu Touch leaves out), found from a list of the phone's libraries
# (build/native/phone-libs.txt: tools/native-build/phone-libs.sh), and run.sh, which starts it from its
# folder (wiliwili reads resources/ from the current folder). The program finds lib/ by its RPATH.
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../.." && pwd)
VARIANT=${1:-gles3}
case "$VARIANT" in gles3) GLOPT=-DUSE_GLES3=ON ;; gl3) GLOPT=-DUSE_GL3=ON ;; *) echo "variant: gles3 or gl3" >&2; exit 2 ;; esac
URL=https://github.com/xfangfang/wiliwili.git
TAG=v1.6.0
COMMIT=88e5876bea9502d06f46a8656e3530684d3aaf7d   # v1.6.0, 2026-04-25
SRC=$REPO_DIR/build/native/src/wiliwili
OBJ=$REPO_DIR/build/native/obj/wiliwili-$VARIANT
OUT=$REPO_DIR/build/native/wiliwili-linux-arm64-$VARIANT
LIBS=$REPO_DIR/build/native/phone-libs.txt
IMAGE=utdeck-native-cross

[ -f "$LIBS" ] || { echo "no list of the phone's libraries: run tools/native-build/phone-libs.sh first" >&2; exit 1; }
if [ ! -d "$SRC/.git" ]; then
    mkdir -p "$(dirname "$SRC")"
    git clone -q --depth 1 --branch "$TAG" --recurse-submodules --shallow-submodules "$URL" "$SRC"
fi
[ "$(git -C "$SRC" rev-parse HEAD)" = "$COMMIT" ] || { echo "wiliwili source is not $TAG ($COMMIT)" >&2; exit 1; }
docker image inspect "$IMAGE" > /dev/null 2>&1 || docker build -t "$IMAGE" "$REPO_DIR/tools/native-build"
mkdir -p "$OBJ"
rm -rf "$OUT"; mkdir -p "$OUT/bin" "$OUT/lib"

docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$SRC":/src:ro -v "$OBJ":/obj -v "$OUT":/out \
    -v "$REPO_DIR/tools/native-build":/cfg:ro -v "$LIBS":/phone-libs.txt:ro "$IMAGE" sh -euc '
    cmake -S /src -B /obj -G Ninja -DCMAKE_TOOLCHAIN_FILE=/cfg/cross-aarch64.cmake -DCMAKE_BUILD_TYPE=Release \
        -DPLATFORM_DESKTOP=ON -DGLFW_BUILD_WAYLAND=ON -DGLFW_BUILD_X11=ON -DUSE_SYSTEM_CURL=ON -DUSE_EGL=ON \
        '"$GLOPT"' -DBRLS_UNITY_BUILD=ON -DCMAKE_UNITY_BUILD_BATCH_SIZE=16 \
        -DCMAKE_EXE_LINKER_FLAGS= > /obj/configure.log 2>&1 \
        || { tail -40 /obj/configure.log >&2; exit 1; }
    ninja -C /obj wiliwili > /obj/build.log 2>&1 || { tail -40 /obj/build.log >&2; exit 1; }
    aarch64-linux-gnu-strip --strip-unneeded -o /out/bin/wiliwili /obj/wiliwili
    # Its lib/ folder, set after the link: an -rpath with $ORIGIN in the link flags is expanded to nothing
    # by the shell Ninja runs the link in (the first build had "/../lib").
    patchelf --set-rpath "\$ORIGIN/../lib" /out/bin/wiliwili
    cp -a /src/resources /out/
    # The libraries the program needs, followed through their own needs, that the phone does not have.
    need() { aarch64-linux-gnu-readelf -d "$1" 2>/dev/null | sed -n "s/.*(NEEDED).*\[\(.*\)\]/\1/p"; }
    find_lib() { for d in /usr/lib/aarch64-linux-gnu /lib/aarch64-linux-gnu /usr/aarch64-linux-gnu/lib; do
        [ -e "$d/$1" ] && { echo "$d/$1"; return; }; done; }
    todo=$(need /out/bin/wiliwili) seen=
    while [ -n "$todo" ]; do
        next=
        for so in $todo; do
            case " $seen " in *" $so "*) continue ;; esac
            seen="$seen $so"
            grep -qxF "$so" /phone-libs.txt && continue
            f=$(find_lib "$so")
            [ -n "$f" ] || { echo "missing on both: $so" >&2; continue; }
            cp -L "$f" /out/lib/ && echo "bundled: $so" >> /out/lib/BUNDLED
            next="$next $(need "$f")"
        done
        todo=$next
    done
    for l in /out/lib/*.so*; do [ -f "$l" ] && patchelf --set-rpath "\$ORIGIN" "$l"; done
'
cat > "$OUT/run.sh" <<'EOF'
#!/bin/sh
# wiliwili reads its resources/ from the current folder.
cd "$(dirname "$0")" && exec ./bin/wiliwili "$@"
EOF
chmod 755 "$OUT/run.sh"
echo "built: $OUT ($(du -sh "$OUT" | cut -f1)); bundled: $(wc -l < "$OUT/lib/BUNDLED" 2>/dev/null || echo 0) libraries"
