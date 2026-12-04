#!/bin/sh
# UTDeck stage 4.7: Steam's own tasks for one game, without Steam's interface.
#
#   steam-game.sh install APPID     install a game of the user's library
#   steam-game.sh build APPID auto|windows|linux
#                                   the build a game runs (stage 7.4): the user's choice, kept in
#                                   wine/builds.conf; Steam is restarted with the new mapping and then
#                                   downloads the other build's files by itself
#   steam-game.sh uninstall APPID   uninstall an installed game
#   steam-game.sh validate APPID    Steam's "Verify integrity of game files": every file hashed against
#                                   Steam's copy, what is missing or damaged downloaded again (no
#                                   question; the result is in Steam's content log)
#
# Both make sure hidden Steam runs and is signed in (steam-service.sh ready), then hand Steam its own
# command (steam://install/APPID, steam://uninstall/APPID). Steam answers with a window of its own on
# the hidden screen (:50): "Install" (the game, its size, the drive and its free space) or "Uninstall"
# (a question); UTDeck shows it on its "Steam is asking" page, and the user answers it there.
#
# install (stage 7.4, the maintainer's order of 2026-12-01; until then stage 3.7's rule, always the Windows
# build): the build is the user's choice for the game (wine/builds.conf, "APPID windows|linux"), else a known
# game's (builds.list, shipped: games whose best build Steam's data hides), else the first of the game's
# builds in the order Linux ARM64, Windows ARM64, Linux x86-64, Windows x86-64, Linux x86, Windows x86
# (appinfo.py's builds, from its launch entries). Linux ARM64 has no UTDeck route yet (the next one is taken);
# a Linux build needs the x86 system (stage 7.5, L6), so without it a game that also has a Windows build gets
# that. The game is then mapped to the build's tool: utdeck-linux (Linux x86-64 and x86 under FEX) or
# utdeck-proton (Windows); a Windows-only game needs no mapping (UTDeck's tool is the default, app "0").
# Steam rewrites its config.vdf while it runs, so for a mapping Steam is stopped for a moment and started
# again (about 10 s, then its sign-in). Not again once mapped.
#
# What happens next is read by the app from Steam's files: the download in steamapps/downloading/APPID
# and the game's appmanifest_APPID.acf (installed: StateFlags 4), the uninstall's end (the .acf gone).
# Steam keeps a game's compatdata/APPID (its Windows folder, with saves not in Steam Cloud) on
# uninstall; deleting it is the app's separate step.
set -u
P=$HOME/utdeck-probe
S=$HOME/.local/share/Steam
SERVICE=$P/steam/steam-service.sh
TOOL=$S/compatibilitytools.d/utdeck
VERB=${1:-} APPID=${2:-}
case "$APPID" in ''|*[!0-9]*) echo "usage: steam-game.sh install|uninstall|validate|build APPID [auto|windows|linux]" >&2; exit 2 ;; esac
log() { echo "steam-game: $(date +%T) $*"; }
W=$P/wine
X86=$P/fex-rootfs/Ubuntu_24_04/graphics_provider.json

# the build to run: "windows|linux why", from the choice, the known list, the order (see above)
choose_build() {
    builds=$1
    for src in "$W/builds.conf:your choice" "$W/builds.list:UTDeck's list of known games"; do
        f=${src%%:*}
        b=$(awk -v a="$APPID" '$1 == a { print $2 }' "$f" 2> /dev/null | tail -1)
        case "$b" in windows|linux) echo "$b ${src#*:}"; return ;; esac
    done
    for b in $builds; do
        case "$b" in
        linux-arm64) log "a Linux ARM64 build: no UTDeck route for it yet, the next one in the order" >&2 ;;
        linux-*)
            if [ -f "$X86" ] || ! echo " $builds " | grep -q " windows-"; then
                echo "linux the order ($b)"; return
            fi
            log "the Linux build ($b) needs the x86 system, which is not on the phone: the Windows build" >&2 ;;
        windows-*) echo "windows the order ($b)"; return ;;
        esac
    done
    echo "windows the default"
}

# map the game to TOOL, with Steam stopped meanwhile; nothing where it is mapped already, or where it is a
# Windows build that the default covers (a game with no Linux build, not mapped to another tool)
map_game() {
    tool=$1 builds=$2
    if python3 "$TOOL/set-default.py" --apps "$tool" 2> /dev/null | grep -qx "$APPID"; then
        log "already mapped to $tool"; return 0
    fi
    if [ "$tool" = utdeck-proton ] && ! echo " $builds " | grep -q " linux-" \
        && ! python3 "$TOOL/set-default.py" --show 2> /dev/null | grep -q "\"$APPID\""; then
        return 0
    fi
    log "mapping the game to $tool"
    "$SERVICE" stop > /dev/null
    python3 "$TOOL/set-default.py" --app "$APPID" "$tool" > /dev/null || { log "mapping failed"; "$SERVICE" start > /dev/null; return 1; }
    "$SERVICE" start > /dev/null
}

steam_url() {
    cd "$S/steamrtarm64" && DISPLAY=:50 LD_LIBRARY_PATH=$PWD timeout 30 ./steam -silent "$1" > /dev/null 2>&1
}

case "$VERB" in
install|build)
    if [ "$VERB" = build ]; then
        want=${3:-}
        case "$want" in auto|windows|linux) ;; *) echo "usage: steam-game.sh build APPID auto|windows|linux" >&2; exit 2 ;; esac
        mkdir -p "$W"
        { grep -v "^$APPID " "$W/builds.conf" 2> /dev/null; [ "$want" != auto ] && echo "$APPID $want"; } > "$W/builds.conf.new"
        mv "$W/builds.conf.new" "$W/builds.conf"
        log "app $APPID: build set to $want"
    fi
    line=$(python3 -I "$P/appinfo.py" "$APPID")
    systems=$(echo "$line" | cut -f3) builds=$(echo "$line" | cut -f7)
    log "app $APPID, systems: ${systems:-unknown}, builds: ${builds:-unknown}"
    choice=$(choose_build "$builds")
    log "build: ${choice%% *} (${choice#* })"
    case "${choice%% *}" in linux) tool=utdeck-linux ;; *) tool=utdeck-proton ;; esac
    [ "$tool" = utdeck-linux ] && [ ! -f "$X86" ] && log "the x86 system is not on the phone: download it in UTDeck's Settings, under Wine"
    map_game "$tool" "$builds" || exit 1
    if [ "$VERB" = build ]; then
        log "Steam downloads the build's files by itself if they are not there"
        exit 0
    fi
    "$SERVICE" ready || { log "Steam did not sign in"; exit 1; }
    log "asking Steam to install it"
    steam_url "steam://install/$APPID"
    ;;
uninstall)
    "$SERVICE" ready || { log "Steam did not sign in"; exit 1; }
    log "asking Steam to uninstall $APPID"
    steam_url "steam://uninstall/$APPID"
    ;;
validate)
    "$SERVICE" ready || { log "Steam did not sign in"; exit 1; }
    log "asking Steam to check $APPID's files"
    steam_url "steam://validate/$APPID"
    # Steam brings its main window up with it (stage 4.7, checked on the hidden screen): closed, as
    # after a launch (it shows the account and plays the store's videos in software).
    "$SERVICE" hide > /dev/null
    ;;
*)
    echo "usage: steam-game.sh install|uninstall|validate APPID" >&2; exit 2 ;;
esac
