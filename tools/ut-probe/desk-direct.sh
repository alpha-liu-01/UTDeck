#!/bin/sh
# Test (stage 7.5, L13): Aperture Desk Job's Linux build directly under Steam's FEX (no Steam container),
# the usual way or with FEX's Vulkan thunk, MangoHud logging every frame to /tmp/mh-desk-MODE/.
#   desk-direct.sh off|vk
# As game/deskjob.sh starts it (its bin folder on the library path, its limits), plus scout's libpng12,
# which the game's bundled pango needs (Steam adds scout's libraries; here only that one, by a link).
# Hidden Steam must run (the game's Steam login). No controller: the game reads controllers only
# through Steam Input, which a direct start does not have.
mode=$1
GAME="/home/phablet/.local/share/Steam/steamapps/common/Aperture Desk Job/game"
SCOUT=/home/phablet/.local/share/Steam/steamapps/common/SteamLinuxRuntime/steam-runtime/lib/x86_64-linux-gnu
L=$(readlink -f /home/phablet/utdeck-probe/wine/runtime)/lib/gpu/layers
rm -rf /tmp/mh-desk-$mode /tmp/desk-scout; mkdir -p /tmp/mh-desk-$mode /tmp/desk-scout
ln -s "$SCOUT/libpng12.so.0" /tmp/desk-scout/libpng12.so.0
cat > /tmp/mh-desk-$mode.conf <<CONF
legacy_layout=0
fps
frametime
cpu_stats
gpu_stats
position=top-left
offset_x=100
output_folder=/tmp/mh-desk-$mode
autostart_log=1
CONF
export MANGOHUD=1 MANGOHUD_CONFIGFILE=/tmp/mh-desk-$mode.conf VK_LOADER_LAYERS_ENABLE='*MANGOHUD*'
export SteamAppId=1902490 SteamGameId=1902490 SDL_VIDEODRIVER=x11 SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0
[ "$mode" != off ] && export VK_ADD_LAYER_PATH=$L
# The port's performance hold, as game-run.sh asks it, while this process (exec'd into FEX) lives.
busctl --system call io.github.alphaliu01.utdeck.Performance1 /io/github/alphaliu01/utdeck/Performance1 \
    io.github.alphaliu01.utdeck.Performance1 Hold uu 0 $$ > /tmp/mh-desk-$mode/hold.txt 2>&1
cd "$GAME"
ulimit -n 2048
ulimit -Ss 1024
XLIB="$GAME/bin/linuxsteamrt64:/tmp/desk-scout" exec sh "$(dirname "$0")/fexthunk.sh" $mode "$GAME/bin/linuxsteamrt64/deskjob" -threads 6
