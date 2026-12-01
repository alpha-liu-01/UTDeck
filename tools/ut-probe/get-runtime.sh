#!/bin/sh
# UTDeck stage 3.3 (step 5.5): install the second Wine base on the phone, on request. The default
# runtime (Hangover's Wine 11.16 base) is always there; Proton 11's Wine base, which only some games
# need (the second compatibility tool, "UTDeck runtime (Proton 11)"), is not shipped by default.
#
#   get-runtime.sh KIND             download the version named in runtimes.list, check it, install it
#   get-runtime.sh KIND FILE        install from a file already on the phone (runtime-push.sh proton
#                                   pushes one from the PC); checked against FILE.sha256 if present,
#                                   else against runtimes.list
#   get-runtime.sh prune [KIND [PREV]]  remove older versions (below); without KIND both kinds
#
# KIND: proton (Proton 11's base, on request), or default (the default runtime; stage 4.2: the
# app's first-time setup installs it this way, with no PC).
# runtimes.list (next to this script), one line per runtime: KIND VERSION SHA256 URL.
# Installs into wine/runtime-<version>/ and points wine/runtime (default) or wine/runtime-proton
# (proton) at it. Touches no prefix.
# Older versions (stage 6.8): each kind keeps two, the one in use and the one to go back to (the one
# in use before this install; for a plain prune, the newest of the others), so going back stays one
# command (ln -sfn runtime-<old> runtime). The rest are removed after each install: a runtime is
# 1.1-1.3 GB, and the OnePlus Ace 5 had gathered 11 of them (about 13 GB) by 2026-12-01. A version a
# running program still uses (its files mapped, as a game's are) is left for the next time. Only
# folders named like a release are touched (runtime-<digit>... for the default, runtime-proton<...>
# for Proton's), never a test build such as runtime-p13 or a half-unpacked .new folder.
set -eu
W=/home/phablet/utdeck-probe/wine
HERE=$(cd "$(dirname "$0")" && pwd)

prune() {
    kind=$1 prev=${2:-}
    case "$kind" in
    default) link=runtime pat='runtime-[0-9]*' ;;
    proton) link=runtime-proton pat='runtime-proton?*' ;;
    *) echo "prune: unknown kind $kind" >&2; return 1 ;;
    esac
    cur=$(readlink "$W/$link" 2>/dev/null || true)
    [ -n "$cur" ] && [ -d "$W/$cur" ] || { echo "$kind: no runtime in use, nothing removed"; return 0; }
    others=$(cd "$W" && for d in $pat; do
        [ -d "$d" ] && [ ! -L "$d" ] && [ "$d" != "$cur" ] && case "$d" in *.new) ;; *) echo "$d" ;; esac
    done | sort -V)
    if [ -z "$prev" ] || [ "$prev" = "$cur" ] || [ ! -d "$W/$prev" ]; then
        prev=$(echo "$others" | tail -1)
    fi
    n=0
    for d in $others; do
        [ "$d" = "$prev" ] && continue
        if grep -qsF "$W/$d/" /proc/[0-9]*/maps; then
            echo "$kind: $d left, a running program uses it"
            continue
        fi
        rm -rf "${W:?}/$d" && n=$((n + 1)) && echo "$kind: removed $d"
    done
    echo "$kind: in use $cur, kept for going back ${prev:-none}, $n removed"
}

if [ "${1:-}" = prune ]; then
    if [ -n "${2:-}" ]; then prune "$2" "${3:-}"; else prune default && prune proton; fi
    exit 0
fi
KIND=${1:-}
case "$KIND" in proton) LINK=runtime-proton ;; default) LINK=runtime ;; *) echo "usage: $0 default|proton [FILE]" >&2; exit 2 ;; esac
FILE=${2:-}
LIST=$HERE/runtimes.list

entry=$(grep "^$KIND " "$LIST" 2>/dev/null | tail -1 || true)
VER=$(echo "$entry" | awk '{print $2}') SUM=$(echo "$entry" | awk '{print $3}') URL=$(echo "$entry" | awk '{print $4}')

# Space: the unpacked runtime is about 1.1 GB; keep 1 GB more for the games.
free=$(df -m "$W" | awk 'NR == 2 {print $4}')
[ "$free" -ge 2200 ] || { echo "not enough space: $free MB free, about 2200 MB needed" >&2; exit 1; }

if [ -z "$FILE" ]; then
    [ -n "$URL" ] || { echo "no download address for $KIND in $LIST" >&2; exit 1; }
    mkdir -p "$W/dl"
    FILE=$W/dl/$(basename "$URL")
    echo "downloading $(basename "$URL") (about 200 MB)"
    wget -q -O "$FILE.part" "$URL" || { rm -f "$FILE.part"; echo "download failed: $URL" >&2; exit 1; }
    mv "$FILE.part" "$FILE"
fi
[ -f "$FILE" ] || { echo "no such file: $FILE" >&2; exit 1; }

# The file's own checksum (pushed with it) comes first; the list's applies to the version it names.
if [ -f "$FILE.sha256" ]; then
    want=$(cut -d' ' -f1 < "$FILE.sha256")
elif [ "$(basename "$FILE")" = "utdeck-runtime-$VER.tar.xz" ]; then
    want=$SUM
else
    echo "no checksum for $(basename "$FILE"): neither $(basename "$FILE").sha256 nor an entry in runtimes.list" >&2
    exit 1
fi
have=$(sha256sum "$FILE" | cut -d' ' -f1)
[ "$have" = "$want" ] || { echo "checksum mismatch for $(basename "$FILE"): got $have" >&2; exit 1; }

VER=$(basename "$FILE" .tar.xz | sed 's/^utdeck-runtime-//')   # e.g. proton11.0-20261120
D=runtime-$VER
case "$KIND:$VER" in proton:proton*|default:[0-9]*) ;; *) echo "not a $KIND runtime: $VER" >&2; exit 1 ;; esac
cd "$W"
rm -rf "$D.new"; mkdir "$D.new"
tar -C "$D.new" -xJf "$FILE"
rm -rf "$D"; mv "$D.new/utdeck-runtime" "$D"; rmdir "$D.new"
PREV=$(readlink "$LINK" 2>/dev/null || true)
ln -sfn "$D" "$LINK"
case "$FILE" in "$W"/dl/*) rm -f "$FILE" "$FILE.sha256" ;; esac   # a download or a file left there is not kept; a pushed file is removed by runtime-push.sh
echo "installed: $(head -1 "$LINK/BUILD-INFO"), $(du -sh "$D" | cut -f1)"
prune "$KIND" "$PREV"
