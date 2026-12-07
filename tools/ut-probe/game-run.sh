#!/bin/sh
# UTDeck stage 3.2: start a Windows game on our runtime, with measurements (stage 7.2: or a native Linux
# ARM64 program, without Wine).
#
#   game-run.sh LABEL GAME_DIR EXE [ARGS...]      (EXE relative to GAME_DIR, or a full path)
#
# Environment (optional): GAME_OVERRIDES (added to the DLL overrides), GAME_ENV (more variables,
# "A=1 B=2"), WINEPREFIX (default: the games prefix, wine/prefix-games).
# Started from a Lomiri desktop file (landscape) or from a shell. Writes into wine/games/:
#   (<time> is the date and time of the start, 20261201-130153; each game keeps its newest 20 runs)
#   LABEL-<time>.log      Wine's errors and the game's output
#   LABEL-<time>.frames   one line per second from win32u (patch 0007): fps, frame times, size
#   LABEL-<time>.frametimes.<pid>  every frame's time, one file per process that draws (patch 0031,
#                         Proton's base 0027); frametimes.py reads them, and its summary ends the .log
#   LABEL-<time>.sensors  every 2 s: CPU load (overall and per cluster), clocks and their allowed
#                         maximums, GPU load and clock, temperatures, the battery, free memory, the
#                         game's resident memory (the sampler below)
set -u
LABEL=$1 DIR=$2 EXE=$3; shift 3
W=/home/phablet/utdeck-probe/wine
export WINEPREFIX=${WINEPREFIX:-$W/prefix-games}
. $W/env.sh
export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}
# A native Linux program (stage 7.2): EXE is an ELF file, not a Windows one. It runs as it is, without Wine:
# no prefix, DXVK, NTSync or Wine registry; env.sh's graphics settings stay (UTDeck's Mesa as the EGL
# driver: zink on Turnip; the phone's own EGL driver, libhybris, crashes such a program at start, see
# docs/ut-deck/wiliwili-ubuntu-touch.md), and so do the overlay, the frame rate limit, the sampler, the
# boost, keep-awake and the pause (by the program's own processes). Only ARM64 programs for now; x86-64
# Linux programs need FEX as a Linux program (stage 7.3).
case "$EXE" in /*) PROG=$EXE ;; *) PROG=$DIR/$EXE ;; esac
NATIVE=0 MACH=
case "$(od -An -tx1 -N20 "$PROG" 2>/dev/null | tr -d ' \n')" in
7f454c46*) NATIVE=1 MACH=$(od -An -tx1 -j18 -N2 "$PROG" | tr -d ' \n') ;;
esac
# A Steam Linux game through utdeck-linux (stage 7.5 step 1, 2026-12-02): EXE is utdeck-linux itself,
# which builds Steam's chain (Steam's FEX tool, the runtime's container, the game: x86-64 under FEX) and
# clears again the ARM64 settings env.sh made for native programs. Run like a native program: no Wine,
# everything else of this script.
[ "${UTDECK_LINUX_CHAIN:-0}" = 1 ] && NATIVE=1 MACH=chain
export UTDECK_NATIVE=$NATIVE
# DXVK for Direct3D 8-11 (its builds are in the prefix, prefix-dlls.sh); VKD3D-Proton for 12.
# mscoree (.NET's loader) stays on: many games import it without running .NET (Goat Simulator,
# UE3), and with it off such a game cannot load at all (c0000135). Games that run .NET code also
# need Wine Mono in the prefix (the runtime ships it; 3.4).
# (XInput: Wine's own copies are put back into Steam prefixes by utdeck-compat.)
for v in ${GAME_ENV:-}; do export "$v"; done
# The defaults every game gets (stage 3.4), from one file: defaults.env, one NAME=value per line,
# each with the measurement that decided it. A value already set (the game's utdeck-env, GAME_ENV,
# the caller) wins. Among them: MAILBOX presentation, the landscape monitor, fill mode (UTDECK_FILL=0
# turns it off for a game), the game's Wine log level.
# Before them, the user's own choices for all games (stage 5.1), from user.env, which the app's
# Settings page writes (defaults.env is replaced with each app update, user.env stays): only UTDeck's
# own names (UTDECK_*). So: the game's own setting, then the user's, then the defaults.
# Stage 6.9 (step 5, the maintainer's design of 2026-12-01): between the game's own settings and the
# user's, the game's measured recommendation from game-defaults.env, one line per game: this script's
# label, then NAME=value words (a # starts a comment), e.g.
#   steam-1332010 UTDECK_FPS_LIMIT=30 UTDECK_CLOCKS=auto UTDECK_THERMAL_LEVEL=4
# It wins over the user's frame cap for all games (it was measured for this game) and is replaced with
# each app update, like defaults.env. Its lines apply only where they were measured: where the port
# offers Performance1 version 2 with its clock tables (a frame cap measured at 90 or 120 Hz would not
# divide a 60 Hz panel, and the clock profile needs the service); elsewhere the game runs as before.
DEFAULTS= USERSET= GAMEDEF= GAMEOWN=
if [ -f $W/game-defaults.env ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ]; then
    rec=$(awk -v l="$LABEL" '$1 == l { sub(/[ \t]*#.*/, ""); sub(/^[^ \t]+[ \t]*/, ""); print; exit }' $W/game-defaults.env)
    if [ -n "$rec" ]; then
        PF=io.github.alphaliu01.utdeck.Performance1
        PFO=/io/github/alphaliu01/utdeck/Performance1
        v=$(busctl --system get-property $PF $PFO $PF Version 2> /dev/null | cut -d' ' -f2)
        t=$(busctl --system get-property $PF $PFO $PF Tables 2> /dev/null | cut -d' ' -f2)
        if [ "${v:-0}" -ge 2 ] 2> /dev/null && [ "${t:-0}" -gt 0 ] 2> /dev/null; then
            set -f
            for kv in $rec; do
                n=${kv%%=*}
                case "$kv" in *=*) ;; *) continue ;; esac
                case "$n" in '' | [!A-Z_]* | *[!A-Z0-9_]*) continue ;; esac   # a plain name only: it goes through eval
                if eval "[ -z \"\${$n+x}\" ]"; then export "$kv"; GAMEDEF="$GAMEDEF $kv"; else GAMEOWN="$GAMEOWN $kv"; fi
            done
            set +f
            [ -n "$GAMEOWN" ] && GAMEDEF="$GAMEDEF (the game's own settings instead of:$GAMEOWN)"
        else
            GAMEDEF=" (none: the port offers no Performance1 version 2 with clock tables)"
        fi
    fi
fi
# The game's page's "As in Settings" for the frame cap where the game has a recommendation
# (UTDECK_FPS_LIMIT=settings): the recommendation's cap is left out above, and the user's own for all
# games (user.env, below) or none applies.
[ "${UTDECK_FPS_LIMIT:-}" = settings ] && unset UTDECK_FPS_LIMIT
if [ -f $W/user.env ]; then
    while IFS= read -r line; do
        case "$line" in
        UTDECK_[A-Z_]*=*)
            n=${line%%=*}
            case "$n" in *[!A-Z0-9_]*) continue ;; esac   # a plain name only: it goes through eval
            if eval "[ -z \"\${$n+x}\" ]"; then export "$line"; USERSET="$USERSET $line"; fi ;;
        esac
    done < $W/user.env
fi
if [ -f $W/defaults.env ]; then
    while IFS= read -r line; do
        case "$line" in
        ''|'#'*) continue ;;
        [A-Za-z_]*=*)
            n=${line%%=*}
            if eval "[ -z \"\${$n+x}\" ]"; then export "$line"; DEFAULTS="$DEFAULTS $line"; fi ;;
        esac
    done < $W/defaults.env
fi
# UTDeck's app (stage 4.1): while it runs, the game's windows carry its app id (Wine patch 0016) so
# that Lomiri shows them as part of the app (its orientation, one card, its icon), and the game's
# processes join the app (DESKTOP_FILE_HINT) so that Lomiri keeps the app while its library window
# is hidden. The id comes from the running app's own APP_ID (package_app_version; the short form
# package_app is enough). Without the app running nothing is set: a game started from its app drawer
# entry stays a window of its own, as before. Nor for Steam's install scripts and own runs
# (UTDECK_SETUP_RUN, stage 4.6): their processes have no window, and joined to the app they kept
# Lomiri from closing it when the user swiped its card away (it waited for them, then killed the app
# minutes later, and the game then started as a window of its own).
if [ -z "${UTDECK_APP_ID+x}" ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ]; then
    for p in $(pgrep -x utdeck); do
        id=$(tr '\0' '\n' < /proc/$p/environ 2>/dev/null | sed -n 's/^APP_ID=\([^_]*_[^_]*\).*/\1/p')
        if [ -n "$id" ]; then
            export UTDECK_APP_ID=$id DESKTOP_FILE_HINT=${DESKTOP_FILE_HINT:-$id}
            break
        fi
    done
fi
# DXVK and VKD3D-Proton as native DLLs (not a choice: our runtime's Direct3D), then the defaults'
# DLL choices (UTDECK_DLL_DEFAULTS: Gecko and winemenubuilder off), then the game's own.
export WINEDLLOVERRIDES="d3d11,dxgi,d3d10core,d3d9,d3d8=n;d3d12,d3d12core=n${UTDECK_DLL_DEFAULTS:+;$UTDECK_DLL_DEFAULTS}${GAME_OVERRIDES:+;$GAME_OVERRIDES}"
STEAM_X=${DISPLAY:-}   # hidden Steam's display (Xvfb, or its GPU screen), for utdeck-steamfocus.py below
# steam_screen: the process of Steam's GPU screen (stage 8.8, a rootful Xwayland of steam-service.sh's), if
# that is Steam's screen; nothing for Xvfb.
steam_screen() { [ -n "$STEAM_X" ] && pgrep -u "$(id -u)" -f "^/usr/bin/Xwayland $STEAM_X " | head -1; }
unset DISPLAY   # Lomiri gives legacy apps Xwayland; Wine must use its Wayland driver
mkdir -p $W/games
# FEX's statistics files (stage 6.8): FEX removes its /dev/shm/fex-<pid>-stats when a process exits
# normally, but Wine's processes are ended with wineserver -k below, so the files stayed, in RAM, until
# the phone restarted. Removed here and at the end of the run, for every process that is gone.
clean_fex_stats() {
    for f in /dev/shm/fex-*-stats; do
        [ -O "$f" ] || continue
        p=${f#/dev/shm/fex-}; p=${p%-stats}
        case "$p" in *[!0-9]*|'') continue ;; esac
        [ -d /proc/$p ] || rm -f "$f"
    done
}
clean_fex_stats
# Old runs (stage 6.8, 2026-12-01): every run leaves its files here (log, sensors, frames, frame times),
# and nothing removed them (1,099 files on the Ace 5 after two weeks). Each game keeps its newest
# UTDECK_KEEP_RUNS runs (20), this one included: the older ones go as it starts. A run is named
# LABEL-<date>-<time> (LABEL-<time> before 2026-12-01), and only names of exactly that shape count, so a
# game whose label begins the same (own-foo and own-foo-bar) is never touched. The newest by their log's
# time; the app's last-run view reads the newest.
UTDECK_KEEP_RUNS=${UTDECK_KEEP_RUNS:-20}
(cd $W/games && ls -t -- "$LABEL"-*.log 2>/dev/null) | awk -v l="$LABEL-" -v keep="$UTDECK_KEEP_RUNS" '
    index($0, l) == 1 {
        r = substr($0, length(l) + 1); d = "[0-9][0-9][0-9][0-9][0-9][0-9]"
        if ((r ~ ("^" d "\\.log$") || r ~ ("^[0-9][0-9]" d "-" d "\\.log$")) && ++n >= keep)
            print substr($0, 1, length($0) - 4)
    }' | while read -r old; do
    o=$W/games/$old
    rm -f -- "$o.log" "$o.sensors" "$o.frames" "$o".frametimes.* "$o.overlay.conf" "$o.focus" \
        "$o.focus.closed" "$o.steam-cores" "$o.menu" "$o.menu.lock"
