#!/bin/sh
# UTDeck: unpack a runtime archive on Ubuntu Touch.
#
# Ubuntu Touch images can ship a tar whose built-in compressor support differs from the
# desktop build. Feed tar an uncompressed stream instead of relying on -J or -I.
set -eu

ARCHIVE=${1:?usage: unpack-runtime.sh ARCHIVE DESTINATION}
DEST=${2:?usage: unpack-runtime.sh ARCHIVE DESTINATION}

[ -f "$ARCHIVE" ] || { echo "unpack: no archive: $ARCHIVE" >&2; exit 1; }
mkdir -p "$DEST"

case "$ARCHIVE" in
*.tar.xz)
    if command -v xz >/dev/null 2>&1; then
        xz -dc "$ARCHIVE" | tar -C "$DEST" -xf -
    else
        tar -C "$DEST" -xJf "$ARCHIVE"
    fi
    ;;
*.tar.zst)
    if command -v zstd >/dev/null 2>&1; then
        zstd -q -dc "$ARCHIVE" | tar -C "$DEST" -xf -
    else
        tar -C "$DEST" --use-compress-program=zstd -xf "$ARCHIVE"
    fi
    ;;
*)
    echo "unpack: unsupported archive: $ARCHIVE" >&2
    exit 1
    ;;
esac
