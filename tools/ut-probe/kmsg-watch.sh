#!/bin/sh
# UTDeck: keeps the kernel log for longer than the kernel does. Read-only. On the OnePlus Ace 5 the
# kernel's ring buffer holds only about 4 minutes (the charger driver logs several lines a second), and
# /dev/kmsg is root's, so `dmesg -w` cannot follow it as phablet. This reads `dmesg` every 3 s and
# appends the lines newer than the last one kept to /tmp/utdeck-69/kmsg-<time>.log, with a line
# "# gap" if lines were lost in between (the ring wrapped). Ends after MINUTES (default 60). On the phone:
#   setsid nohup sh kmsg-watch.sh [MINUTES] > /dev/null 2>&1 < /dev/null &
D=/tmp/utdeck-69
mkdir -p $D
O=$D/kmsg-$(date +%H%M%S).log
end=$(( $(date +%s) + ${1:-60} * 60 ))
last=0
while [ "$(date +%s)" -lt $end ]; do
    last=$(dmesg | awk -v l="$last" -v o="$O" '
        { t = $0; sub(/^\[ */, "", t); sub(/\].*/, "", t); t += 0 }
        NR == 1 && l > 0 && t > l { print "# gap: the ring wrapped, lines lost before " t >> o }
        t > l { print >> o; n = t }
        END { print (n > 0 ? n : l) }')
    sleep 3
done
echo "# ended $(date +%H:%M:%S)" >> $O