done
B=$W/games/$LABEL-$(date +%Y%m%d-%H%M%S)
export UTDECK_FRAMESTATS=$B.frames
export UTDECK_FRAMETIMES=$B.frametimes
# Wine (patch 0015) writes the window's keyboard focus here, 1 or 0: "in front or not" for the
# pause helper (stage 3.6).
export UTDECK_FOCUS_FILE=$B.focus
if [ $NATIVE = 0 ] && [ ! -d "$WINEPREFIX/drive_c" ]; then
    wineboot -i > /dev/null 2>&1; wineserver -w; $W/prefix-dlls.sh > /dev/null
fi
{ printf 'game: %s, in %s: %s %s\n' "$LABEL" "$DIR" "$EXE" "$*"
  if [ $NATIVE = 1 ]; then
      case "$MACH" in b700) echo "native: a Linux ARM64 program, run as it is (no Wine), on UTDeck's Mesa (zink, Turnip)" ;;
      3e00) echo "native: a Linux x86-64 program: not yet (it needs FEX as a Linux program, stage 7.3)" ;;
      chain) echo "native: a Steam Linux game through utdeck-linux (Steam's FEX tool and the runtime's container; its own log: compatdata/<appid>/utdeck-linux.log)" ;;
      *) echo "native: a Linux program for another CPU (ELF machine $MACH): not run" ;; esac
  else
      echo "runtime: $(command -v wine), prefix $WINEPREFIX"; echo "overrides: $WINEDLLOVERRIDES"
  fi
  echo "extra: ${GAME_ENV:-}"; echo "defaults:$DEFAULTS";
  [ -n "$GAMEDEF" ] && echo "recommended for this game:$GAMEDEF"
  [ -n "$USERSET" ] && echo "user settings:$USERSET"
  echo "app: ${UTDECK_APP_ID:-none (UTDeck not running)}"
  [ $NATIVE = 1 ] || case "$HODLL" in   # env.sh's default (stage 6.5) or the game's own choice
  *fex*) echo "32-bit code: FEX ($HODLL)" ;;
  *box64*) echo "32-bit code: Box64 ($HODLL, this game's settings)" ;;
  *) echo "32-bit code: $HODLL" ;;
  esac; } > $B.log
if [ $NATIVE = 1 ] && [ "$MACH" != b700 ] && [ "$MACH" != chain ]; then
    echo "exit 126" >> $B.log; exit 126
fi
# DXVK (stage 6.3): the version chosen now, by prefix-dlls.sh (3.2 where the GPU is an Adreno 7xx or
# later, 2.7.1 otherwise; UTDECK_DXVK=2 or 3 in a game's utdeck-env), put into the prefix only if it has
# another one (a few files copied, no prefix update): an existing prefix moves to 3.2 at its next start,
# and a game switched back to 2.7.1 gets it at once.
if [ $NATIVE = 0 ]; then
    $W/prefix-dlls.sh --dxvk-if-changed >> $B.log 2>&1 || echo "dxvk: could not be put into the prefix" >> $B.log
    echo "dxvk: $($W/prefix-dlls.sh --choice 2>/dev/null)" >> $B.log
fi
# The performance overlay (stage 5.1) and the frame rate limit (stage 5.2), both MangoHud's, from the
# game's settings or the user's (user.env):
#   UTDECK_OVERLAY = off, fps, frametime or full; UTDECK_OVERLAY_POSITION = top-left, top-center or
#   top-right; UTDECK_FPS_LIMIT = off or 15 to 240 (stage 6.7). The app offers what divides the panel's
#   modes where the display service lists them; elsewhere 28, 30, 40, 45, 48 or 60 (each divides a
#   refresh rate phones' panels offer: 144/5, 60/2, 120/3, 90/2, 144/3, 60).
# Either one on, or the in-game menu (stage 8.2, below): the runtime's MangoHud layer (lib/gpu/layers,
# listed by env.sh) is enabled by name, with a settings file for this run next to its logs
# ($B.overlay.conf, written by overlay-conf.sh; it replaces one a game's own settings may name). A limit
# or the menu without the overlay loads MangoHud hidden (no_display: about 0.06 ms a picture). The limit
# sleeps before the picture is handed over (fps_limit_method=early): 3-15 times evener than MangoHud's
# default (late) and DXVK's own limiter, at a lower CPU load (stage 5.2's measurements), and the same for
# every API (Direct3D through DXVK and VKD3D-Proton, OpenGL through zink). All off (and Steam's install
# scripts): nothing is set, so nothing is loaded.
overlay=${UTDECK_OVERLAY:-off} limit=${UTDECK_FPS_LIMIT:-off}
[ "${UTDECK_SETUP_RUN:-0}" = 1 ] && overlay=off limit=off
# A Steam Linux game (x86-64 under FEX, stage 7.5 step 2): the runtime's MangoHud is an ARM64 layer,
# which an x86-64 game cannot load; the x86 system has UTDeck's x86-64 build of the same MangoHud
# (tools/fex-rootfs/build-x86-system.sh), which Steam's container takes from it as the graphics provider.
# Ubuntu's MangoHud 0.7 (an x86 system from before 2026-12-03) has none of UTDeck's patches: the overlay
# and the limit stay off with it.
MH_LAYER=$W/runtime/lib/gpu/layers/MangoHud.json MH_NAME=VK_LAYER_MANGOHUD_overlay_aarch64
if [ "$MACH" = chain ]; then
    MH_LAYER=$HOME/utdeck-probe/fex-rootfs/Ubuntu_24_04/usr/share/vulkan/implicit_layer.d/MangoHud.x86_64.json
    MH_NAME=VK_LAYER_MANGOHUD_overlay_x86_64
    if [ -f "$MH_LAYER" ] && ! grep -q '"/usr/lib/x86_64-linux-gnu/libMangoHud.so"' "$MH_LAYER"; then
        [ "$overlay" != off ] || [ "$limit" != off ] && \
            echo "overlay ($overlay) and frame rate limit ($limit): the x86 system has Ubuntu's MangoHud, not UTDeck's (update the x86 system), left off" >> $B.log
        overlay=off limit=off
    fi
fi
case "$overlay" in fps|frametime|full|off) ;; *) echo "overlay: unknown setting \"$overlay\", left off" >> $B.log; overlay=off ;; esac
# The in-game menu (stage 8.2, docs/ut-deck/stage8-roadmap.md): a controller's Home button opens it over
# the game. UTDeck's input helper (utdeck-input.py, started below) owns it and writes what it shows into
# UTDECK_MENU_FILE, which UTDeck's MangoHud draws (its patch 0007) and UTDeck's Wine reads to hold the
# controllers while it is open; its changes go through menu-action.sh. On for every game where a MangoHud
# with the menu is there to draw it; not for an install script. UTDECK_MENU=0 (a game's utdeck-env) turns it
# off for a game. A Steam Linux game (stage 8, L16): the x86 system's x86-64 MangoHud draws it inside Steam's
# container, if it has the menu (UTDeck's build from 2026-12-03 on); utdeck-linux shows the menu's folder to
# the container. Its controllers are taken by the helper while the menu is open (a native program).
MH_LIB=$W/runtime/lib/gpu/layers/libMangoHud.so
[ "$MACH" = chain ] && MH_LIB=$HOME/utdeck-probe/fex-rootfs/Ubuntu_24_04/usr/lib/x86_64-linux-gnu/libMangoHud.so
menu=0
if [ "${UTDECK_MENU:-1}" != 0 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] \
    && [ -f "$MH_LAYER" ] && [ -f "$W/utdeck-input.py" ] && [ -f "$W/menu-action.sh" ]; then
    if [ "$MACH" = chain ] && ! grep -q UTDECK_MENU_FILE "$MH_LIB" 2> /dev/null; then
        echo "menu: off: the x86 system's MangoHud has no in-game menu (update the x86 system)" >> $B.log
    else
        menu=1
        export UTDECK_MENU_FILE=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/utdeck-input/menu
    fi
fi
# Touch controls (stage 8.3): UTDECK_TOUCH_CONTROLS=1 (the game's page) puts an on-screen gamepad over a Windows
# game. UTDeck's Wine sends the fingers on its controls (the layout file, touch-default.layout) to the input
# helper's socket, the helper works its virtual pad with them (below), and UTDeck's MangoHud draws them. A finger
# elsewhere stays the mouse. Not for an install script.
# Every Windows game with the menu gets the layout and the socket, for the menu by touch: with the controls off
# (or none), a tap shows the layout's menu button for 3 s, and a tap on it opens the menu.
# A Steam Linux game (stage 8, L16 step 3): the same, where the phone's Xwayland sorts the fingers (port item P16:
# it finds the helper's files by fixed names in $XDG_RUNTIME_DIR/utdeck-input/, so it needs nothing from here)
# and the x86 system's MangoHud can draw the controls; utdeck-linux shows the folder to Steam's container.
# Not for a Linux ARM64 program (nothing sorts its fingers for it yet).
# Stage 8.4: the controls can be moved, hidden and resized per game (the menu's edit mode); the game's edits are
# kept in utdeck-touch.conf next to its utdeck-env, and the helper writes the working layout (the default with
# the edits) into its folder, which Wine and MangoHud read (UTDECK_TOUCH_LAYOUT); the helper reads the default
# (UTDECK_TOUCH_DEFAULT) and the edits (UTDECK_TOUCH_CONF).
touch=0 touch_ok=0
if [ $menu = 1 ] && [ -f "$W/touch-default.layout" ]; then
    if [ $NATIVE = 0 ]; then touch_ok=1
    elif [ "$MACH" = chain ]; then
        if ! grep -q "/utdeck-input" /usr/bin/Xwayland 2> /dev/null; then
            echo "touch controls: off: this system's Xwayland does not send fingers on them to UTDeck (port item P16)" >> $B.log
        elif ! grep -q UTDECK_TOUCH_LAYOUT "$MH_LIB" 2> /dev/null; then
            echo "touch controls: off: the x86 system's MangoHud cannot draw them (update the x86 system)" >> $B.log
        else touch_ok=1
        fi
    fi
