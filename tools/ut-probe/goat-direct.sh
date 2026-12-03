#!/bin/sh
# Test (stage 7.5, L13): Goat Simulator's Linux build directly under Steam's FEX (no Steam container),
# the usual way or with FEX's GL thunk, MangoHud logging the frame rate to /tmp/mh-goat-MODE/.
#   goat-direct.sh off|gl
mode=$1
GAME=/home/phablet/.local/share/Steam/steamapps/common/GoatSimulator
L=$(readlink -f /home/phablet/utdeck-probe/wine/runtime)/lib/gpu/layers
rm -rf /tmp/mh-goat-$mode; mkdir -p /tmp/mh-goat-$mode
cat > /tmp/mh-goat-$mode.conf <<CONF
legacy_layout=0
fps
frametime
cpu_stats
gpu_stats
position=top-left
offset_x=100
output_folder=/tmp/mh-goat-$mode
autostart_log=1
CONF
export MANGOHUD=1 MANGOHUD_CONFIGFILE=/tmp/mh-goat-$mode.conf VK_LOADER_LAYERS_ENABLE='*MANGOHUD*'
export SteamAppId=265930 SteamGameId=265930 vblank_mode=0
[ "$mode" = gl ] && export VK_ADD_LAYER_PATH=$L
# The port's performance hold, as game-run.sh asks it for every game (the clock caps lifted, the port's
# default thermal level), for as long as this process (exec'd into FEX below) lives.
busctl --system call io.github.alphaliu01.utdeck.Performance1 /io/github/alphaliu01/utdeck/Performance1 \
    io.github.alphaliu01.utdeck.Performance1 Hold uu 0 $$ > /tmp/mh-goat-$mode/hold.txt 2>&1
cd "$GAME"
XLIB=$GAME/Binaries/linux-amd64 exec sh "$(dirname "$0")/fexthunk.sh" $mode "$GAME/Binaries/linux-amd64/GoatGame"
