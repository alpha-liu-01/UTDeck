# UTDeck: MangoHud's settings for one game run (stage 5.1 and 5.2), sourced by game-run.sh, which writes them
# at the start, and by menu-action.sh, which writes them again when the in-game menu (stage 8.2) changes the
# overlay or the frame limit; MangoHud rereads the file when it changes (inotify, also after a rename).
#
#   overlay_conf OVERLAY POSITION LIMIT FPS     the file's text on stdout
#
# OVERLAY: off, fps, frametime or full; POSITION: top-left, top-center or top-right; LIMIT: the limit as
# set (off or a whole number, for the header line); FPS: the limit as MangoHud gets it (the display
# service's exact cap, such as 45.0658) or off. UTDECK_OVERLAY_EXTRA (the environment): more of
# MangoHud's options, one per word, shown with the overlay. legacy_layout=0 shows exactly the listed
# items, in that order. With the overlay off MangoHud is loaded hidden (no_display: about 0.06 ms a
# picture), for the limit or the in-game menu. Left and right sit 100 pixels in from the side, clear of
# the screen's rounded corners: MangoHud adds offset_x in every position, so the right side takes a
# negative one (MangoHud reads it with strtol, and the sign survives its unsigned type: GCC converts
# modulo, checked on the phone), and keeps its own 10-pixel margin there (-90 is 100 in all). The limit
# sleeps before the picture is handed over (fps_limit_method=early; stage 5.2's measurements). Left out
# of the overlay on purpose: the CPU power line (a phone has no source for it) and the VRAM lines (a
# phone's GPU shares its memory).
overlay_conf() {
    oc_overlay=$1 oc_pos=$2 oc_limit=$3 oc_fps=$4
    case "$oc_pos" in top-left) oc_side=100 ;; top-right) oc_side=-90 ;; top-center) oc_side=0 ;; *) oc_pos=top-left oc_side=100 ;; esac
    echo "# UTDeck: the performance overlay ($oc_overlay, $oc_pos) and the frame rate limit ($oc_limit) for this run, written by game-run.sh (again by the in-game menu)"
    echo "legacy_layout=0"
    if [ "$oc_overlay" = off ]; then
        echo "no_display=1"
    else
        echo "position=$oc_pos"
        echo "offset_x=$oc_side"
        echo "background_alpha=0.4"
    fi
    case "$oc_overlay" in
    fps) printf '%s\n' fps fps_only ;;
    frametime) printf '%s\n' fps frametime frame_timing ;;
    full) printf '%s\n' fps frametime frame_timing cpu_stats cpu_temp cpu_mhz gpu_stats gpu_temp \
              gpu_core_clock ram battery battery_watt throttling_status ;;
    esac
    # More of MangoHud's options for this game (stage 6.8, a game's advanced settings), one per word, e.g.
    # UTDECK_OVERLAY_EXTRA=fex_stats (FEX's statistics, with FEX_PROFILESTATS=1).
    if [ "$oc_overlay" != off ]; then
        for oc_o in ${UTDECK_OVERLAY_EXTRA:-}; do echo "$oc_o"; done
    fi
    if [ "$oc_fps" != off ]; then
        echo "fps_limit=$oc_fps"
        echo "fps_limit_method=early"
    fi
}
