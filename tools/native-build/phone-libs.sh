#!/bin/sh
# UTDeck stage 7.2: the shared libraries an Ubuntu Touch phone has (their file names, one per line), for
# the native builds' bundling: build-wiliwili.sh bundles only what is not in this list. Reads only.
#
#   tools/native-build/phone-libs.sh   -> build/native/phone-libs.txt   (with one phone on adb)
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../.." && pwd)
OUT=$REPO_DIR/build/native/phone-libs.txt
mkdir -p "$(dirname "$OUT")"
adb shell 'for d in /usr/lib/aarch64-linux-gnu /lib/aarch64-linux-gnu /usr/lib /lib; do
    ls "$d" 2>/dev/null | grep -E "\.so(\.[0-9]+)*$"; done | sort -u' | tr -d '\r' > "$OUT"
echo "$OUT: $(wc -l < "$OUT") libraries"
