#!/bin/sh
# UTDeck stage 8.8: the preload library that puts Steam's web helper on the GPU (webhelper-gl.c).
#
#   tools/steam-build/build-webhelper-gl.sh   -> build/steam/libutdeck-webhelper-gl.so + BUILD-INFO-webhelper-gl
#
# home-files.sh (the click) and steam-push.sh put it in Steam's utdeck-lib/, next to UTDeck's SDL3;
# steam-run.sh loads it when Steam runs on UTDeck's GPU X screen.
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$REPO_DIR/build/steam
IMAGE=utdeck-wine-cross
docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -t "$IMAGE" "$REPO_DIR/tools/wine-build"
mkdir -p "$OUT"
docker run --rm -u "$(id -u):$(id -g)" -v "$REPO_DIR/tools/steam-build":/src:ro -v "$OUT":/out "$IMAGE" sh -euc '
    aarch64-linux-gnu-gcc -shared -fPIC -O2 -Wall -Werror -o /out/libutdeck-webhelper-gl.so /src/webhelper-gl.c
    aarch64-linux-gnu-strip --strip-unneeded /out/libutdeck-webhelper-gl.so
'
h=$(git -C "$REPO_DIR" log -1 --format=%h -- tools/steam-build/webhelper-gl.c 2>/dev/null || true)
{
    echo "source: tools/steam-build/webhelper-gl.c (commit ${h:-none yet})"
    echo "built: $(date -u +%Y-%m-%dT%H:%M:%SZ), $IMAGE"
    echo "sha256: $(sha256sum "$OUT/libutdeck-webhelper-gl.so" | cut -d' ' -f1)"
} > "$OUT/BUILD-INFO-webhelper-gl"
cat "$OUT/BUILD-INFO-webhelper-gl"