fi
if [ $touch_ok = 1 ]; then
    tdir=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/utdeck-input
    export UTDECK_TOUCH_LAYOUT=$tdir/touch.layout UTDECK_TOUCH_SOCKET=$tdir/touch \
        UTDECK_TOUCH_DEFAULT=$W/touch-default.layout
    case "$LABEL" in
    steam-*) [ -n "${STEAM_COMPAT_DATA_PATH:-}" ] && export UTDECK_TOUCH_CONF=$STEAM_COMPAT_DATA_PATH/utdeck-touch.conf ;;
    own-*) export UTDECK_TOUCH_CONF=$W/own/${LABEL#own-}/utdeck-touch.conf ;;
    esac
    [ "${UTDECK_TOUCH_CONTROLS:-0}" = 1 ] && touch=1
fi
# The limit (stage 6.7): off or a whole number of frames a second, 15 to 240 (the app offers the ones
# the display service's modes divide, 90 and 120 among them where the panel has them).
case "$limit" in
off) ;;
''|*[!0-9]*) echo "frame rate limit: unknown setting \"$limit\", left off" >> $B.log; limit=off ;;
*) [ "$limit" -ge 15 ] && [ "$limit" -le 240 ] || { echo "frame rate limit: $limit is outside 15-240, left off" >> $B.log; limit=off; } ;;
esac
# The panel for the limit (stage 5.2, with giuliac-ut's stage 3 item 17): where the phone's display
# service offers io.github.alphaliu01.utdeck.DisplayTiming1, the limit is asked for there. The
# service sets the panel to its lowest mode that is a whole multiple of the limit, for as long as
# this script runs (it waits for the game), and answers with the exact limit for that mode (a panel's
# real rates are not round: 45 is 45.0658 on one that runs at 90.131 Hz) and its timing file, on which
# MangoHud (patch 0004) places each frame at the phase the service finds for this game. Even frames
# at the limit, as on the Steam Deck. No service, or no mode that fits (28, 48 on a 60/90/120 Hz
# panel): the limit as set, and the file only if the service gives one.
# With the in-game menu the limit can change during the game (menu-action.sh asks the service the same way),
# so the timing file's name is given to MangoHud even without a limit at the start; the file itself exists
# only while the service holds the panel for a cap. The request's number goes to the menu's state file.
fps=$limit cap_id=
DT=io.github.alphaliu01.utdeck.DisplayTiming1
DTO=/io/github/alphaliu01/utdeck/DisplayTiming1
if [ "$limit" != off ] && command -v busctl > /dev/null; then
    if r=$(busctl --system call $DT $DTO $DT RequestCap du "$limit" $$ 2> /dev/null); then
        # "ddtu CAP RATE PERIOD ID" (cut, not set: the game's arguments stay in "$@")
        fps=$(echo "$r" | cut -d' ' -f2)
        cap_id=$(echo "$r" | cut -d' ' -f5)
        timing=$(busctl --system get-property $DT $DTO $DT TimingFile 2> /dev/null | sed -n 's/^s "\(.*\)"$/\1/p')
        [ -n "$timing" ] && export UTDECK_DISPLAY_TIMING=$timing
        echo "display: limit $limit as $fps fps at $(echo "$r" | cut -d' ' -f3) Hz (request $cap_id), timing ${timing:-none}" >> $B.log
    fi
fi
if [ $menu = 1 ] && [ -z "${UTDECK_DISPLAY_TIMING:-}" ] && command -v busctl > /dev/null; then
    timing=$(busctl --system get-property $DT $DTO $DT TimingFile 2> /dev/null | sed -n 's/^s "\(.*\)"$/\1/p')
    [ -n "$timing" ] && export UTDECK_DISPLAY_TIMING=$timing
fi
# The game in front (stage 6.9, with giuliac-ut's item 12, UTDeck's port item P1): where the phone offers
# io.github.alphaliu01.utdeck.Performance1, this script holds it for as long as it runs (it waits for the
# game), as it holds the panel above. The port then lifts the vendor's clock caps (on the OnePlus Ace 5
# the A520s and A720s are held below their top clocks until a game asks, as Android's performance HAL
# would) and sets the thermal balance level: which parts give way first when the phone is hot (the
# temperature limits stay the same at every level). UTDECK_THERMAL_LEVEL (the game's settings or the
# user's): 0 or unset = the port's default, 1-5 = a level from the port's Levels list (on the Ace 5:
# 1 cpu-max, 2 cpu, 3 balanced, 4 gpu, 5 gpu-max), off = no hold (the vendor's caps and the boot's rules,
# for comparisons). No service (other phones): nothing.
# UTDECK_CLOCKS (stage 6.9's clock profile, the game's settings): ceilings for the hold, as
# device:kHz pairs separated by commas, the devices and clocks from the service's Tables property (on
# the Ace 5 policy0 the A520s, policy2 and policy5 the A720s, policy7 the X4, gpu), for example
# UTDECK_CLOCKS=policy7:1939200,policy2:1920000,gpu:578000. The port rounds each down to an entry of
# the device's table and never above its top, so a ceiling only lowers a clock; the thermal rules stay
# underneath. Empty or unset = no ceilings (a plain hold). Needs the service's version 2 (HoldProfile).
# UTDECK_CLOCKS=auto (or auto among pairs, e.g. auto,gpu:680000; a pair replaces auto's value for its
# device): the ceilings worked out from the service's Tables and the cores' sizes (cpu_capacity), by
# role, never by phone name: the biggest core (big) at 60 % of its top clock, the next largest cluster
# (mid) at the same clock, the smallest cores (little) at 30 % of theirs, any cluster in between (other)
# at 37 %, the GPU at 70 %, each rounded down to an entry of its table. A role with a percentage replaces
# auto's rule for it (stage 6.9's step 5, so that a recommendation means the same on any phone):
# auto,big:70 = the biggest core at 70 % of its top (on the Ace 5 2304000, Ys IX's measured value);
# big, mid, other and little take 1-100, and gpu takes 1-100 as a percentage, more as kHz.
# UTDECK_CLOCKS=off: no ceilings, a plain hold (the game's page's "Full speed"; it also keeps a
# recommendation's profile away). Stage 6.9's recipe (the maintainer: the big core and three
# middle cores at a middle clock, the GPU at a middle clock), measured on the OnePlus Ace 5 in Stray at
# 30 fps, where it gives policy7 1939200, policy2 1920000, policy5 1075200, policy0 672000, gpu 629000.
level=${UTDECK_THERMAL_LEVEL:-0}
[ "${UTDECK_SETUP_RUN:-0}" = 1 ] && level=off
case "$level" in
off) ;;
[0-9]) ;;
*) echo "performance: unknown thermal level \"$level\", the port's default used" >> $B.log; level=0 ;;
esac
# the game's pairs ("dev kHz dev kHz ...") and whether it asks for auto; a malformed pair is left out
# and logged
clocks_auto=0 clocks_pairs= clocks_roles=
for c in $(echo "${UTDECK_CLOCKS:-}" | tr ',' ' '); do
    case "$c" in
    auto) clocks_auto=1 ;;
    off) ;;   # no profile (the game's page's "Full speed", also over a recommendation)
    big:* | mid:* | other:* | little:* | gpu:*)
        pct=${c#*:}
        case "$pct" in
        '' | *[!0-9]*) echo "performance: clock ceiling \"$c\" not understood (role:percent), left out" >> $B.log ;;
        *)
            if [ "$pct" -ge 1 ] && [ "$pct" -le 100 ]; then
                clocks_roles="$clocks_roles ${c%%:*}=$pct"
            elif [ "${c%%:*}" = gpu ]; then
                clocks_pairs="$clocks_pairs gpu $pct"   # kHz for the device called gpu
            else
                echo "performance: clock ceiling \"$c\" not understood (a role takes 1-100 %), left out" >> $B.log
            fi ;;
        esac ;;
    *[!a-z0-9:]* | :* | *: | *:*:*) echo "performance: clock ceiling \"$c\" not understood (device:kHz), left out" >> $B.log ;;
    [a-z]*:[0-9]*)
        case "${c#*:}" in
        *[!0-9]*) echo "performance: clock ceiling \"$c\" not understood (device:kHz), left out" >> $B.log ;;
        *) clocks_pairs="$clocks_pairs ${c%%:*} ${c#*:}" ;;
        esac ;;
    *) echo "performance: clock ceiling \"$c\" not understood (device:kHz), left out" >> $B.log ;;
    esac
done
# auto's ceilings as "dev kHz" lines, from the service's Tables ("a(sau) N dev count kHz ... dev ...")
# and each CPU policy's core size; nothing when the service has no Tables (its version 1)
cpu_sys=/sys/devices/system/cpu
clocks_auto_ceilings() {
    sizes=$(for p in $cpu_sys/cpufreq/policy*; do
        [ -r $p/related_cpus ] || continue
        echo "${p##*/} $(cat $cpu_sys/cpu$(cut -d' ' -f1 $p/related_cpus)/cpu_capacity 2> /dev/null)"
    done)
    busctl --system get-property $PF $PFO $PF Tables 2> /dev/null | tr -d '"' | awk -v sizes="$sizes" -v roles="$clocks_roles" '
        function down(d, v,   j, r) {   # the highest entry not above v, else the lowest entry
            r = -1
            for (j = 1; j <= cnt[d]; j++) if (tab[d, j] <= v && tab[d, j] > r) r = tab[d, j]
            if (r < 0) for (j = 1; j <= cnt[d]; j++) if (r < 0 || tab[d, j] < r) r = tab[d, j]
            return r
        }
        function top(d,   j, m) { m = 0; for (j = 1; j <= cnt[d]; j++) if (tab[d, j] > m) m = tab[d, j]; return m }
        BEGIN {
            n = split(sizes, L, "\n"); for (i = 1; i <= n; i++) { split(L[i], f, " "); size[f[1]] = f[2] + 0 }
            n = split(roles, R, " "); for (i = 1; i <= n; i++) { split(R[i], f, "="); pct[f[1]] = f[2] / 100 }
        }
        $1 == "a(sau)" {
            i = 3
            while (i < NF) {
                d = $i; k = $(i + 1) + 0; dev[++nd] = d; cnt[d] = k
                for (j = 1; j <= k; j++) tab[d, j] = $(i + 1 + j) + 0
                i += k + 2
            }
        }
        END {
            for (i = 1; i <= nd; i++) if (dev[i] ~ /^policy/ && size[dev[i]] > 0) c[++nc] = dev[i]
            for (i = 2; i <= nc; i++) {   # biggest cores first
                x = c[i]
                for (j = i - 1; j >= 1 && size[c[j]] < size[x]; j--) c[j + 1] = c[j]
                c[j + 1] = x
            }
            # each role: its percentage if given, else the rule above (mid: the big core at 60 %, its clock)
            if (nc >= 1) {
                big60 = down(c[1], top(c[1]) * 0.60)
                print c[1], ("big" in pct ? down(c[1], top(c[1]) * pct["big"]) : big60)
            }
            if (nc >= 3) print c[2], ("mid" in pct ? down(c[2], top(c[2]) * pct["mid"]) : down(c[2], big60))
            for (i = 3; i < nc; i++) print c[i], down(c[i], top(c[i]) * ("other" in pct ? pct["other"] : 0.37))
            if (nc >= 2) print c[nc], down(c[nc], top(c[nc]) * ("little" in pct ? pct["little"] : 0.30))
            if (cnt["gpu"] > 0) print "gpu", down("gpu", top("gpu") * ("gpu" in pct ? pct["gpu"] : 0.70))
        }'
}
hold_id= menu_levels= ceil_args=
if [ "$level" != off ] && command -v busctl > /dev/null; then
    PF=io.github.alphaliu01.utdeck.Performance1
    PFO=/io/github/alphaliu01/utdeck/Performance1
    set_ceil= auto=
    [ $clocks_auto = 0 ] && [ -n "$clocks_roles" ] &&
        echo "performance: clock ceilings by role ($clocks_roles ) need auto in UTDECK_CLOCKS, left out" >> $B.log
    if [ $clocks_auto = 1 ]; then
        auto=$(clocks_auto_ceilings)
        if [ -n "$auto" ]; then
            echo "performance: clock profile auto (kHz) $(echo "$auto" | paste -sd, - | sed 's/,/, /g')" >> $B.log
        else
            echo "performance: clock profile auto left out (the port offers no clock tables or core sizes)" >> $B.log
        fi
    fi
    # the ceilings as busctl arguments ("N dev kHz ..."): auto's first, the game's pairs after, the last
    # one for a device kept
    ceil_args=$(echo $auto $clocks_pairs | awk '{
        for (i = 1; i < NF; i += 2) { if (!($i in v)) o[++n] = $i; v[$i] = $(i + 1) }
        for (j = 1; j <= n; j++) printf " %s %s", o[j], v[o[j]] }')
    ceil_n=$(echo $ceil_args | awk '{ print NF / 2 }')
    if [ $ceil_n -gt 0 ]; then
        # "ua(su) ID N dev kHz ...": the ceilings as the port set them
        if r=$(busctl --system call $PF $PFO $PF HoldProfile "ua(su)u" "$level" $ceil_n $ceil_args $$ 2>&1); then
            set_ceil=$(echo "$r" | tr -d '"' | awk '{ s = ""; for (i = 4; i < NF; i += 2) s = s (s == "" ? "" : ", ") $i " " $(i + 1); print s }')
            r="u $(echo "$r" | cut -d' ' -f2)"
        else
            echo "performance: the clock profile was refused ($(echo "$r" | tail -1)), a plain hold instead" >> $B.log
            r=$(busctl --system call $PF $PFO $PF Hold uu "$level" $$ 2>&1)
        fi
    else
        r=$(busctl --system call $PF $PFO $PF Hold uu "$level" $$ 2>&1)
    fi
    case "$r" in
    "u "*)
        # "u ID"; the level in force and its name from the service's own properties
        now=$(busctl --system get-property $PF $PFO $PF Level 2> /dev/null | cut -d' ' -f2)
        name=$(busctl --system get-property $PF $PFO $PF Levels 2> /dev/null | tr -d '"' |
            awk -v l="$now" '{ for (i = 3; i < NF; i += 2) if ($i == l) print $(i + 1) }')
        echo "performance: held (hold ${r#u }), thermal level ${now:-?} ${name:-}, the clock caps lifted" >> $B.log
        # for the in-game menu: the hold's number and the levels as "1:name,2:name,..."
        hold_id=${r#u }
        menu_levels=$(busctl --system get-property $PF $PFO $PF Levels 2> /dev/null | tr -d '"' |
            awk '{ s = ""; for (i = 3; i < NF; i += 2) s = s (s == "" ? "" : ",") $i ":" $(i + 1); print s }')
        [ -n "$set_ceil" ] && echo "performance: clock ceilings (kHz) $set_ceil" >> $B.log
        # Stage 6.9: under a clock profile the boost only pins each core at its ceiling while the frame
        # cap leaves it idle part of each frame (Stray: the same frame rate, more power), so it is off
        # unless the game's own settings or its recommendation set it.
        if [ -n "$set_ceil" ]; then
            case " $DEFAULTS $USERSET " in
            *" UTDECK_BOOST="*)
                if [ "${UTDECK_BOOST:-0}" != 0 ]; then
                    UTDECK_BOOST=0
                    echo "performance: the CPU boost off under the clock profile (a game's UTDECK_BOOST would keep it)" >> $B.log
                fi ;;
            esac
        fi
        ;;
    *)
        if busctl --system status $PF > /dev/null 2>&1 || busctl --system list --activatable 2> /dev/null | grep -q "^$PF "; then
            echo "performance: the hold was refused: $(echo "$r" | tail -1)" >> $B.log
        fi ;;
    esac
