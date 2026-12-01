#!/bin/sh
# UTDeck stage 6.9: while a game runs through game-run.sh, reads once a second the vendor's clock caps
# (/proc/sys/walt/sched_fmax_cap, one value per CPU cluster, and the partial halt cap), the skin
# temperature and the thermal level the port's Performance1 service has in force. Read-only; for phones
# with WALT and the service (the OnePlus Ace 5). On the phone, before the game is started:
#   setsid nohup sh caps-watch.sh > /dev/null 2>&1 < /dev/null &
# One log per game-run.sh in /tmp/utdeck-69/caps-<time>.log. It keeps waiting for the next one, since
# Steam can start a short game-run.sh of its own before the game (seen 2026-11-30: 6 s, then the game),
# and ends after 30 minutes with none.
D=/tmp/utdeck-69
mkdir -p $D
for z in /sys/class/thermal/thermal_zone*; do
    [ "$(cat $z/type)" = skin-msm-therm ] && S=$z/temp
done
PF=io.github.alphaliu01.utdeck.Performance1
PFO=/io/github/alphaliu01/utdeck/Performance1
idle=0
while [ $idle -lt 1800 ]; do
    if ! pgrep -f "[g]ame-run.sh" > /dev/null; then
        sleep 1; idle=$((idle + 1)); continue
    fi
    idle=0
    O=$D/caps-$(date +%H%M%S).log
    while pgrep -f "[g]ame-run.sh" > /dev/null; do
        # the level only while a game runs: reading it also starts the service (D-Bus activation)
        echo "$(date +%H:%M:%S) $(tr '\t' ' ' < /proc/sys/walt/sched_fmax_cap)" \
            "halt $(cat /proc/sys/walt/sched_max_freq_partial_halt) skin ${S:+$(cat $S)}" \
            "level $(busctl --system get-property $PF $PFO $PF Level 2> /dev/null | cut -d' ' -f2)" >> $O
        sleep 1
    done
    echo "$(date +%H:%M:%S) game-run.sh ended" >> $O
done
