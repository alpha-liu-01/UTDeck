#!/bin/sh
# UTDeck stage 8.2: carries out a change made in the in-game menu. UTDeck's input helper (utdeck-input.py)
# runs it with two words, from inside the game's run (its environment is game-run.sh's):
#
#   menu-action.sh fps off|15-240        the frame rate limit
#   menu-action.sh overlay off|fps|frametime|full
#   menu-action.sh level 0-9             the port's thermal balance level (0: the port's default)
#   menu-action.sh touch on|off          the touch controls (stage 8.3; the helper switches them itself)
#   menu-action.sh mouse direct|trackpad touch as the mouse (stage 8.5; the helper switches it itself)
#   menu-action.sh tpspeed 50-300        the trackpad's speed in percent (the helper applies it itself)
#   menu-action.sh quit ask|force        ask the game to close; end it
#
# UTDECK_MENU_RUN is the run's base name ($B in game-run.sh): its log ($B.log), MangoHud's settings
# ($B.overlay.conf) and the menu's state file ($B.menu, NAME=value lines written by game-run.sh: game (the
# pid that holds the port's services: game-run.sh's), native, overlay, pos, limit, fps (the limit as
# MangoHud gets it), cap (the display service's request), level, hold (the performance service's hold),
# ceil (the hold's clock ceilings as busctl arguments, "N dev kHz ..."), env (the game's utdeck-env), prog
# (the game's first process)). The changes apply at once and are kept for the game (its utdeck-env, as its
# settings page writes it; the maintainer's answer of 2026-12-02), so the page shows what the menu set.
# - fps: a new request to the display service (io.github.alphaliu01.utdeck.DisplayTiming1, where the port
#   offers it) for the same process, then the old one released (the newest request wins, so the panel never
#   drops back to the user's rate in between); MangoHud's settings written again with the exact cap.
#   off releases the request. (An OpenGL game started without a limit keeps its own vsync: game-run.sh's
#   vblank_mode=0 is set only at the start.)
# - overlay: MangoHud's settings written again (it rereads them).
# - level: a new hold on the performance service (io.github.alphaliu01.utdeck.Performance1) with the same
#   clock ceilings and process, then the old hold released (the newest hold wins).
# - quit ask: a Windows game gets Wine's taskkill without /f, which posts WM_CLOSE to every top-level window
#   of the game's processes, as Lomiri's close does through the window (stage8-roadmap.md, check 4); once the
#   processes that drew its frames have ended, what it left in its prefix is ended too (below); a native
#   program gets SIGTERM. quit force: wineserver -k (what game-run.sh does at a game's end), or
#   SIGKILL for a native program.
# Each change is logged in the run's log ("menu: ..."). Changes run one at a time (flock on $B.menu.lock).
set -u
KEY=${1:-} VALUE=${2:-}
B=${UTDECK_MENU_RUN:?UTDECK_MENU_RUN not set}
ST=$B.menu
W=/home/phablet/utdeck-probe/wine
[ -f "$ST" ] || exit 0
exec 9>> "$ST.lock"
command -v flock > /dev/null && flock 9