fi
# FEX's statistics (stage 6.8, off by default): UTDECK_FEX_STATS=1 in a game's advanced settings turns on
# FEX's own counters (FEX_PROFILESTATS=1, written by FEX's Linux-side library to /dev/shm/fex-<pid>-stats)
# and shows them on the overlay: FEX's version, the code type, unaligned accesses fixed up (SIGBUS),
# self-modifying code, x87 math in software, the JIT's load and its busiest threads. For a game that is
# slow under FEX. No measurable cost on the Ace 5 (Stray, 2026-12-01). MangoHud's bare "fex_stats"
# shows nothing (its value "1" turns every line off), so the lines are named.
if [ "${UTDECK_FEX_STATS:-0}" = 1 ]; then
    export FEX_PROFILESTATS=1
    UTDECK_OVERLAY_EXTRA="${UTDECK_OVERLAY_EXTRA:-} fex_stats=status+apptype+hotthreads+jitload+sigbus+smc+softfloat"
    if [ "$overlay" = off ]; then echo "fex: statistics on, not shown (the overlay is off)" >> $B.log
    else echo "fex: statistics on, on the overlay" >> $B.log; fi
fi
if [ "$overlay" != off ] || [ "$limit" != off ] || [ $menu = 1 ] || [ $touch = 1 ]; then
    if [ -f "$MH_LAYER" ]; then
        pos=${UTDECK_OVERLAY_POSITION:-top-left}
        . $W/overlay-conf.sh
        overlay_conf "$overlay" "$pos" "$limit" "$fps" > $B.overlay.conf
        # The layer's name once, before any other layers already asked for.
        layers=$MH_NAME
        for l in $(echo "${VK_LOADER_LAYERS_ENABLE:-}" | tr ',' ' '); do
            [ "$l" = $MH_NAME ] || layers="$layers,$l"
        done
        if [ "$MACH" = chain ]; then
            # utdeck-linux clears every ARM64 setting before Steam's container starts, then sets the
            # x86-64 layer's from this (MANGOHUD=1 enables it; its name for Vulkan's loader as here).
            export UTDECK_LINUX_MANGOHUD=$B.overlay.conf UTDECK_LINUX_MANGOHUD_LAYERS=$layers
        else
            export MANGOHUD=1 MANGOHUD_CONFIGFILE=$B.overlay.conf VK_LOADER_LAYERS_ENABLE=$layers
        fi
        [ "$overlay" != off ] && echo "overlay: $overlay, $pos" >> $B.log
        [ "$limit" != off ] && echo "frame rate limit: $fps" >> $B.log
        # OpenGL games (through zink) with a limit (stage 6.3, F12): no vsync wait, the limit alone paces
        # them. Mesa's EGL waits for Lomiri's frame callback before it hands zink a frame, and Lomiri
        # answers late, so an OpenGL game that asks for vsync ran at 85 fps on the OnePlus Ace 5's 120 Hz
        # panel (the vendor driver: 117), and the wait fights the limit's own timing. vblank_mode=0
        # (Mesa's driconf, read from the environment) makes EGL ignore the game's swap interval; Vulkan
        # games already present without waiting (MESA_VK_WSI_PRESENT_MODE=mailbox). Without a limit the
        # game's vsync stays, so it never runs faster than the panel. A game's own vblank_mode wins.
        if [ "$limit" != off ] && [ -z "${vblank_mode:-}" ]; then
            export vblank_mode=0
            echo "opengl: no vsync wait (vblank_mode=0), the limit paces" >> $B.log
        fi
    else
        echo "overlay ($overlay) and frame rate limit ($limit) asked, but there is no MangoHud ($MH_LAYER)" >> $B.log
    fi
fi
# NTSync (stage 6.4): where the kernel has the ntsync driver (/dev/ntsync; on the OnePlus Ace 5 the
# port's module, loaded by hand for now), Wine waits on Windows' synchronization objects in the kernel,
# without asking wineserver. Proton's Wine uses it by itself, before fsync; Hangover's from Wine patch
# 0032 on (a runtime built with linux/ntsync.h). UTDECK_NTSYNC=0 (a game's utdeck-env) keeps a game off
# it, through PROTON_NO_NTSYNC=1 on both bases (ARMDeck saw NTSync hang Subnautica); the game then gets
# fsync where WINEFSYNC=1 works (Proton's base), otherwise wineserver. wineserver logs its own choice
# ("ntsync: up and running.", "fsync: up and running." or "wineserver: using server-side
# synchronization."); the line here says why.
RTI="$(dirname "$(command -v wine)")/../BUILD-INFO"
if [ $NATIVE = 1 ]; then
    :
elif [ "${UTDECK_NTSYNC:-1}" = 0 ]; then
    export PROTON_NO_NTSYNC=1
    echo "ntsync: off for this game (UTDECK_NTSYNC=0)" >> $B.log
elif [ ! -e /dev/ntsync ]; then
    echo "ntsync: no /dev/ntsync (the kernel's ntsync module is not loaded)" >> $B.log
elif ! head -1 "$RTI" 2>/dev/null | grep -q "runtime proton" &&
     ! grep -q "server-a-switch-to-keep-a-game-off-NTSync" "$RTI" 2>/dev/null; then
    echo "ntsync: /dev/ntsync is there, but this runtime's Wine is built without it" >> $B.log
fi
# Touch controls' virtual pad (stage 8.1): UTDECK_TOUCH_CONTROLS=1 (a game's utdeck-env; off by default)
# starts UTDeck's input helper with the game. It makes "UTDeck virtual pad" through uinput (an Xbox 360
# controller to the game, or to Steam, which passes it on through its own virtual pad in a Steam Input
# game), passes the game's rumble to the phone's motor, and ends with the game. Only for games that use
# touch controls: for the others it would be a second controller, which a game may take as the first.
# Not for an install script. Without a writable /dev/uinput the helper logs why and ends. Started before the
# controllers are looked at and the game starts, and waited for (up to 2 s), so the pad is there from the
# game's first look for controllers (some games look only once).
# Stage 8.2: the same helper keeps the in-game menu (menu=1, above), so with the menu it runs with every game,
# the pad only where touch controls are on. What the menu shows comes from this run's settings as they
# were taken (the limit and overlay after their checks, the level held); the game's name from Steam's
# manifest or the game's game.conf. The menu's changes go through menu-action.sh with this run's state
# file ($B.menu: the service requests to replace, the clock ceilings, where the game's settings are kept),
# and are written into the game's utdeck-env, so its page shows what the menu set.
IP= in_args=
# (a Linux game: only where its fingers can reach the pad, touch=1 above)
[ "${UTDECK_TOUCH_CONTROLS:-0}" = 1 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] \
    && { [ "$MACH" != chain ] || [ $touch = 1 ]; } && in_args=--pad
