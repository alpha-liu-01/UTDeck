#!/bin/sh
# UTDeck stage 7.3: the x86 system that x86-64 Linux programs run on through FEX (FEX's "root
# filesystem": a folder with the x86 Linux libraries such programs expect; FEX sends the program's file
# opens there first), with UTDeck's Mesa for x86-64 in place of the one it ships, so that an emulated
# program drives the phone's GPU (Turnip over KGSL) and shows its pictures on Lomiri (the android_wlegl
# presenting patch).
#
#   tools/fex-rootfs/build-x86-system.sh   -> build/fex-rootfs/utdeck-x86-system-<date>.tar.zst
#
# Needs: TARGET=x86_64 tools/mesa-build/build-zink.sh first (build/zink-x86_64/stage), unsquashfs, and
# Python's xxhash (FEX publishes XXH3-64 hashes; a throwaway environment under build/fex-rootfs is made
# for it if the PC has none).
#
# The base is FEX's own Ubuntu 24.04 image (rootfs.fex-emu.gg, the phone's Ubuntu version), checked
# against the hash in FEX's list. Its graphics_provider.json stays, so the same folder serves Steam's
# FEX tool as a graphics provider (STEAM_COMPAT_GRAPHICS_PROVIDER) for Steam's Linux games.
#
# Graphics changes, x86-64 only (the i386 side keeps the image's Mesa until 32-bit Linux programs are
# taken up):
#   - Turnip, EGL and zink from build/zink-x86_64 replace the image's (Mesa 26.1.6 from the kisak PPA,
#     built for desktop Linux GPUs, without the presenting patch Lomiri needs);
#   - the other Vulkan drivers (Intel, AMD, Nouveau, Apple, software ones) go, so the Vulkan loader
#     finds only Turnip, and a failure shows instead of a silent software fallback;
#   - the image's old Gallium library and DRI drivers (x86-64) go: they are the old Mesa's.
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../.." && pwd)
NAME=Ubuntu_24_04
URL=https://rootfs.fex-emu.gg/Ubuntu_24_04/2026-08-11/Ubuntu_24_04.sqsh
XXH3=3517e0e5ea25a473
OUT=$REPO_DIR/build/fex-rootfs
MESA=$REPO_DIR/build/zink-x86_64
TREE=$OUT/$NAME
L64=usr/lib/x86_64-linux-gnu
L32=usr/lib/i386-linux-gnu

[ -f "$MESA/stage/$L64/libvulkan_freedreno.so" ] \
    || { echo "no x86-64 Mesa: run TARGET=x86_64 tools/mesa-build/build-zink.sh first" >&2; exit 1; }
grep -q "^target: x86_64" "$MESA/BUILD-INFO" || { echo "$MESA is not an x86_64 build" >&2; exit 1; }
command -v unsquashfs > /dev/null || { echo "unsquashfs is missing (squashfs-tools)" >&2; exit 1; }

# The image, checked (a download goes into its own folder, as data).
mkdir -p "$OUT/dl"
if [ ! -f "$OUT/dl/$NAME.sqsh" ]; then
    curl -sSfL -o "$OUT/dl/$NAME.sqsh.part" "$URL"
    mv "$OUT/dl/$NAME.sqsh.part" "$OUT/dl/$NAME.sqsh"
fi
PY=python3
$PY -c "import xxhash" 2> /dev/null || {
    [ -x "$OUT/venv/bin/python" ] || { python3 -m venv "$OUT/venv" && "$OUT/venv/bin/pip" install -q xxhash; }
    PY=$OUT/venv/bin/python; }
have=$($PY -I -c '
import sys, xxhash
h = xxhash.xxh3_64()
with open(sys.argv[1], "rb") as f:
    for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
print(h.hexdigest())' "$OUT/dl/$NAME.sqsh")
[ "$have" = "$XXH3" ] || { echo "$NAME.sqsh: XXH3 $have, FEX's list says $XXH3" >&2; exit 1; }

# Unpacked as a normal user: device files and owners are left out (nothing in it needs them).
rm -rf "$TREE"
unsquashfs -q -no-xattrs -d "$TREE" "$OUT/dl/$NAME.sqsh" > /dev/null 2>&1 || true
[ -x "$TREE/$L64/libc.so.6" ] || [ -f "$TREE/$L64/libc.so.6" ] || { echo "unpacking failed" >&2; exit 1; }

# Graphics: UTDeck's Mesa for x86-64.
cd "$TREE"
for f in usr/share/vulkan/icd.d/*.json; do rm -f "$f"; done
for d in $L64 $L32; do
    for f in $d/libvulkan_*.so; do
        case "$f" in */libvulkan_freedreno.so) ;; *) rm -f "$f" ;; esac
    done
done
rm -f "$L64"/libgallium-*.so "$L64"/dri/*.so "$L64"/libEGL_mesa.so* "$L64"/libGLX_mesa.so*
cp -a "$MESA/stage/$L64/libgallium-"*.so "$MESA/stage/$L64/libvulkan_freedreno.so" "$MESA/stage/$L64/"libEGL_mesa.so* "$L64/"
cp "$MESA/stage/usr/share/glvnd/egl_vendor.d/50_mesa.json" usr/share/glvnd/egl_vendor.d/50_mesa.json
# One Vulkan driver file per architecture, by full path (the image's one named the library only, for both).
cp "$MESA/stage/usr/share/vulkan/icd.d/freedreno_icd.x86_64.json" usr/share/vulkan/icd.d/
cat > usr/share/vulkan/icd.d/freedreno_icd.i686.json <<'EOF'
{
    "ICD": {
        "api_version": "1.4.354",
        "library_arch": "32",
        "library_path": "/usr/lib/i386-linux-gnu/libvulkan_freedreno.so"
    },
    "file_format_version": "1.0.1"
}
EOF

STAMP=$(date -u +%Y%m%d)
{
    echo "UTDeck x86 system $STAMP (stage 7.3)"
    echo "base: $URL (XXH3-64 $XXH3)"
    echo "graphics, x86-64: UTDeck's Mesa"
    sed 's/^/  /' "$MESA/BUILD-INFO"
    echo "graphics, i386: the image's Mesa (not changed yet)"
} > UTDECK-BUILD-INFO
cd "$OUT"
rm -f utdeck-x86-system-*.tar.zst
tar -C "$OUT" -cf - "$NAME" | zstd -q -T0 -10 -o "utdeck-x86-system-$STAMP.tar.zst"
echo "built: $OUT/utdeck-x86-system-$STAMP.tar.zst ($(du -h "utdeck-x86-system-$STAMP.tar.zst" | cut -f1); unpacked $(du -sh "$TREE" | cut -f1))"
sha256sum "utdeck-x86-system-$STAMP.tar.zst"
