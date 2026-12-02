# wiliwili on Ubuntu Touch (native Linux ARM64)

wiliwili is a third-party video client for Bilibili with gamepad controls
([xfangfang/wiliwili](https://github.com/xfangfang/wiliwili), GPL-3.0). UTDeck builds it from source as
a native Linux ARM64 program for Ubuntu Touch 24.04: first as one of stage 7's test programs
([stage7-roadmap.md](stage7-roadmap.md), step 7.2), and, per the maintainer (2026-12-01), later as an
Ubuntu Touch click app of its own. This file keeps what that needs in one place.

Terms:
- *click* = Ubuntu Touch's app package (installed from the OpenStore).
- *EGL* = the layer between OpenGL and the window system; the phone registers two EGL drivers: libhybris
  (the Android Adreno driver, used by Lomiri's own apps) and Ubuntu's Mesa (no GPU driver of its own on
  this phone). UTDeck's runtime brings a third, its own Mesa: zink (OpenGL on Vulkan) on Turnip (the open
  Vulkan driver for Adreno).
- *RPATH/RUNPATH* = the folders a program searches first for its libraries, written into the program.

## Why a build from source

wiliwili's own Linux ARM64 builds (v1.6.0) are two flatpaks (OpenGL and OpenGL ES 2) and an AppImage and
`.deb` built for Ubuntu 18.04 on the Nintendo Switch. Ubuntu Touch has no flatpak (and a flatpak also
needs its freedesktop runtime); the Switch `.deb` needs OpenSSL 1.1, libwebp 6 and FFmpeg 4's libraries,
none of which Ubuntu 24.04 has.

## Building

```sh
docker build -t utdeck-mesa-cross tools/mesa-build      # once, if not there
docker build -t utdeck-native-cross tools/native-build  # once
tools/native-build/phone-libs.sh                       # the phone's library names (one phone on adb)
tools/native-build/build-wiliwili.sh gles3             # or gl3
```

- Source: wiliwili v1.6.0, pinned by commit (`88e5876b`), with its submodules (borealis, its UI library,
  carries a modified GLFW).
- Options, as wiliwili's flatpak recipe (`.flatpak-manifest.yml`): `PLATFORM_DESKTOP`, GLFW with Wayland
  and X11 (its video code includes both GLFW native headers; on the phone GLFW picks Wayland), `USE_EGL`,
  the system's curl, a unity build. The variant picks OpenGL ES 3 (`gles3`) or desktop OpenGL 3 (`gl3`).
- Against Ubuntu noble's arm64 libraries with UBports 24.04-2.x's (the phone's own archives). mpv comes
  from Ubuntu's `libmpv2` (0.37; wiliwili checks the API version at run time and uses newer features
  only when there). Only `libmpv-dev`'s files are unpacked, not installed (it pulls development packages
  that want an arm64 Python beside the host's).
- Output, `build/native/wiliwili-linux-arm64-<variant>/`: `bin/wiliwili` (stripped; its RUNPATH
  `$ORIGIN/../lib`, set with `patchelf` after the link), `resources/` (wiliwili reads it from the
  current folder), `lib/` and `run.sh` (starts it from its folder).
- Bundled (`lib/`, listed in `lib/BUNDLED`): only what the phone lacks, found by following the program's
  library needs and comparing with `phone-libs.txt`: 39 libraries, 46 MB of 66 MB (mpv, libplacebo,
  FFmpeg's format, filter, device, scaling and postprocessing parts, and what they pull in: Lua, mujs,
  libass's helpers, libbluray, libarchive, zimg, rubberband, and FFmpeg's filter dependencies such as
  pocketsphinx, fftw, BLAS and LAPACK). The phone already has FFmpeg 6.1's codecs, curl, WebP, OpenSSL 3,
  Wayland, EGL and libass. Nothing that talks to the GPU is bundled.

## Running (checked on the OnePlus Ace 5, 2026-12-01)

| GPU route | Environment | Result |
| --- | --- | --- |
| libhybris (the phone's default EGL driver) | none, and with Ubuntu Touch's `LD_PRELOAD=/usr/lib/aarch64-linux-gnu/libtls-padding.so` (every app gets it: room for the Android libraries' thread-local storage) | crashes at start (SIGSEGV), after libhybris's note that the old Android allocator (`gralloc.default.so`, hidden by the port behind `/dev/null`) cannot load. Open |
| UTDeck's Mesa: zink on Turnip | `LD_LIBRARY_PATH=<runtime>/lib/gpu/gl:<runtime>/lib/gpu/loader`, `VK_DRIVER_FILES=<runtime>/lib/gpu/vulkan/icd.json`, `__EGL_VENDOR_LIBRARY_FILENAMES=<runtime>/lib/gpu/gl/egl_vendor.json`, `MESA_LOADER_DRIVER_OVERRIDE=zink` (as `wine-env.sh`) | **runs**: 180 MB, 26 threads; touch and the controller work; a video plays with sound (the maintainer); about 75 fps with the default display wait, about 180 fps without it (`MESA_VK_WSI_PRESENT_MODE=mailbox`, `vblank_mode=0`, as `game-run.sh` gives games), against about 230 for the Windows ARM64 build on the same page |

Started for the tests from adb in the user's systemd (`systemd-run --user`, `WAYLAND_DISPLAY=wayland-0`),
from a test folder (`~/utdeck-probe/native/wiliwili-gles3`). libdecor (window decorations) finds no
plugin and draws none, harmless. wiliwili's hardware decoding setting is off by default (to test later:
the phone's hardware decoders through mpv, H.264, H.265 and AV1).

Why the native build draws fewer frames than the Windows ARM64 one: the Windows build goes Direct3D 11,
DXVK, Vulkan, Turnip; the native one OpenGL ES, zink, Vulkan, Turnip, and zink's translation of OpenGL
into Vulkan is the heavier of the two here. The phone's own GLES driver (libhybris) would leave that layer
out, once it starts. With the display wait (the right default for a video app) 75 fps on a 60/90/120 Hz
panel suggests frames missing refreshes: to look at before a click (zink's presentation through Turnip on
Lomiri). Power not compared yet: Steam was downloading BeamNG.drive on the small cores at the time.

## For a click (later)

- **The GPU route without UTDeck's runtime**: a click cannot rely on UTDeck's Mesa being installed. Either
  libhybris's crash is solved (the phone's own driver, the way Lomiri's apps draw), or the click brings
  zink and Turnip itself (about 30 MB of Mesa), as UTDeck's runtime does.
- **Size**: 66 MB now; the bundle can shrink (FFmpeg's filter dependencies are pulled in by
  `libavfilter`, which mpv links; an mpv built with fewer features needs fewer of them).
- **Confinement**: network, audio, video files, and the gamepad (input devices) as policy groups; whether
  it can be confined or needs to be unconfined like UTDeck is to be checked.
- **Licences**: GPL-3.0 (wiliwili), with the bundled libraries' licences and source links.

## Events

- 2026-12-01: built (the gles3 variant) and run on the Ace 5 through UTDeck's Mesa; libhybris crashes.
  The maintainer: keep it documented, it becomes a click later.
- 2026-12-01: touch, controller, video with sound confirmed by the maintainer; 75 fps with the display
  wait, about 180 fps without it (the Windows ARM64 build about 230: zink's extra translation).
- 2026-12-01: added to UTDeck's library as one of the user's own programs (app 0.3.74, from
  `Documents/UTDeck/Games/wiliwili-linux-arm64`): runs through UTDeck's Mesa with the overlay; about 75 fps
  with its vsync (Lomiri's late frame callback, UTDeck's stage 6.3 F12); a frame limit paces it evenly.