if [ $menu = 1 ]; then
    in_args="$in_args --menu"
    title= envf=
    case "$LABEL" in
    steam-*)
        if [ -n "${STEAM_COMPAT_DATA_PATH:-}" ]; then
            envf=$STEAM_COMPAT_DATA_PATH/utdeck-env
            title=$(sed -n 's/^[[:space:]]*"name"[[:space:]]*"\(.*\)"[[:space:]]*$/\1/p' \
                "${STEAM_COMPAT_DATA_PATH%/compatdata/*}/appmanifest_${LABEL#steam-}.acf" 2> /dev/null | head -1)
        fi ;;
    own-*)
        envf=$W/own/${LABEL#own-}/utdeck-env
        title=$(sed -n 's/^NAME=//p' "$W/own/${LABEL#own-}/game.conf" 2> /dev/null | head -1) ;;
    esac
    # the levels only where the run holds one (no hold: level off, or no service)
    [ -n "$hold_id" ] || menu_levels=
    fps_choices=$(busctl --system get-property $DT $DTO $DT Modes 2> /dev/null | awk '
        # every whole rate a mode divides (within 1 %), down to 24, and the fixed list, as the app offers
        { for (i = 3; i < NF; i += 2) { r = $i + 0; for (n = 1; n <= 10 && r / n >= 23.5; n++) {
              f = int(r / n + 0.5); d = r / n - f; if (d < 0) d = -d; if (d <= f * 0.01) c[f] = 1 } } }
        END { split("28 30 40 45 48 60", k, " "); for (j in k) c[k[j]] = 1
              n = 0; for (f in c) v[++n] = f + 0
              for (i = 2; i <= n; i++) { x = v[i]; for (j = i - 1; j >= 1 && v[j] > x; j--) v[j + 1] = v[j]; v[j + 1] = x }
              s = ""; for (i = 1; i <= n; i++) s = s (s == "" ? "" : " ") v[i]; print s }')
    {
        echo "game=$$"
        echo "native=$NATIVE"
        echo "overlay=$overlay"
        echo "pos=${pos:-top-left}"
        echo "limit=$limit"
        echo "fps=$fps"
        echo "cap=$cap_id"
        echo "level=$level"
        echo "hold=$hold_id"
        echo "ceil=$(echo $ceil_args | awk '{ print NF / 2 }')$ceil_args"
        echo "env=$envf"
    } > $B.menu
    export UTDECK_MENU_HOOK=$W/menu-action.sh UTDECK_MENU_RUN=$B
    echo "menu: on (the controller's Home button)" >> $B.log
fi
if [ $touch = 1 ]; then echo "touch controls: on ($UTDECK_TOUCH_LAYOUT)" >> $B.log
elif [ -n "${UTDECK_TOUCH_LAYOUT:-}" ]; then echo "touch controls: off; a tap shows the menu button" >> $B.log; fi
[ -n "$in_args" ] && [ -f "$W/utdeck-input.py" ] \
    && { UTDECK_MENU_TITLE=${title:-$LABEL} UTDECK_FPS_LIMIT=$limit UTDECK_OVERLAY=$overlay UTDECK_THERMAL_LEVEL=$level \
         UTDECK_MENU_LEVELS=$menu_levels UTDECK_MENU_FPS_CHOICES=${fps_choices:-} UTDECK_MENU_TOUCH=$touch \
         python3 -I "$W/utdeck-input.py" run --parent $$ --log "$B.log" $in_args & IP=$!; }
if [ -n "$IP" ] && [ "${in_args#--pad}" != "$in_args" ]; then
    i=0
    # (pad.aside: the helper made no pad, a real controller being connected and the touch controls stepping aside)
    while [ $i -lt 20 ] && ! grep -q 'N: Name="UTDeck virtual pad"' /proc/bus/input/devices \
        && [ ! -e "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/utdeck-input/pad.aside" ] && kill -0 $IP 2> /dev/null; do
        sleep 0.1; i=$((i + 1))
    done
fi
# Controllers (stage 4.4, 6.1). With Wine patch 0028 (Proton's base: 0025) a PlayStation or Nintendo
# pad reaches games as an Xbox 360 controller through SDL, and also as its raw self where phablet can
# open its hidraw node: controllers.reg leaves Wine's raw-node preference on. A runtime without the
# patch (its BUILD-INFO does not list it) gets controllers-hidraw-off.reg, stage 4.4's settings (the
# pads through SDL only; without them such a pad reaches no game where its node is closed), and so does
# a game whose settings ask for the Xbox pad only (UTDECK_PAD_NATIVE=0: a game that would read both).
# Imported into this prefix again whenever the chosen file or its content changes. padlayout.py: for a
# pad whose kernel driver SDL's own layout does not fit (stone's hid-nintendo: the D-pad and every
# button after Capture), a layout by position, given to SDL (Wine's winebus) in
# SDL_GAMECONTROLLERCONFIG. Only pads connected now get it; one connected later keeps SDL's layout.
CR=$W/controllers.reg
grep -q "winebus-PlayStation-and-Nintendo-pads" "$(dirname "$(command -v wine)")/../BUILD-INFO" 2>/dev/null \
    || CR=$W/controllers-hidraw-off.reg
[ "${UTDECK_PAD_NATIVE:-1}" = 0 ] && CR=$W/controllers-hidraw-off.reg
if [ $NATIVE = 0 ] && [ -f "$CR" ]; then
    sum=$(sha256sum "$CR" | cut -c1-16)
    if [ "$(cat "$WINEPREFIX/utdeck-controllers-reg" 2>/dev/null)" != "$sum" ]; then
        wine regedit /S "$(winepath -w "$CR" 2>/dev/null)" > /dev/null 2>&1 && wineserver -w &&
            echo "$sum" > "$WINEPREFIX/utdeck-controllers-reg" && echo "controllers: registry settings imported (${CR##*/})" >> $B.log
    fi
fi
# With Wine patch 0030 (Proton's base: 0026) Wine's SDL reads controllers through the kernel's input
# devices, not its own drivers on their raw nodes (HIDAPI), so padlayout.py looks at them the same way:
# its layouts name the controllers by the IDs Wine's SDL gives them, and it does not wait 3.6 s for a
# feature report a DualShock 4 clone never answers (stage 4.4, 2026-11-28).
NOHIDAPI=
grep -q "winebus-SDL-reads-controllers-through-the-kernel" "$(dirname "$(command -v wine)")/../BUILD-INFO" 2>/dev/null \
    && NOHIDAPI=1
L=$(${NOHIDAPI:+env SDL_JOYSTICK_HIDAPI=${SDL_JOYSTICK_HIDAPI:-0}} python3 $W/padlayout.py 2>> $B.log)
if [ -n "$L" ]; then
    export SDL_GAMECONTROLLERCONFIG="${SDL_GAMECONTROLLERCONFIG:+$SDL_GAMECONTROLLERCONFIG
}$L"
fi
# GStreamer's plugin list (env.sh: GST_REGISTRY_1_0) is brought up to date here, outside Wine. Wine
# starts GStreamer with --gst-disable-registry-fork, so a Wine process loads every new or changed
# plugin into itself to list it; the phone's hybris plugin (Android's hardware decoders) cannot load
# without the session's GLIBC_TUNABLES and then ends the whole process: the game dies at its first
# video. Here GStreamer uses its helper process, which takes such failures and marks the plugin
# as unusable; Wine then only reads the list. About 3 s after a system update, 0.1 s otherwise.
python3 -c 'import ctypes; ctypes.CDLL("libgstreamer-1.0.so.0").gst_init(None, None)' >> $B.log 2>&1 \
    || echo "gstreamer: plugin list not updated" >> $B.log
K=/sys/class/kgsl/kgsl-3d0
# The sensor sampler (stage 3.2, made phone-independent in stage 5.1): one line every 2 s into
# $B.sensors. Nothing in it is written for one phone: the CPU clusters are the cpufreq policy* folders
# (stone: policy0 and policy6; the Nothing Phone (1): policy0, policy4 and policy7), the thermal zones
# are found by name once (their numbers are not fixed; older Qualcomm kernels end the names in "-usr",
# 6.1 ones do not: cpu-1-2-0, gpuss-0, skin-msm-therm on the OnePlus Ace 5, stage 6.1). Every reading has a fallback: a file that is
# missing or not readable (the Nothing Phone (1)'s policy0/scaling_max_freq) gives "?" for that one
# figure, where the old shell loop's arithmetic on the empty value ended the whole sampler (all 19 of
# that phone's files were empty). One awk process does it all, so a sample starts 3 small processes
# (sleep, date, ps) instead of about 25. Since stage 6.6 (2026-12-01) 2 where the game has its own scope:
# ps read every process on the phone every 2 s for the game's memory, 2.0-2.2 % of a core on the big
# cores during Stray (group-cpu.py); the scope's own list of processes (cgroup.procs) and each one's
# /proc/<pid>/status give the same figure. Without a scope, ps as before.
# A line: time; CPU load overall, then per cluster (cpus, load, clock/allowed maximum in MHz: the
# vendor's thermal service lowers the maximum when it steps in); GPU load and clock/maximum (KGSL);
# temperatures in °C: the hottest CPU zone, the hottest GPU zone, the skin, the board sensor the
# Nothing Phone (1)'s thermal profiles watch (quiet-therm) where there is one, OnePlus's estimate of
# the surface (shell_*, from its horae service) where there is one, the battery; the battery's
# current in mA (the kernel's unit is µA, but a driver may report mA: the phone's port then says so
# with the udev property UPOWER_BATTERY_CURRENT_NOW_SCALE, which its UPower reads too, 1000 on the
# OnePlus Ace 5); the power (stage 6.9, below); free memory, the game's resident memory (all
# its Windows processes but Wine's own services), swap in use; the charging state.
# The power, in mW: in_mW what the charger input brings (voltage_now times current_now of the USB supply,
# while it is online), bat_mW what the battery gives (negative while it charges), power_mW their sum: the
# phone's whole draw, the charger's own loss included. A phone on a charger is not "charging" while a game
# runs: on the OnePlus Ace 5 a PC's port gives 500 mA and the battery discharged about 850 mA beside it.
# The sign of the battery's current_now differs between drivers (the OnePlus Ace 5 reports a discharge as
# positive), and the battery's status cannot tell it: on a charger it says "Charging" while a game drains
# the battery (seen 2026-11-30: "Charging" at +2003 mA). So the sign is learnt from the first sample that
# can only be a discharge: no charger input, or more power through the battery than the input brings
# (a battery cannot charge with more than comes in). Until then, no battery or total figure.
CF=/sys/devices/system/cpu/cpufreq BAT=/sys/class/power_supply/battery
USB=
for p in /sys/class/power_supply/usb /sys/class/power_supply/*; do
    case "$(cat $p/type 2>/dev/null)" in USB*|Mains) [ -f $p/current_now ] && [ -f $p/voltage_now ] && { USB=$p; break; } ;; esac
done
CL= ZC= ZG= ZS= ZQ= ZH=
for p in $CF/policy*; do [ -d "$p" ] && CL="$CL${p##*/}:$(cat $p/related_cpus 2>/dev/null);"; done
for z in /sys/class/thermal/thermal_zone*; do
    case "$(cat $z/type 2>/dev/null)" in
    *-step) ;;   # a cooling step's copy of a sensor (stone: cpu-0-0-step next to cpu-0-0-usr), not a sensor
    cpu-[0-9]*|cpuss-[0-9]*) ZC="$ZC $z/temp" ;;
    gpuss-[0-9]*) ZG="$ZG $z/temp" ;;
    *skin*therm*) [ -z "$ZS" ] && ZS=$z/temp ;;
    quiet-therm*) ZQ=$z/temp ;;
    shell_*) ZH="$ZH $z/temp" ;;
    esac
done
BS=$(udevadm info -q property -p /sys/class/power_supply/battery 2>/dev/null | sed -n 's/^UPOWER_BATTERY_CURRENT_NOW_SCALE=//p')
case "$BS" in ''|*[!0-9]*) BS=1 ;; esac
# The game's scope (utdeck-compat's, stage 6.2), for the game's memory: this script runs in it.
SCG=
if [ -n "${UTDECK_IN_SCOPE:-}" ]; then
    c=$(cut -d: -f3 /proc/$$/cgroup 2>/dev/null)
    case "$c" in */"$UTDECK_IN_SCOPE".scope) [ -r "/sys/fs/cgroup$c/cgroup.procs" ] && SCG=/sys/fs/cgroup$c ;; esac
