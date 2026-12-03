#!/bin/sh
# Builds UTDeck's X11 test programs for the phone (ARM64, against the phone's own X libraries), in the
# native cross-build image (tools/native-build: docker build -t utdeck-native-cross tools/native-build).
#   tools/ut-probe/x11/build.sh   -> build/x11/inputtest-x11
set -eu
REPO_DIR=$(cd "$(dirname "$0")/../../.." && pwd)
mkdir -p "$REPO_DIR/build/x11"
docker run --rm -u "$(id -u):$(id -g)" -v "$REPO_DIR:/w" utdeck-native-cross \
    aarch64-linux-gnu-gcc -O2 -Wall -Wextra -o /w/build/x11/inputtest-x11 /w/tools/ut-probe/x11/inputtest-x11.c \
    -lXi -lX11 -lm
file "$REPO_DIR/build/x11/inputtest-x11"