get() { sed -n "s/^$1=//p" "$ST" | tail -1; }
put() { { grep -v "^$1=" "$ST"; echo "$1=$2"; } > "$ST.new" && mv "$ST.new" "$ST"; }
log() { echo "menu: $*" >> "$B.log"; }
# NAME VALUE into the game's utdeck-env: its line replaced where it is, or added at the end
keep() {
    f=$(get env)
    [ -n "$f" ] || return 0
    if [ -f "$f" ] && grep -q "^$1=" "$f"; then
        awk -v n="$1" -v v="$2" 'index($0, n "=") == 1 { if (!done) print n "=" v; done = 1; next } { print }' "$f" > "$f.new"
    else
        { [ -f "$f" ] && awk '{ print }' "$f"; echo "$1=$2"; } > "$f.new"
    fi && mv "$f.new" "$f" || log "could not keep $1=$2 in $f"
}
conf() {
    . $W/overlay-conf.sh
    overlay_conf "$(get overlay)" "$(get pos)" "$(get limit)" "$(get fps)" > "$B.overlay.conf.new" \
        && mv "$B.overlay.conf.new" "$B.overlay.conf"
}
# a process and everything under it, found by parent pid
below() {
    ps -eo pid=,ppid= | awk -v r="$1" '{ c[$2] = c[$2] " " $1 }
        END { n = split(r " " c[r], q, " "); for (i = 1; i <= n; i++) { print q[i]; m = split(c[q[i]], k, " ")
              if (i > 1) for (j = 1; j <= m; j++) q[++n] = k[j] } }'
}
# the game's Windows programs: this prefix's processes that are not Wine's or Steam's own
game_exes() {
    for p in /proc/[0-9]*; do
        [ -O "$p" ] || continue
        { tr '\0' '\n' < "$p/environ"; } 2> /dev/null | grep -qxF "WINEPREFIX=${WINEPREFIX:-}" || continue
        for n in "$(cat "$p/comm" 2> /dev/null)" $({ tr '\0' '\n' < "$p/cmdline" | head -2 | tr ' ' '?'; } 2> /dev/null); do
            n=${n##*\\}; n=${n##*/}
            case "$n" in
            services.exe|winedevice.exe|plugplay.exe|svchost.exe|explorer.exe|rpcss.exe|tabtip.exe|conhost.exe) break ;;
            start.exe|wineboot.exe|winemenubuilder.exe|rundll32.exe|steam.exe|taskkill.exe|UnityCrashHandler64.exe|UnityCrashHandler32.exe|iscriptevaluator.exe) break ;;
            *.exe|*.EXE) echo "$n"; break ;;
            esac
        done
    done | sort -u
}
DT=io.github.alphaliu01.utdeck.DisplayTiming1 DTO=/io/github/alphaliu01/utdeck/DisplayTiming1
PF=io.github.alphaliu01.utdeck.Performance1 PFO=/io/github/alphaliu01/utdeck/Performance1
GAME=$(get game)

case "$KEY $VALUE" in
"fps off")
    old=$(get cap)
    [ -n "$old" ] && busctl --system call $DT $DTO $DT Release u "$old" > /dev/null 2>&1
    put cap ""; put limit off; put fps off
    conf
    keep UTDECK_FPS_LIMIT off
    log "frame rate limit off${old:+ (display request $old released)}" ;;
"fps "[0-9]*)
    case "$VALUE" in *[!0-9]*) log "fps $VALUE not understood"; exit 1 ;; esac
    [ "$VALUE" -ge 15 ] && [ "$VALUE" -le 240 ] || { log "fps $VALUE is outside 15-240"; exit 1; }
    old=$(get cap) new= fps=$VALUE how=
    if command -v busctl > /dev/null && r=$(busctl --system call $DT $DTO $DT RequestCap du "$VALUE" "$GAME" 2> /dev/null); then
        fps=$(echo "$r" | cut -d' ' -f2) new=$(echo "$r" | cut -d' ' -f5)
        how=" as $fps fps at $(echo "$r" | cut -d' ' -f3) Hz (display request $new)"
        [ -n "$old" ] && busctl --system call $DT $DTO $DT Release u "$old" > /dev/null 2>&1 && how="$how, request $old released"
    fi
    put cap "$new"; put limit "$VALUE"; put fps "$fps"
    conf
    keep UTDECK_FPS_LIMIT "$VALUE"
    log "frame rate limit $VALUE$how" ;;
"overlay off"|"overlay fps"|"overlay frametime"|"overlay full")
    put overlay "$VALUE"
    conf
    keep UTDECK_OVERLAY "$VALUE"
    log "overlay $VALUE" ;;