fi
echo "# sampler: clusters ${CL:-none}, $(echo $ZC | wc -w) CPU zones, $(echo $ZG | wc -w) GPU zones, skin ${ZS:-none}, board ${ZQ:-none}, $(echo $ZH | wc -w) surface zones, battery current scale $BS, charger input ${USB:-none}, game memory from ${SCG:+the scope}${SCG:-ps}" > $B.sensors
awk -v CL="$CL" -v ZC="$ZC" -v ZG="$ZG" -v ZS="$ZS" -v ZQ="$ZQ" -v ZH="$ZH" -v BS="$BS" -v K=$K -v CF=$CF -v BAT=$BAT -v USB="$USB" -v SCG="$SCG" -v NP="$([ $NATIVE = 1 ] && echo "$PROG")" '
function rd(f,   l, r) { if (f == "") return ""; r = (getline l < f); close(f); return r > 0 ? l : "" }
function num(f,   v) { v = rd(f); gsub(/[^0-9-]/, "", v); return v }
function scaled(f, d,   v) { v = num(f); return v == "" ? "?" : int(v / d) }
function temp(list,   n, a, i, v, m) {
    n = split(list, a, " "); m = ""
    for (i = 1; i <= n; i++) {
        v = num(a[i]); if (v == "") continue
        v += 0; if (v >= 1000 || v <= -1000) v /= 1000
        if (v < -40 || v > 150) continue
        if (m == "" || v > m) m = v
    }
    return m == "" ? "?" : int(m + 0.5)
}
function readstat(   f, l, a, n, i, t) {
    f = "/proc/stat"
    while ((getline l < f) > 0) {
        n = split(l, a, " "); if (a[1] !~ /^cpu/) break
        t = 0; for (i = 2; i <= n; i++) t += a[i]
        T[a[1]] = t; I[a[1]] = a[5] + a[6]
    }
    close(f)
}
function load(keys,   n, k, i, dt, di) {
    n = split(keys, k, " "); dt = 0; di = 0
    for (i = 1; i <= n; i++) if ((k[i] in T) && (k[i] in PT)) { dt += T[k[i]] - PT[k[i]]; di += I[k[i]] - PI[k[i]] }
    return dt > 0 ? int(100 * (dt - di) / dt + 0.5) "%" : "?"
}
function rss(   c, l, a, s, f, p, st, n, v) {
    s = 0
    if (SCG == "") {
        c = "ps -eo rss,args"
        while ((c | getline l) > 0) {
            if (NP != "") { if (index(l, NP) == 0) continue }   # a native program (stage 7.2): by its path
            else if (tolower(l) !~ /[.]exe/ || tolower(l) ~ /services|winedevice|plugplay|svchost|explorer|rpcss|tabtip|conhost/) continue
            split(l, a, " "); s += a[1]
        }
        close(c); return int(s / 1024)
    }
    # the scope: every process but the shells, Python helpers, Steam reaper, Wine itself and its services
    f = SCG "/cgroup.procs"
    while ((getline p < f) > 0) {
        st = "/proc/" p "/status"; n = ""; v = 0
        while ((getline l < st) > 0) {
            if (l ~ /^Name:/) { sub(/^Name:[ \t]*/, "", l); n = tolower(l) }
            else if (l ~ /^VmRSS:/) { split(l, a, " "); v = a[2]; break }
        }
        close(st)
        if (n == "" || n ~ /^(sh|bash|dash|awk|mawk|gawk|python3?|reaper|sleep|date|ps|cat|busctl|timeout|systemd-run|utdeck-compat|wineserver|wine|wine64|wine-preloader|wine64-preloader)$/) continue
        if (n ~ /[.](sh|py)$/ || n ~ /^(services|winedevice|plugplay|svchost|explorer|rpcss|tabtip|conhost)/) continue
        s += v
    }
    close(f); return int(s / 1024)
}
function meminfo(   f, l, a) {
    f = "/proc/meminfo"; MA = "?"; ST = ""; SF = ""
    while ((getline l < f) > 0) {
        split(l, a, " ")
        if (a[1] == "MemAvailable:") MA = int(a[2] / 1024)
        else if (a[1] == "SwapTotal:") ST = a[2]
        else if (a[1] == "SwapFree:") SF = a[2]
    }
    close(f)
}
BEGIN {
    nc = split(CL, cl, ";")
    for (i = 1; i <= nc; i++) {
        if (cl[i] == "") continue
        split(cl[i], pc, ":"); m = split(pc[2], cpus, " "); if (m == 0) continue
        np++; PATH[np] = CF "/" pc[1]; LBL[np] = "c" cpus[1] (m > 1 ? "-" cpus[m] : ""); KEYS[np] = ""
        for (j = 1; j <= m; j++) KEYS[np] = KEYS[np] " cpu" cpus[j]
    }
    readstat(); for (k in T) { PT[k] = T[k]; PI[k] = I[k] }
    while (1) {
        system("sleep 2")
        d = "date +%T"; now = ""; d | getline now; close(d)
        readstat()
        line = now " cpu " load("cpu")
        for (i = 1; i <= np; i++)
            line = line " " LBL[i] " " load(KEYS[i]) " " scaled(PATH[i] "/scaling_cur_freq", 1000) "/" scaled(PATH[i] "/scaling_max_freq", 1000) "MHz"
        b = num(K "/gpu_busy_percentage")
        line = line " gpu " (b == "" ? "?" : b "%") " " scaled(K "/gpuclk", 1000000) "/" scaled(K "/max_gpuclk", 1000000) "MHz"
        line = line " cpu=" temp(ZC) " gpu=" temp(ZG) " skin=" temp(ZS) (ZQ == "" ? "" : " board=" temp(ZQ)) (ZH == "" ? "" : " surface=" temp(ZH))
        bc = num(BAT "/current_now")
        bt = num(BAT "/temp"); line = line " bat=" (bt == "" ? "?" : int(bt / 10)) " bat_mA=" (bc == "" ? "?" : int(bc * BS / 1000))
        # the power: µV times µA (the battery current through its scale) is pW; mW is that / 1e9
        pin = ""
        if (USB != "") {
            if (num(USB "/online") == "0") pin = 0
            else { uv = num(USB "/voltage_now"); ui = num(USB "/current_now"); if (uv != "" && ui != "") pin = int(uv * ui / 1e9 + 0.5) }
        }
        bv = num(BAT "/voltage_now"); pb = ""
        if (BD == 0 && bv != "" && bc != "" && bc != 0) {
            # learn the sign of a discharge (see above): no input, or more through the battery than comes in
            pa = bv * (bc < 0 ? -bc : bc) * BS / 1e9
            if (pin == 0 || (pin != "" && pa > pin * 1.1 + 100)) {
                BD = bc > 0 ? 1 : -1
                print "# battery: a discharge reads " (BD > 0 ? "positive" : "negative") " here (learnt at " now ")"
            }
        }
        if (BD != 0 && bv != "" && bc != "") pb = int(BD * bv * bc * BS / 1e9 + 0.5)
        line = line " in_mW=" (pin == "" ? "?" : pin) " bat_mW=" (pb == "" ? "?" : pb) " power_mW=" (pin == "" || pb == "" ? "?" : pin + pb)
        meminfo()
        line = line " mem_avail=" MA "MB game_rss=" rss() "MB swap_used=" (ST == "" || SF == "" ? "?" : int((ST - SF) / 1024)) "MB"
        st = rd(BAT "/status"); gsub(/ /, "_", st); line = line " " (st == "" ? "?" : tolower(st))
        print line; fflush()
        for (k in T) { PT[k] = T[k]; PI[k] = I[k] }
    }
}' >> $B.sensors 2>/dev/null &
S=$!
cd "$DIR"
if [ $NATIVE = 1 ]; then
    # Nothing writes the focus file for a native program (that is Wine's patch 0015): it counts as in
    # front while it runs, so that the app's starting page, its library and keep-awake see a game in
    # front (without it, every native run ended with "The game stopped right after starting", stage 7.2).
    echo 1 > "$UTDECK_FOCUS_FILE"
    "$PROG" "$@" >> $B.log 2>&1 &
else
    WINEDEBUG=${WINEDEBUG_GAME:--all} wine "$EXE" "$@" >> $B.log 2>&1 &
fi
G=$!
[ $menu = 1 ] && echo "prog=$G" >> $B.menu   # the game's first process, for the menu's Quit (a native program)
# For UTDeck's app (stage 4.1): which game runs, this script's pid and its focus file, in
# $XDG_RUNTIME_DIR/utdeck/game. The app hides its library window while the game's window is in
# front (one card in Lomiri's app switcher, a fullscreen game) and shows it again the moment the
# file goes, right after the game's own process ends: before Wine's leftovers are stopped below,
# so that Lomiri does not close the app for having no window.
STATE=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/utdeck
# An install script (UTDECK_SETUP_RUN, set by utdeck-compat) is not the game: no file for it.
[ "${UTDECK_SETUP_RUN:-0}" = 1 ] && STATE=/nonexistent
[ "$STATE" != /nonexistent ] && mkdir -p "$STATE" && printf '%s %s %s\n' "$LABEL" "$$" "$UTDECK_FOCUS_FILE" > "$STATE/game.tmp" \
    && mv -f "$STATE/game.tmp" "$STATE/game"
