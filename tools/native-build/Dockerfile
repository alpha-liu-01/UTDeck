# Cross-build environment for native Linux ARM64 programs on Ubuntu Touch 24.04-2.x (stage 7.2): the Mesa
# image's setup (amd64 host, arm64 libraries from Ubuntu noble's ports and UBports 24.04-2.x, the archives
# the phone uses) plus the development files of what the programs link against. First user: wiliwili
# (tools/native-build/build-wiliwili.sh).
#
# Build:  docker build -t utdeck-native-cross tools/native-build   (needs utdeck-mesa-cross: tools/mesa-build)

FROM utdeck-mesa-cross

ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8

# mpv: the runtime package and only the files of libmpv-dev (its headers, pkg-config file and link), unpacked:
# installing libmpv-dev:arm64 pulls the development packages of GLib and Vulkan, which want an arm64
# Python that cannot sit beside the host's.
RUN apt-get update && apt-get install -y --no-install-recommends \
      cmake patchelf \
      libmpv2:arm64 libcurl4-openssl-dev:arm64 libwebp-dev:arm64 libssl-dev:arm64 libdbus-1-dev:arm64 \
      libwayland-dev:arm64 libxkbcommon-dev:arm64 libegl-dev:arm64 libgles-dev:arm64 libdecor-0-dev:arm64 \
      libx11-dev:arm64 libxrandr-dev:arm64 libxinerama-dev:arm64 libxcursor-dev:arm64 libxi-dev:arm64 \
 && cd /tmp && apt-get download libmpv-dev:arm64 && dpkg-deb -x libmpv-dev_*_arm64.deb / && rm libmpv-dev_*.deb \
 && rm -rf /var/lib/apt/lists/*