"level "[0-9])
    old=$(get hold) ceil=$(get ceil)
    n=${ceil%% *}
    if [ "${n:-0}" -gt 0 ] 2> /dev/null; then
        # "ua(su) ID N dev kHz ..."
        r=$(busctl --system call $PF $PFO $PF HoldProfile "ua(su)u" "$VALUE" $ceil "$GAME" 2>&1)
    else
        # "u ID"
        r=$(busctl --system call $PF $PFO $PF Hold uu "$VALUE" "$GAME" 2>&1)
    fi
    case "$r" in
    "u "*|"ua(su) "*)
        new=$(echo "$r" | cut -d' ' -f2)
        [ -n "$old" ] && busctl --system call $PF $PFO $PF Release u "$old" > /dev/null 2>&1
        put hold "$new"; put level "$VALUE"
        keep UTDECK_THERMAL_LEVEL "$VALUE"
        now=$(busctl --system get-property $PF $PFO $PF Level 2> /dev/null | cut -d' ' -f2)
        log "performance level $VALUE (hold $new${old:+, hold $old released}), thermal level now ${now:-?}" ;;
    *)
        log "performance level $VALUE refused: $(echo "$r" | tail -1)"; exit 1 ;;
    esac ;;
"touch on"|"touch off")
    # the touch controls (stage 8.3): the helper turns them on or off itself; kept for the game here
    keep UTDECK_TOUCH_CONTROLS "$([ "$VALUE" = on ] && echo 1 || echo 0)"
    log "touch controls $VALUE" ;;
"mouse direct"|"mouse trackpad")
    # touch as the mouse (stage 8.5): the helper switches Wine's trackpad marker itself; kept for the game here
    keep UTDECK_TOUCH_MOUSE "$VALUE"
    log "touch as mouse: $VALUE" ;;
"tpspeed "[1-9]*)
    case "$VALUE" in *[!0-9]*) log "trackpad speed \"$VALUE\" refused"; exit 1 ;; esac
    keep UTDECK_TRACKPAD_SPEED "$VALUE"
    log "trackpad speed $VALUE %" ;;
"quit ask")
    if [ "$(get native)" = 1 ]; then
        prog=$(get prog)
        [ -n "$prog" ] && kill -TERM $(below "$prog") 2> /dev/null
        log "quit asked: SIGTERM to the program (pid ${prog:-?})"
    else
        exes=$(game_exes)
        if [ -z "$exes" ]; then
            log "quit asked, but no game program was found in the prefix"
        else
            for e in $exes; do
                WINEDEBUG=-all wine taskkill /im "$e" >> "$B.log" 2>&1 &
            done
            log "quit asked: taskkill /im" $exes
            # What the game leaves running once it has closed (a launcher waiting on its background programs,
            # such as EA's app for Need for Speed: Most Wanted, 2026-12-03) would keep the run, and UTDeck's
            # "game running", alive: once every process that drew the game's frames (one frame-time file each,
            # Wine's patch 0031, Proton's 0027) has ended and the run has not, the rest of the prefix is ended
            # (wineserver -k), 2 s later. A game that asks before closing keeps its drawing process, so it is
            # never cut off; one that does not react gets Force quit, as before. Watched for at most 2 minutes,
            # without the lock (fd 9) so that the menu's next changes are not held.
            drawers=$(for f in "$B".frametimes.*; do [ -e "$f" ] && echo "${f##*.}"; done)
            if [ -n "$drawers" ]; then
                (
                    i=0
                    while [ $i -lt 120 ] && kill -0 "$GAME" 2> /dev/null; do
                        alive=
                        for d in $drawers; do [ -d "/proc/$d" ] && alive=1; done
                        if [ -z "$alive" ]; then
                            sleep 2
                            kill -0 "$GAME" 2> /dev/null || exit 0
                            wineserver -k 2> /dev/null
                            log "quit: the game's drawing processes ended ($(echo $drawers)), the rest of its prefix ended too (wineserver -k)"
                            exit 0
                        fi
                        sleep 1
                        i=$((i + 1))
                    done
                ) 9>&- > /dev/null 2>&1 &
            fi
        fi
    fi ;;
"quit force")
    if [ "$(get native)" = 1 ]; then
        prog=$(get prog)
        [ -n "$prog" ] && kill -KILL $(below "$prog") 2> /dev/null
        log "force quit: SIGKILL to the program (pid ${prog:-?}) and its children"
    else
        wineserver -k 2> /dev/null
        log "force quit: wineserver -k"
    fi ;;
*)
    log "action \"$KEY $VALUE\" not understood"; exit 1 ;;
esac
exit 0