# Stopped by a signal (stage 4.2: Steam's d3ddriverquery64.exe run, label steam-0, left its file
# behind), the file goes too; the app also ignores a file whose pid is not a running game-run.sh.
trap 'steam_cores_back; read -r _ pid _ < "$STATE/game" 2>/dev/null && [ "$pid" = $$ ] && rm -f "$STATE/game"; exit 143' HUP INT TERM
# CPU boost (stage 3.5): UTDECK_BOOST=N (0-1024) sets uclamp_min on the game's threads, so the
# frequency governor picks higher clocks from the CPU's own table; off unless set.
# Stage 6.2: as one floor on the game's own scope (utdeck-compat's) where the kernel applies it: every
# process and thread in the scope from its start, Wine's services too, with one write and no polling or
# root service. A cgroup's floor is capped by every group above it, so each must allow one: the groups
# above the user's own systemd are root's (the OnePlus Ace 5's port sets them to max, its P11), app.slice
# is the user's and is set here (max there boosts nothing by itself: a group's own floor starts at 0). The
# scope gets a CPU weight (the default, 100) at runtime, without which systemd leaves it no cpu controller
# and no floor; while the game runs, the services in app.slice (Steam, the app's helpers) then share the
# CPU as groups. The floor is used only when a process started after it is seen to get it (its
# effective uclamp.min); otherwise utdeck-boost.py, per thread, as before. UTDECK_BOOST_FLOOR=0 (a game's
# utdeck-env) keeps the per-thread way.
boost_floor() {
    [ "${UTDECK_BOOST_FLOOR:-1}" != 0 ] && [ -n "${UTDECK_IN_SCOPE:-}" ] || return 1
    cg=$(cut -d: -f3 /proc/$$/cgroup 2>/dev/null)
    case "$cg" in */"$UTDECK_IN_SCOPE".scope) ;; *) return 1 ;; esac
    sl=${cg%/*} g=${cg%/*}; g=${g%/*}
    while [ -n "$g" ]; do
        [ "$(cat "/sys/fs/cgroup$g/cpu.uclamp.min" 2>/dev/null)" = max ] || return 1
        g=${g%/*}
    done
    echo max > "/sys/fs/cgroup$sl/cpu.uclamp.min" 2>/dev/null || return 1
    systemctl --user set-property --runtime "$UTDECK_IN_SCOPE.scope" CPUWeight=100 2>/dev/null || return 1
    f=$(awk -v u="$1" 'BEGIN { if (u >= 1024) print "max"; else printf "%.2f\n", u * 100 / 1024 }')
    echo "$f" > "/sys/fs/cgroup$cg/cpu.uclamp.min" 2>/dev/null || return 1
    e=$(sh -c 'awk "/^effective uclamp.min/ {print \$4}" /proc/self/sched')
    [ "${e:-0}" -ge $(( $1 * 99 / 100 )) ] || return 1
    echo "boost: uclamp.min $f on the game's scope $UTDECK_IN_SCOPE (effective $e on a new process), no per-thread pass" >> $B.log
}
case "${UTDECK_BOOST:-0}" in
0|'') ;;
*) boost_floor "$UTDECK_BOOST" || { python3 "$W/utdeck-boost.py" "$G" "$UTDECK_BOOST" "$B.log" & BP=$!; } ;;
esac
# Pause (stage 3.6): UTDECK_PAUSE=1 freezes the game's Windows processes while Lomiri's lock screen
# is up, the screen is off or another app is in front, and wakes them on return; off unless set.
[ "${UTDECK_PAUSE:-0}" = 1 ] && { python3 "$W/utdeck-pause.py" "$G" "$B.log" & PP=$!; }
# The volume buttons (stage 7.5, L14): they set the "multimedia" role's volume, which env.sh's PULSE_PROP
# gives the game's connection; a library that makes its streams with a role of its own (OpenAL Soft 1.19.1
# in Steam's Linux runtime blanks it, SDL2 says "game") won over it, and the game played at a fixed 100 %.
# The helper gives such streams of this run's processes the role's volume and mute, and follows them.
# Streams with the role are left alone (Wine's). UTDECK_VOLUME_FOLLOW=0 turns it off for a game.
[ "${UTDECK_VOLUME_FOLLOW:-1}" != 0 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] \
    && { python3 -I "$W/utdeck-volume.py" $$ "$B.log" & VP=$!; }
# Keep-awake (stage 4.7): UTDECK_KEEP_AWAKE=1 keeps the screen on while the game is in front (played
# with a controller, nobody touches the screen, and its timeout turned it off mid-game); not for an
# install script. Released when the game ends, or as soon as this helper ends for any reason.
[ "${UTDECK_KEEP_AWAKE:-0}" = 1 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] && { python3 -I "$W/utdeck-awake.py" game $$ "$B.log" & AP=$!; }
# Steam Input (stage 6.1): hidden Steam sends a controller to the game it believes is in front, and
# learns that from the focused window on its own X display, where no game window ever is; it kept its
# desktop layout, and Tales of Arise (built on Steam Input) got no controller input. The helper keeps
# a focused window there that names the game's process, until the game ends. A Steam game only (Steam
# set DISPLAY and the app id), not an install script; UTDECK_STEAM_FOCUS=0 turns it off for a game.
STEAM_APP=${SteamAppId:-${SteamGameId:-0}}
[ -n "$STEAM_X" ] && [ "$STEAM_APP" != 0 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] && [ "${UTDECK_STEAM_FOCUS:-1}" != 0 ] \
    && { python3 -I "$W/utdeck-steamfocus.py" "$STEAM_APP" $$ "$STEAM_X" "$B.log" & FP=$!; }
# Closed from outside, a Steam Linux game (stage 7.5, L7, 2026-12-02): its processes belong to UTDeck's
# app (DESKTOP_FILE_HINT, above), so when the user closes the app's card Lomiri waits for them before the
# app counts as closed, and holds every new start of UTDeck until then. A Windows game gets a proper
# close from Wine (patch 0019) and is ended below; a Linux game has neither: Desk Job took the close
# without quitting, then hung in its own exit. So while the game runs, the app's process is watched; once
# it is gone, the game's processes (this script's program and everything under it, found by parent pid,
# signalled by pid) get SIGTERM, and whatever is left 10 s later SIGKILL.
CW=
if [ "$MACH" = chain ] && [ -n "${UTDECK_APP_ID:-}" ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ]; then
    app=$(pgrep -x utdeck | head -1)
    if [ -n "$app" ]; then
        ( below() { ps -eo pid=,ppid= | awk -v r="$1" '{ c[$2] = c[$2] " " $1 }
              END { n = split(c[r], q, " "); for (i = 1; i <= n; i++) { print q[i]; m = split(c[q[i]], k, " ")
                    for (j = 1; j <= m; j++) q[++n] = k[j] } }'; }
          while kill -0 $G 2>/dev/null; do
              if ! kill -0 "$app" 2>/dev/null; then
                  echo "closed: UTDeck's app (pid $app) ended while the game ran: its card was closed, so the game is ended ($(date +%T))" >> $B.log
                  kill -TERM $(below $G) 2>/dev/null
                  i=0; while kill -0 $G 2>/dev/null && [ $i -lt 10 ]; do sleep 1; i=$((i + 1)); done
                  left=$(below $G)
                  [ -n "$left" ] && { echo "closed: still running 10 s later, killed:" $left >> $B.log; kill -KILL $left 2>/dev/null; }
                  exit 0
              fi
              sleep 1
          done ) & CW=$!
    fi
fi
# Hidden Steam on the smallest cores while the game runs (stage 6.6, 2026-12-01). Steam's client, its web
# helpers and its X screen took 6.7 % of a core during Stray on the OnePlus Ace 5, on the A720s and the X4
# that the game needs; moved onto the A520s by hand, they took 17.5 % of those slow cores instead, with the
# same frames, no hitch after loading and no sound gap (PulseAudio runs there too; group-cpu.py,
# docs/ut-deck/stage6-roadmap.md, "6.6 and 6.8 reviewed"). The smallest cores are the cpufreq policy whose
# cores have the lowest cpu_capacity, never a phone's name; a phone whose cores are all one size keeps
# Steam where it is. Only where the game runs outside Steam's cgroup (its own scope, stage 6.2), since
# every process of Steam's group is moved, all their threads (taskset -a), Steam's client and the launch
# chain it started the game with too: a process's CPU list reaches only the processes it starts later, and
# the game already runs in its own scope with this script's list (the first version left this script's
# ancestors out, and so Steam's client, the largest part of Steam's load). Each one's own CPU list is kept in
# $B.steam-cores and given back when the game ends (Steam's web helpers set their own, the A720s here),
# before Steam's cloud sync at the end; a process Steam started meanwhile gets every core back.
# UTDECK_STEAM_CORES=0 (a game's utdeck-env) leaves Steam where it is.
steam_cores() {
    [ "${UTDECK_STEAM_CORES:-1}" != 0 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ] && command -v taskset > /dev/null || return 0
    sc_sp=$(pgrep -u "$(id -u)" -x steam | head -1)
    [ -n "$sc_sp" ] || return 0
    sc_sg=/sys/fs/cgroup$(cut -d: -f3 "/proc/$sc_sp/cgroup" 2>/dev/null)
    sc_mg=/sys/fs/cgroup$(cut -d: -f3 /proc/$$/cgroup 2>/dev/null)
    [ "$sc_sg" != "$sc_mg" ] && [ -r "$sc_sg/cgroup.procs" ] || { echo "steam cores: the game runs in Steam's group, Steam left where it is" >> $B.log; return 0; }
    sc_small= sc_smallcap= sc_bigcap=0
    for sc_pol in /sys/devices/system/cpu/cpufreq/policy*; do
        sc_c=$(cut -d' ' -f1 "$sc_pol/related_cpus" 2>/dev/null)
        sc_cap=$(cat "/sys/devices/system/cpu/cpu$sc_c/cpu_capacity" 2>/dev/null)
        [ -n "$sc_cap" ] || continue
        [ "$sc_cap" -gt "$sc_bigcap" ] && sc_bigcap=$sc_cap
        if [ -z "$sc_smallcap" ] || [ "$sc_cap" -lt "$sc_smallcap" ]; then
            sc_smallcap=$sc_cap sc_small=$(tr ' ' ',' < "$sc_pol/related_cpus" | sed 's/,*$//')
        fi
    done
    [ -n "$sc_small" ] && [ "$sc_smallcap" -lt "$sc_bigcap" ] || { echo "steam cores: all cores one size, Steam left where it is" >> $B.log; return 0; }
    : > $B.steam-cores
    sc_n=0
    for sc_p in $(cat "$sc_sg/cgroup.procs") $(pgrep -u "$(id -u)" -x Xvfb) $(steam_screen); do
        sc_l=$(taskset -c -p "$sc_p" 2>/dev/null | sed 's/.*: //') || continue
        [ -n "$sc_l" ] && taskset -a -c -p "$sc_small" "$sc_p" > /dev/null 2>&1 && echo "$sc_p $sc_l" >> $B.steam-cores && sc_n=$((sc_n + 1))
    done
    # the small cores as taskset writes them (0-5 for 0,1,2,3,4,5), to know the processes that inherited them
    STEAM_SMALL=$(taskset -c -p "$sc_sp" 2>/dev/null | sed 's/.*: //')
    echo "steam cores: $sc_n of hidden Steam's processes and its X screen on cpu ${STEAM_SMALL:-$sc_small} (the smallest cores, capacity $sc_smallcap) for the game" >> $B.log
    STEAM_SG=$sc_sg
}
steam_cores_back() {
    [ -s "$B.steam-cores" ] || return 0
    sc_n=0
    while read -r sc_p sc_l; do
        [ -d "/proc/$sc_p" ] && taskset -a -c -p "$sc_l" "$sc_p" > /dev/null 2>&1 && sc_n=$((sc_n + 1))
    done < $B.steam-cores
    # processes Steam started during the game inherited the small cores: every core for them
    sc_m=0 sc_all=$(cat /sys/devices/system/cpu/online 2>/dev/null)
    for sc_p in $(cat "${STEAM_SG:-/nonexistent}/cgroup.procs" 2>/dev/null); do
        grep -q "^$sc_p " $B.steam-cores && continue
        [ "$(taskset -c -p "$sc_p" 2>/dev/null | sed 's/.*: //')" = "${STEAM_SMALL:-}" ] && taskset -a -c -p "$sc_all" "$sc_p" > /dev/null 2>&1 && sc_m=$((sc_m + 1))
    done
    echo "steam cores: $sc_n of Steam's processes back on their own cores$([ $sc_m -gt 0 ] && echo ", $sc_m started during the game on every core")" >> $B.log
    rm -f $B.steam-cores
}
steam_cores
# Steam's memory during a game (stage 5.3): UTDECK_STEAM_RECLAIM=1 (defaults.env; Settings turns it
# off) pushes hidden Steam's own processes, its client and its web helper (the Chromium behind its
# interface, which nobody sees here), out of RAM once the game is up: through /proc/<pid>/reclaim (a
# Qualcomm/Android kernel's per-process reclaim), their pages go to zram (compressed swap in RAM) and
# their file pages are dropped. Measured in Ys IX's town on the Nothing Phone (1): about 360 MB more for
# the game, Steam took back only about 50 MB in 3 minutes on its own, and the game's cloud save at its
# end still uploaded. Not the game, not Wine. Stage 6.2: where the game runs outside Steam's cgroup
# (utdeck-compat starts it in a scope of its own) and that group has memory.reclaim (Linux 5.19 and
# later; the OnePlus Ace 5, whose kernel has no /proc/<pid>/reclaim), the whole group is asked to give
# its memory back instead, its file cache too; otherwise the per-process way, as before. It waits until
# the game's window is in front, and 20 s more, so Steam's work at a game's start (its launch, the
# cloud download) is over; a game that ends first ends it. Also for the user's own games while Steam
# runs in the background.
# Stage 8.8: with Steam on its GPU screen, that X server's own group is asked too, and the GPU memory of
# Steam's processes and of that X server (KGSL's, which memory.reclaim does not reach: Steam's interface
# drawn on the GPU) is pushed out through the port's Performance1 version 3 (P19, GpuBackground): the GPU
# driver puts the memory of each idle process in zram (at most 200 MB a process) and takes it back before
# that process draws again. It stays out until the game ends (GpuForeground below) or this script ends.
# Measured on the OnePlus Ace 5 after Big Picture, Steam's window minimized: 288 of 312 MB within 4 s,
# about 165 MB more free RAM, all back within 2 s of the end (stage8-roadmap.md, "P19 reaches Steam's
# GPU memory").
PF=io.github.alphaliu01.utdeck.Performance1 PFO=/io/github/alphaliu01/utdeck/Performance1
if [ "${UTDECK_STEAM_RECLAIM:-0}" = 1 ] && [ "${UTDECK_SETUP_RUN:-0}" != 1 ]; then
    (
        steam_pids() { pgrep -u "$(id -u)" -f "^$HOME/.local/share/Steam/steamrtarm64/steamwebhelper"; pgrep -u "$(id -u)" -x steam; }
        steam_mb() {   # Steam's processes' share of RAM (PSS), in MB
            t=0
            for p in $(steam_pids); do
                v=$(awk '/^Pss:/{print $2}' /proc/$p/smaps_rollup 2>/dev/null)
                t=$((t + ${v:-0}))
            done
            echo $((t / 1024))
        }
        # gpu_background: Steam's GPU memory out (see above); only processes that have any, only where the
        # port offers it. The call's id in $B.gpu-background, for GpuForeground at the game's end.
        gpu_background() {
            gp=
            for p in $(steam_pids) $(steam_screen); do [ -d "/sys/class/kgsl/kgsl/proc/$p" ] && gp="$gp $p"; done
            [ -n "$gp" ] || return 0
            v=$(busctl --system get-property $PF $PFO $PF Version 2>/dev/null | awk '{print $2}')
            [ "${v:-0}" -ge 3 ] || { echo "steam gpu memory: the port offers no GpuBackground, left as it is" >> $B.log; return 0; }
            kmb() {   # the summed KGSL file of those processes, in MB
                t=0; for p in $gp; do t=$((t + $(cat "/sys/class/kgsl/kgsl/proc/$p/$1" 2>/dev/null || echo 0))); done
                echo $((t / 1048576))
            }
            total=$(( $(kmb gpumem_mapped) + $(kmb gpumem_unmapped) ))
            r=$(busctl --system call $PF $PFO $PF GpuBackground auu $(echo $gp | wc -w) $gp $$ 2>&1) \
                || { echo "steam gpu memory: not pushed out: $r" >> $B.log; return 0; }
            echo "$r" | awk '{print $2}' > $B.gpu-background
            sleep 5   # the service asks the driver again each second while more goes
            echo "steam gpu memory: $(kmb gpumem_reclaimed) of $total MB pushed out, in $(echo "$r" | awk '{print $3}') of Steam's processes" >> $B.log
        }
        i=0
        while [ "$(cat "$UTDECK_FOCUS_FILE" 2>/dev/null)" != 1 ]; do
            kill -0 $G 2>/dev/null || exit 0
            i=$((i + 1)); [ $i -ge 600 ] && exit 0   # never in front within 10 minutes: left as it is
            sleep 1
        done
        sleep 20
        kill -0 $G 2>/dev/null || exit 0
        [ -n "$(steam_pids)" ] || exit 0   # Steam not running (an own game, Steam off)
        # Steam's cgroup, when the game is not in it and it can be asked to give memory back.
        sp=$(pgrep -u "$(id -u)" -x steam | head -1)
        sg=/sys/fs/cgroup$(cut -d: -f3 "/proc/$sp/cgroup" 2>/dev/null)
        mg=/sys/fs/cgroup$(cut -d: -f3 /proc/$$/cgroup 2>/dev/null)
        if [ -n "$sp" ] && [ "$sg" != "$mg" ] && [ -w "$sg/memory.reclaim" ] && [ -r "$sg/memory.current" ]; then
            mb() { echo $(( $(cat "$1" 2>/dev/null || echo 0) / 1048576 )); }
            before=$(mb "$sg/memory.current") swap0=$(mb "$sg/memory.swap.current") t0=$(date +%s)
            # As much as the group holds: what the kernel cannot reclaim stays (the write then fails).
            echo "$(cat "$sg/memory.current")" > "$sg/memory.reclaim" 2>/dev/null
            echo "steam memory: Steam's group (${sg##*/}) $before MB -> $(mb "$sg/memory.current") MB in RAM, swap $swap0 -> $(mb "$sg/memory.swap.current") MB, in $(( $(date +%s) - t0 )) s" >> $B.log
            xp=$(steam_screen)
            xg=/sys/fs/cgroup$(cut -d: -f3 "/proc/$xp/cgroup" 2>/dev/null)
            if [ -n "$xp" ] && [ "$xg" != "$sg" ] && [ "$xg" != "$mg" ] && [ -w "$xg/memory.reclaim" ]; then
                before=$(mb "$xg/memory.current")
                echo "$(cat "$xg/memory.current")" > "$xg/memory.reclaim" 2>/dev/null
                echo "steam memory: its screen's group (${xg##*/}) $before MB -> $(mb "$xg/memory.current") MB in RAM" >> $B.log
            fi
            gpu_background
            exit 0
        fi
        before=$(steam_mb) n=0
        for p in $(steam_pids); do
            echo all > /proc/$p/reclaim 2>/dev/null && n=$((n + 1))
        done
        if [ $n -gt 0 ]; then
            echo "steam memory: $n of Steam's processes pushed out of RAM, $before MB -> $(steam_mb) MB" >> $B.log
        else
            echo "steam memory: this kernel has no /proc/<pid>/reclaim, Steam left as it is" >> $B.log
        fi
        gpu_background
    ) &
    RP=$!
