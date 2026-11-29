#!/bin/sh
# Build Mesa with zink (OpenGL and OpenGL ES on Vulkan), EGL for Wayland, and Turnip, for Ubuntu
# Touch (stage 1.3). Same pinned source and our patches as build-turnip.sh (MESA_BASE below picks
# the base).
#
#   tools/mesa-build/build-zink.sh      -> build/zink/stage/... (an installed Mesa tree) + BUILD-INFO
#
# EGL is built as a glvnd vendor library (libEGL_mesa.so.0), so a program uses it through the
# phone's own libEGL.so.1 when __EGL_VENDOR_LIBRARY_FILENAMES points at our vendor file; nothing on
# the phone changes. Wayland only (Lomiri has no GPU path for X11), no GLX, no GBM, no LLVM.
set -eu

REPO_DIR=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${OUT:-"$REPO_DIR/build/zink"}   # OUT=...: another output folder (a diagnostic build)
SRC="$REPO_DIR/build/mesa-src"
IMAGE=utdeck-mesa-cross
# The Mesa base (stage 6.3): MESA_BASE=26.3.1 (the default since 2026-11-29, checked on the OnePlus
# Ace 5, stone and the Nothing Phone (1)) is upstream's tag with tools/mesa-build/patches-26.3/, whose
# 0000 is Droidian's android_wlegl presenting patch carried over; MESA_BASE=26.2.5 is Droidian's Debian
# Mesa (26.2.5 with that patch) and tools/mesa-build/patches/, the base before.
MESA_BASE=${MESA_BASE:-26.3.1}
UPSTREAM_URL=https://gitlab.freedesktop.org/mesa/mesa.git
case "$MESA_BASE" in
26.2.5) MESA_COMMIT=adb4b85e82; PATCH_DIR=patches; SOURCE_NAME=; EXTRA_CROSS= ;;
26.3.1) MESA_COMMIT=mesa-26.3.1; PATCH_DIR=patches-26.3; SOURCE_NAME="$UPSTREAM_URL (tag mesa-26.3.1)"
        EXTRA_CROSS="--cross-file /cfg/cross-aarch64-wlp150.ini" ;;
*) echo "MESA_BASE must be 26.2.5 or 26.3.1, not $MESA_BASE" >&2; exit 1 ;;
esac

[ -d "$SRC/.git" ] || { echo "run build-turnip.sh once first (it clones $SRC)" >&2; exit 1; }
if ! git -C "$SRC" rev-parse --quiet --verify "$MESA_COMMIT^{commit}" > /dev/null; then
    git -C "$SRC" fetch --quiet --no-tags "$UPSTREAM_URL" "refs/tags/$MESA_COMMIT:refs/tags/$MESA_COMMIT"
fi
PATCHES=${PATCHES-$(ls "$REPO_DIR"/tools/mesa-build/$PATCH_DIR/*.patch 2>/dev/null || true)}
git -C "$SRC" checkout --quiet --force --detach "$MESA_COMMIT"
git -C "$SRC" clean -fdq
for p in $PATCHES; do git -C "$SRC" apply "$(cd "$(dirname "$p")" && pwd)/$(basename "$p")"; done

mkdir -p "$OUT"
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -t "$IMAGE" "$REPO_DIR/tools/mesa-build"
docker run --rm -u "$(id -u):$(id -g)" -e EXTRA_CROSS="$EXTRA_CROSS" \
    -v "$SRC":/mesa:ro -v "$OUT":/out -v "$REPO_DIR/tools/mesa-build":/cfg:ro \
    "$IMAGE" sh -euc '
        meson setup /out/build /mesa --cross-file /cfg/cross-aarch64.ini $EXTRA_CROSS --wipe --wrap-mode=nofallback \
            --prefix=/usr --libdir=lib/aarch64-linux-gnu --buildtype release -Db_ndebug=true \
            -Dvulkan-drivers=freedreno -Dfreedreno-kmds=kgsl -Dgallium-drivers=zink \
            -Dplatforms=wayland -Degl=enabled -Dglvnd=enabled -Dopengl=true -Dgles1=disabled -Dgles2=enabled \
            -Dglx=disabled -Dgbm=disabled -Dllvm=disabled -Dvulkan-layers= -Dtools= -Dvideo-codecs= \
            -Dxmlconfig=disabled \
            > /out/meson-setup.log 2>&1 || { tail -40 /out/meson-setup.log; exit 1; }
        ninja -C /out/build > /out/ninja.log 2>&1 || { tail -40 /out/ninja.log; exit 1; }
        rm -rf /out/stage
        DESTDIR=/out/stage meson install -C /out/build --no-rebuild > /out/install.log 2>&1 \
            || { tail -20 /out/install.log; exit 1; }
        find /out/stage -type f -name "*.so*" -exec aarch64-linux-gnu-strip --strip-unneeded {} \;
    '

{
    echo "source: ${SOURCE_NAME:-$(git -C "$SRC" remote get-url origin)}"
    echo "commit: $(git -C "$SRC" rev-parse HEAD) ($(git -C "$SRC" log -1 --format=%s))"
    echo "mesa version: $(cat "$SRC/VERSION")"
    echo "extra patches: $(for p in $PATCHES; do printf "%s " "$(basename "$p")"; done)"
    echo "built: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    (cd "$OUT/stage" && find . -name "*.so*" -type f -exec sha256sum {} \;)
} > "$OUT/BUILD-INFO"
cat "$OUT/BUILD-INFO"
