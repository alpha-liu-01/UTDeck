#!/bin/sh
# UTDeck: Lomiri's resources every 30 s, to see which activity makes them grow (2026-11-30: after
# hours of games, Lomiri began to compose Wayland clients' frames without their picture, the
# wallpaper showing through, until it was restarted; its GPU mappings had grown from 200 to 450).
# Read-only. One line per sample in /tmp/utdeck-69/lomiri-<time>.log: Lomiri's pid (a restart shows
# as a new one), its memory maps, the GPU (kgsl) maps among them, the GPU memory the driver counts
# for it, its dma-buf and all open files, its resident memory and threads, and whether a game runs.
# Ends after MINUTES (default 240). On the phone:
#   setsid nohup sh lomiri-watch.sh [MINUTES] > /dev/null 2>&1 < /dev/null &
D=/tmp/utdeck-69
mkdir -p $D
O=$D/lomiri-$(date +%H%M%S).log
end=$(( $(date +%s) + ${1:-240} * 60 ))
echo "# time pid maps kgsl_maps kgsl_bytes dmabuf_fds fds rss_kB threads game" >> $O
while [ "$(date +%s)" -lt $end ]; do
    p=$(pgrep -x lomiri | head -1)
    if [ -n "$p" ]; then
        game=$(ls -d /sys/fs/cgroup/user.slice/*/*/app.slice/utdeck-game-*.scope 2> /dev/null | head -1)
        echo "$(date +%H:%M:%S) $p $(wc -l < /proc/$p/maps) $(grep -c kgsl /proc/$p/maps)" \
            "$(cat /sys/class/kgsl/kgsl/proc/$p/kernel 2> /dev/null)" \
            "$(ls -l /proc/$p/fd 2> /dev/null | grep -c dmabuf) $(ls /proc/$p/fd 2> /dev/null | wc -l)" \
            "$(awk '/^VmRSS/ { print $2 }' /proc/$p/status) $(ls /proc/$p/task | wc -l)" \
            "${game:+$(basename $game .scope)}" >> $O
    fi
    sleep 30
done
echo "# ended $(date +%H:%M:%S)" >> $O