fi
# Install scripts (stage 4.3): a Visual C++ installer that logged its exit but never ends is ended
# (utdeck-setupwatch.py), so the install script and the game's first launch go on.
[ "${UTDECK_SETUP_RUN:-0}" = 1 ] && python3 "$W/utdeck-setupwatch.py" "$G" "$B.log" &
wait $G
rc=$?
# A program that restarts itself (stage 4.5: wiliwili after its language was changed) ends its first
# process while a new one runs on in the same prefix: the game is followed until no Windows program of
# this prefix runs any more. Wine's own background programs, Steam's launcher and crash reporters do not
# count. A Windows program's name is looked for in its process name and the first two words of its
# command line, whichever ends in .exe: the kernel cuts process names to 15 characters (3DMark's
# "3DMark_11_v103_installer.exe" is "3DMark_11_v103_", its command line names it), while a 64-bit
# program's command line can start with Wine's loader (wiliwili's process name names it).
# Only programs started at most 15 s before the first process ended, or later, are the game going on:
# a restart starts its new process as the old one ends, while a service or helper started long before,
# as the game ran (3DMark 11's SystemInfo service FMSISvc.exe and its hardware scan fmsiscan.exe, stage
# 4.5), is not the game. Their parent cannot tell: Wine starts Windows programs detached (systemd).
# And a game the user swiped away (Wine patch 0019's .closed file) is not followed at all: whatever of
# its prefix is left is ended, as the starting page's "End the game" does.
TICKS=$(getconf CLK_TCK)
ended_at=$(( $(cut -d. -f1 /proc/uptime) - 15 ))
prefix_program() {
    for p in /proc/[0-9]*; do
        c=
        for n in "$(cat "$p/comm" 2>/dev/null)" $({ tr '\0' '\n' < "$p/cmdline" | head -2 | tr ' ' '?'; } 2>/dev/null); do
            n=${n##*\\}; n=${n##*/}
            case "$n" in *.exe|*.EXE) c=$n; break ;; esac
        done
        [ -n "$c" ] || continue
        case "$c" in
        services.exe|winedevice.exe|plugplay.exe|svchost.exe|explorer.exe|rpcss.exe|tabtip.exe|conhost.exe) continue ;;
        start.exe|wineboot.exe|winemenubuilder.exe|rundll32.exe|steam.exe|UnityCrashHandler64.exe|UnityCrashHandler32.exe|iscriptevaluator.exe) continue ;;
        *.exe|*.EXE) ;;
        *) continue ;;
        esac
        # Its start, in s since boot: field 22 of stat, counted after the name in parentheses (a name
        # may hold spaces).
        start=$({ sed 's/.*) //' "$p/stat" | awk -v t="$TICKS" '{print int($20 / t)}'; } 2>/dev/null)
        [ -n "$start" ] && [ "$start" -ge "$ended_at" ] || continue
        { tr '\0' '\n' < "$p/environ"; } 2>/dev/null | grep -qxF "WINEPREFIX=$WINEPREFIX" && { echo "${p#/proc/} $c"; return; }
    done
}
followed=
if [ $NATIVE = 0 ] && [ -f "$UTDECK_FOCUS_FILE.closed" ]; then
    echo "the first process ended ($rc) after the game was closed from outside: the rest of its prefix is ended" >> $B.log
    wineserver -k 2>/dev/null
fi
while [ $NATIVE = 0 ] && next=$(prefix_program) && [ -n "$next" ]; do
    [ -z "$followed" ] && echo "the first process ended ($rc), followed on: ${next#* } (pid ${next%% *})" >> $B.log
    followed=1
    sleep 2
done
# The game's process has ended: the app's library comes back (only if the file is still this run's).
read -r _ pid _ < "$STATE/game" 2>/dev/null && [ "$pid" = $$ ] && rm -f "$STATE/game"
# Steam's GPU memory back in (stage 8.8), before its interface can be shown again.
[ -s $B.gpu-background ] && busctl --system call $PF $PFO $PF GpuForeground u "$(cat $B.gpu-background)" > /dev/null 2>&1 \
    && echo "steam gpu memory: back in" >> $B.log
steam_cores_back   # before Steam's cloud sync, which starts when this script ends
[ -n "${AP:-}" ] && kill $AP 2>/dev/null   # the screen's own timeout applies again
[ -n "${RP:-}" ] && kill $RP 2>/dev/null   # Steam's memory helper, if it still waits
[ -n "${FP:-}" ] && kill $FP 2>/dev/null   # Steam back to its desktop layout (the helper logs it)
[ -n "${CW:-}" ] && kill $CW 2>/dev/null   # the close watcher of a Steam Linux game
[ -n "${VP:-}" ] && kill $VP 2>/dev/null   # the volume follower
[ -n "${BP:-}" ] && wait $BP   # its summary line, within 2 s of the game's end
[ -n "${PP:-}" ] && wait $PP
# Every frame of the run, summed up (stage 6.1, F14): a runtime without patch 0031 writes none.
ls $B.frametimes.* > /dev/null 2>&1 && python3 $W/frametimes.py $B --short >> $B.log 2>&1
echo "exit $rc" >> $B.log
kill $S
# The virtual pad goes with the game (stage 8.1), not up to a second later when the helper notices.
[ -n "$IP" ] && kill $IP 2> /dev/null
# End Wine's background processes too: Lomiri considers the app running until they are gone.
[ $NATIVE = 0 ] && wineserver -k
# fsync's shared memory (stage 6.4): Proton's wineserver keeps its waits in /dev/shm/wine-<inode of the
# prefix, hex>-fsync and removes it when it exits normally; after the kill above it may not get to. Once
# this prefix's server is gone (at most 10 s), a file left behind is removed. Hangover's Wine has no fsync.
if [ $NATIVE = 0 ] && [ "${WINEFSYNC:-0}" = 1 ] && timeout 10 wineserver -w 2> /dev/null; then
    ino=$(stat -c %i "$WINEPREFIX" 2> /dev/null) && rm -f "/dev/shm/wine-$(printf %x "$ino")-fsync"
fi
# The run's own small files (stage 6.8): the focus file, its .closed note and the overlay's settings were
# only needed while the game ran; the log, sensors, frames and frame times stay.
rm -f "$UTDECK_FOCUS_FILE" "$UTDECK_FOCUS_FILE.closed" "$B.overlay.conf" "$B.menu" "$B.menu.lock"
[ $NATIVE = 0 ] && timeout 10 wineserver -w 2> /dev/null; clean_fex_stats
exit $rc
