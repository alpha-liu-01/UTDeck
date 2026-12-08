# X11 with the GPU: what the port's P7 makes possible

Written 2026-12-02, after giuliac-ut's commit `c761e81` ("X11 support from UTDeck P7"). It says what
UTDeck can now offer on a port that carries this work, what each kind of program still needs from
UTDeck, and what Steam itself could gain. Nothing here has run in a game yet: the parts marked
*expected* come from reading the code (Mesa 26.3.1 as UTDeck builds it, the port's Xwayland), and each
has a test in the order at the end.

Every path (Windows and Linux, Wayland and X11), its copies per frame and the ways to cut them are
listed in [graphics-paths.md](graphics-paths.md).

## Terms

- *X11* = the older Linux window system; *Xwayland* = an X11 server that runs as a Wayland client, so
  X11 programs show on Lomiri. *Rootless* = each X11 window becomes its own window on Lomiri (Lomiri's
  `:0` works this way); *rootful* = the whole X11 screen is one window.
- *dma-buf* = a kernel handle to a buffer that one process or driver can pass to another.
  *gralloc* = Android's buffer allocator; its buffers are dma-bufs plus a small description.
- *DRI3* = the X11 extension through which a program hands its GPU buffers to the X server as pixmaps
  (X11's images), with no copy. *Present* = the extension that shows such a pixmap in a window.
- *glamor* = the part of the X server that draws with OpenGL; here through libhybris on the vendor's
  Adreno driver.
- *Flip* = the server hands the program's own buffer to the compositor instead of copying it into the
  window's buffer. *Zero-copy* below means: no copy by the CPU, and with a flip no copy by the GPU
  either.
- *Fence* = a marker the GPU signals when a piece of work is finished. *Implicit sync* = the kernel
  attaches fences to a shared buffer, so whoever reads it next waits by itself.
- *Kopper* = how zink (OpenGL on Vulkan) shows its pictures: through Vulkan's own window system code.

## What the port did, and what was checked here

giuliac-ut built Ubuntu's own Xwayland (23.2.6, the installed package's source) with a glamor backend
for libhybris and standard DRI3, and turned off the CPU-only `-shm` mode that UBports' wrapper adds on
hybris phones (`XwaylandShm: false` in the deviceinfo). In its image `612d5204...`. Details:
[stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P7, and the port's
`docs/stage3-display-performance.md`, items 19 and 20.

- X11's own drawing (windows, 2D) now runs on the GPU.
- DRI3 1.2 takes a program's buffer from `/dev/dma_heap/system` with no copy, if it is linear and its
  row length is the width padded to 64 pixels (the vendor driver's own rule; anything else would make
  the GPU write outside the buffer, so it is refused).
- Mir starts Xwayland on the first connection to `:0` and it then runs until Lomiri stops. A program
  only has to connect to `:0`.

Read on the Ace 5 (2026-12-02, read only, 8 minutes after a boot): `/usr/bin/Xwayland` is the image's
build (`6fe3d315...`), running as `Xwayland :0 -rootless -listen ... -wm ... -terminate` without
`-shm`, with 40 KGSL mappings (it draws on the GPU); the deviceinfo has `XwaylandShm: false`.

Checked in UTDeck's Mesa source (26.3.1 with its patches), the client side the port asked about:
- Turnip on KGSL allocates its shareable images from `/dev/dma_heap/system` and exports them as
  dma-bufs (`tu_knl_kgsl.cc`: `bo_init_new_dmaheap`, `kgsl_bo_export_dmabuf`), the very buffers the
  port's probe tested. It offers `VK_EXT_external_memory_dma_buf` and format modifiers.
- With DRI3 1.2 and Present 1.2, Mesa's X11 swapchain asks the server for modifiers, gets LINEAR only,
  and lays its images out with Turnip's default 64-pixel rule: the row length the server accepts.
- `DRI3Open` fails on purpose (no DRM device); Mesa then assumes the server is on its own GPU
  (`wsi_x11_check_dri3_compatible`).

This holds only on giuliac-ut. A port without this Xwayland still offers no DRI3, so UTDeck decides by
the X server's extension list (DRI3 offered or not), never by the phone's name.

## How a frame would reach the screen

| Path | Copies per frame |
| --- | --- |
| X11 before P7 (Mesa's CPU path, `MESA_VK_WSI_DEBUG=sw`) | the GPU's picture read back by the CPU, sent through the X socket, drawn by Xwayland on the CPU, sent to Lomiri as shared memory |
| Wayland today (UTDeck's Mesa patch, `android_wlegl`) | one GPU copy: Turnip blits its picture into a gralloc buffer Lomiri gave it |
| X11 with P7, a window | one GPU copy: glamor copies the game's pixmap into the window's gralloc buffer |
| X11 with P7, a fullscreen game with transparency (depth 32; *expected*) | none: a flip hands the game's own buffer to Lomiri as an `android_wlegl` buffer |
| X11 with P7, a fullscreen opaque game (depth 24, the usual case; since the port's `xwayland-0003`) | two GPU copies: Present into the window, then the window into an opaque `RGBX_8888` buffer for Lomiri (see "Opaque windows" below) |

The flip: the port's backend sets no flip check of its own and can turn a DRI3 pixmap into an
`android_wlegl` buffer, so Xwayland's general rules decide (`xwayland-present.c`,
`xwl_present_check_flip`): the image exactly the window's size, no offset, no child windows over it. A
fullscreen game normally meets them. So a fullscreen X11 game could reach Lomiri with one GPU copy
fewer than a Wayland game does today. Not measured: the port's live test showed a window, not a flip.
Since the port's opaque fix (below) this holds only for windows with transparency (depth 32); an opaque
game is copied twice.

## Waiting for the frame (Mesa patch 0009, done 2026-12-02)

Mesa 26.3's X11 swapchain **never waits for a frame's fence when the server is Xwayland**, in any
present mode (`wsi_common_x11.c`, `x11_needs_wait_for_fences` returns false for Xwayland; upstream
code, not one of UTDeck's patches). It relies on implicit sync. KGSL attaches no fences to dma-bufs
(the reason UTDeck's Wayland patch waits on the CPU before it hands a buffer over), and the port's
`glFinish` before each commit covers only Xwayland's own drawing. So a game could be shown a frame the
GPU has not finished: torn or half-drawn frames, worst with a flip, where Lomiri reads the game's
buffer directly. The port's notes call MAILBOX the safe setting; in this code it is not.

**The fix:** [`0009-wsi-x11-wait-for-each-frame-under-xwayland-on-kgsl.patch`](../../tools/mesa-build/patches-26.3/0009-wsi-x11-wait-for-each-frame-under-xwayland-on-kgsl.patch)
(7 lines in three files):
- Mesa's X11 swapchain has a thread of its own that sends frames to the X server, one after the other.
  It can already wait there for a frame's fence; on Xwayland it never did. With the patch it waits
  there whenever the driver asks for it, in every present mode.
- Turnip asks for it when it runs on KGSL (`tu_wsi.cc`; a Turnip on the upstream `msm` driver, which
  has implicit sync, is unchanged).
- The game's own thread does not wait: `vkQueuePresentKHR` returns at once and the game can prepare
  its next frame while the GPU finishes this one. The Wayland path waits on the game's thread instead
  (UTDeck's patch 0000, inside `vkQueuePresentKHR`), so the X11 path should cost the game less.
- The fence waited on is the one Mesa itself submits with each present (`wsi_common.c`), so it signals
  once everything the game drew for that frame is done.
- `UTDECK_X11_WAIT_FOR_FRAMES=0` turns it off, to measure the difference or to rule it out when
  hunting a problem. Turning it off is not safe for playing (half-drawn frames are possible).
- The image count is unchanged: the same check also decides how many images a swapchain gets, and the
  patch leaves that part alone.

**Checked on the PC (2026-12-02):** the set (0000-0007 and 0009; 0008 is the experimental one, kept aside) applies to the 26.3.1 tag. Turnip
built with the X11 platform (a throwaway build: the build image gained the X11 libraries only inside
that container) compiles with no new warning and offers `VK_KHR_xcb_surface` and `VK_KHR_xlib_surface`.
UTDeck's shipped build (ARM64, Wayland only) also builds with it. **Not run on the phone yet**: the
runtime's Mesa is still built for Wayland only, so 0009 changes nothing in today's builds until step 1
below turns X11 on.

## What each kind of program needs from UTDeck

| Program | How it draws | What UTDeck adds | When |
| --- | --- | --- | --- |
| x86-64 Linux games presenting with Vulkan on X11 (Aperture Desk Job's `vkCreateXcbSurfaceKHR`) | UTDeck's x86-64 Turnip under FEX | x86-64 Mesa with X11 (`-Dplatforms=x11,wayland`; the build image gains the X11 development packages); the fence patch (0009, done); `utdeck-linux` sets `DISPLAY=:0` (games inherit hidden Steam's `:50`); the x86 system's `ld.so.cache` fix | next in 7.3 |
| Linux games with OpenGL on X11 (GLX), x86-64 and ARM64 | zink on Turnip; on X11 zink presents through kopper, so through the same swapchain | Mesa with GLX (`-Dglx=dri`) and EGL's X11 platform. *Expected*: Mesa's GLX and EGL fall back to zink with kopper when `DRI3Open` gives no device (UTDeck's patch 0003 already makes zink the choice without DRM on EGL); to test with `glxgears` and `es2gears_x11` | after Desk Job |
| Linux ARM64 programs on X11 (7.2) | UTDeck's ARM64 Mesa | the same build options for ARM64 | when a program needs it |
| Windows games through Wine's X11 driver (`winex11`) | Turnip through Wine | nothing planned: `winewayland` is UTDeck's path and works. `winex11` becomes a GPU fallback for a game that fails on Wayland | only if a game asks |
| Other X11 programs on the phone, outside UTDeck | Xwayland's own drawing | nothing: glamor already draws them on the GPU | done by the port |

The GLX row reopens stage 3.7's rule ("a Linux x86 build has no GPU route here",
[stage3.7-linux-games.md](stage3.7-linux-games.md)). Its two reasons are gone on this phone: FEX now
starts x86 programs with UTDeck's x86 system (7.3), and GLX can reach the GPU. A Linux build drawing
with GLX (Goat Simulator's, from 3.7) becomes a candidate for 7.3's Linux x86-64 route.

**Open for an X11 game, to see at Desk Job's first start:**
- **The portrait X screen.** Lomiri reports the panel as portrait to every client (on the Ace 5
  1264x2780; on stone, where stage 3S's M11 saw it, 1080x2400), and a rootless Xwayland's screen has
  that size. A game that takes the "desktop" resolution may pick the portrait size, and touches beyond
  the screen's width are cut off near the middle (M11). A
  controller-only game may not care. If it matters, the fix belongs in the port's Xwayland, which it now
  builds, or in Lomiri's output reporting: a new port item then, not before.
- **Fullscreen**: Mir's X11 window manager has to give the game's window the full landscape size, and a
  flip needs the game's image to be the window's size.
- **Lomiri and X11 windows**: every X11 window belongs to Xwayland's Wayland connection, not to the
  game's process. What that means for "game in front" (port item P1, the performance levels) and for
  Lomiri pausing apps in the background: to check.
- **Pacing**: Present on Xwayland follows Lomiri's frame callbacks; the overlay and frame limit
  (MangoHud, a Vulkan layer) work on X11 as on Wayland. To measure against the same game on Wayland where
  one exists.

## Steam itself

**Done in stage 8.8 (2026-12-07; [stage8-roadmap.md](stage8-roadmap.md), "8.8").** Hidden Steam now lives on a
rootful Xwayland of UTDeck's (display `:50`, the panel's size, landscape: "the GPU screen"), started hidden and
shown on request through the port's P18 (`XWAYLAND_HIDDEN`, `XWAYLAND_APP_ID`, the root window's
`_XWAYLAND_SHOWN`). Steam's web helper draws its pages with ANGLE on Vulkan (Turnip; Steam's own switches
`-cef-use-vulkan -cef-force-gpu`), and Steam's own compositor (Big Picture, the desktop window) with GLX through
zink, from UTDeck's Mesa (`libGLX_utdeck.so.0`, loaded into the web helper only by a preload library). Mesa patches
for it: 0014 (a bound pixmap's copy flushed: staging images piled up), 0015 (the refresh-count wait limited to
17 ms: a rootful Xwayland never answered it), 0016 (drawables read through MIT-SHM on zink too: 100 ms a frame
through the X socket kept Big Picture black), 0017 (X11 images with the vendor driver's row length, below). The
library's Steam button (or Guide) opens Big Picture; Steam's dialogs are answered on that screen; during a game
Steam's GPU memory is pushed out through the port's P19. The default where the port's Xwayland has P18 and the
runtime has UTDeck's GLX; Xvfb elsewhere, as below. The rest of this section is the plan as it stood on
2026-12-02, kept for its reasons.

**Before stage 8.8.** Hidden Steam runs as a systemd user unit on an Xvfb of UTDeck's own (`:50`, a screen in
memory), started with `-silent`, and draws its interface with llvmpipe (software): 1.33 GB and 13 % of
one core with no window open (stage 3S). Shown once on Lomiri's Xwayland (M11, 2026-11-19), its
interface ran at 2-5 fps with the web helper at 220 % CPU, touches on the right half landed on the middle
line, and Lomiri's on-screen keyboard did not reach it. UTDeck's own app covers the library, installs,
updates and starting games with Steam's data, so Steam's window is never needed for that.

**What P7 changes.** Steam's interface could be drawn by the GPU. Its web helper (Chromium) draws with
OpenGL through EGL or GLX. With UTDeck's ARM64 Mesa built with X11 (the GLX row above), that is zink on
Turnip, handed to Xwayland through DRI3 with no CPU copy. Xvfb has no DRI3 and never will (it has no
GPU at all), so this only helps a Steam on Lomiri's `:0` or on an Xwayland of UTDeck's own.

**What it could give**: Steam's own interface, in its gamepad mode (`-gamepadui`, the Steam Deck's), for
what UTDeck's app does not do: the store, friends and chat, Steam's own settings and controller
configurator, achievements. With a controller, close to the Steam Deck the final goal describes.

**What stands in the way**, each to test, roughly in this order:
1. **One Steam at a time.** A Steam's X display is fixed when it starts; its windows cannot move from
   `:50` to `:0`. Either Steam always lives on `:0` (hidden with `-silent` until asked to show), or
   UTDeck restarts it on `:0` when the user opens Steam and back on `:50` after (a restart takes Steam's whole
   start-up and sign-in, and games' DRM needs Steam running).
2. **Lomiri and a background service's X11 windows.** Whether Lomiri shows them, and whether it ever
   pauses Xwayland while no X11 window is in front. A Steam on `:0` would freeze with it, and with it the
   games that need Steam's DRM. The port found that Xwayland lives as long as Lomiri, which answers only
   half of this (stage 3S chose Xvfb partly because Lomiri's Xwayland then came and went).
3. **Popups.** A Steam on `:0` can open windows over a game (updates, Steam Guard, notifications); on
   Xvfb they go unseen.
4. **Landscape and touch**: the portrait X screen above. A rootful Xwayland of UTDeck's own (stage 3S's
   step 2b, `Xwayland :N -geometry 2780x1264 -fullscreen` on the Ace 5, now with the port's binary) gives a
   landscape screen, but is then a window of its own on Lomiri that UTDeck has to show and hide.
5. **Typing**: Lomiri's keyboard cannot reach X11 programs; the gamepad interface has Steam's own
   keyboard.
6. **Chromium on UTDeck's Mesa**: whether the web helper accepts zink on Turnip (Chromium turns off its
   GPU path for some drivers) and what it costs in memory and power.

**Recommendation.** Hidden Steam stays on Xvfb as it is: it works and costs little. The games come first
(the table above); they also build the Mesa that Steam's interface would need. Then one measurement:
Steam started by hand on `:0` with UTDeck's ARM64 Mesa and `-gamepadui`, to answer points 2 to 6 with
numbers (frame rate, CPU, memory). Only after that is "Steam's own interface" made a UTDeck feature
(stage 10 or later); no promise before it.

## Proposed order (to be decided with the maintainer)

The alpha release is due at the end of 2026-12-03 and stage 8.2 is at its step 2, so this comes after
both unless the maintainer decides otherwise.
1. **Mesa with X11**, both builds (x86-64 and ARM64): the X11 swapchain, GLX and EGL's X11 platform
   (the fence patch, 0009, is done; **the builds are done**, see "Mesa built with X11" below). On the
   Ace 5: x86-64 `vkcube` (X11) and `glxgears` or `es2gears_x11` under FEX on `:0`,
   then the same in ARM64. A way to see whether Xwayland flips (a counter or a log line in the port's
   backend) is to be agreed with the port.
2. **Aperture Desk Job** through `utdeck-linux` with `DISPLAY=:0` (7.3's exit), with the open points above.
3. **A GLX game**: the Linux build of one of the maintainer's games, revisiting 3.7's rule.
4. **The Steam measurement** above.
5. **Other ports**: the same Xwayland work would be a port item for stone-ut; its gralloc's row rule
   must be measured there, not assumed.

## Mesa built with X11 (2026-12-02)

The maintainer chose to do X11 next, then Desk Job (stage 8 waits). Changed:
- `tools/mesa-build/build-zink.sh`: `-Dplatforms=wayland,x11 -Dglx=dri -Dxlib-lease=disabled` (the
  lease option is for desktop displays and would need a DRM display device; not ours).
- `tools/mesa-build/Dockerfile`: the X11 development libraries for ARM64 and x86-64 (the same ones
  Ubuntu's Mesa links). `build-zink.sh` builds the image only when it is missing, so after this change
  the image was rebuilt by hand once (`docker build -t utdeck-mesa-cross tools/mesa-build`).
- `tools/fex-rootfs/build-x86-system.sh`: also copies our `libGLX_mesa.so.0` (it already removed the
  image's old one, which left `libGLX_indirect.so.0` pointing at nothing).
- `tools/wine-build/build-runtime.sh`: GLX goes into a folder of its own, `lib/gpu/glx/`, not into
  `gl/`. Hidden Steam has `gl/` on its library path and runs on Xvfb, which has no DRI3: there our GLX
  would find no zink path and no software driver (the build has only zink), and Steam's own GLX window
  needs GLX to work (stage 3S). An X11 program gets `glx/` ahead of `gl/` on its path.

Results, both CPUs, Mesa 26.3.1 with patches 0000-0007 and 0009: the build summary shows GLX enabled
(provider `dri`) and the platforms Wayland, X11, surfaceless and XCB; 6 compiler warnings, as before;
the same files plus `libGLX_mesa.so.0` and `libdril_dri.so` (a stub for X servers that load drivers
by their old names; not used, not shipped). Every library the new files need (X11, XCB, `xshmfence`,
`Xxf86vm`) is on the Ace 5 and in the x86 system; Wine and Steam load `libgallium` and Turnip, which now
need them too, so that was checked first.

**What changes for what already runs:**
- Wayland games: nothing in their path changes (the X11 code runs only for X11 windows).
- EGL: with X11 built, Mesa makes X11 the default for a program that asks for EGL's default display
  without naming a platform (`eglGetDisplay(EGL_DEFAULT_DISPLAY)`; before, that call found no
  platform and failed). A program that passes its Wayland display, or names the platform, as SDL,
  Wine and GLFW do, is unchanged. To watch in the round of games after the next runtime.
- Hidden Steam: on Xvfb, our EGL's X11 platform now exists but fails to start there (no DRI3), where
  before it was not built at all. Steam's interface draws with Ubuntu Touch's GLX, which is unchanged.
  To check once with the next runtime: hidden Steam still starts and signs in.

### On the Ace 5, steps 1 and 2 of the test (2026-12-02, with the maintainer's OK)

1. **The x86-64 Mesa into the phone's x86 system** (`~/utdeck-probe/fex-rootfs/Ubuntu_24_04`), each file
   checked by its SHA-256; the old files kept in `~/utdeck-probe/x86-mesa-old-20261202`. No system file,
   no Lomiri restart.
2. **Text-only checks under FEX on `:0`** (started in the user's systemd, `DISPLAY=:0`):
   - `vulkaninfo --summary`: Turnip on the Adreno 750 with `VK_KHR_xcb_surface` and
     `VK_KHR_xlib_surface`.
   - `eglinfo -p x11`: EGL's X11 platform on zink and Turnip at once (OpenGL 4.6 core and compatibility,
     GLES 3.2, window surfaces), so the server's DRI3 1.2 and Present 1.2 are seen from an emulated
     program.
   - `glxinfo -B` needed three fixes, found one after the other (all in
     [lessons-learned.md](../lessons-learned.md)):
     1. GLX did not look for DRI3 at all: Mesa builds a Turnip for KGSL only, plus zink, without
        libdrm (its "pseudo-drm" platform), and compiles GLX's DRI3 and zink detection only for the
        full "drm" one. **Mesa patch 0010** turns it on for pseudo-drm too.
     2. Every zink program then crashed in the old Mesa's `device_select` Vulkan layer, left in the x86
        system by the image's own Mesa. `build-x86-system.sh` now removes the old Mesa's layers (moved
        aside on the phone).
     3. Then the X11 swapchain jumped to address 0x1: in a build without libdrm Mesa leaves out
        `wsi_common_drm.c`, the code that hands Vulkan images to an X server as dma-bufs, while the X11
        code still asks for them, and the release build ran the CPU-image code on DRM settings. **Mesa
        patch 0011** builds that code without libdrm (it needs libdrm only for a retrying `ioctl` and
        for comparing PCI devices) and adds the DRM case back. The dma-buf implicit sync parts stay off,
        so nothing changes on Wayland. This one would have crashed `vkcube` and Desk Job too.
   - With them: **`glxinfo -B`: direct rendering, zink on Turnip (Adreno 750), accelerated, OpenGL 4.6
     core and compatibility, GLES 3.2.** `glxinfo` makes a hidden window current, so an X11 swapchain
     was made too. No GPU page fault in the kernel log, no refusal line from Xwayland in the journal
     (whether Xwayland's error output reaches the journal is not confirmed).
   - Only Turnip changed with 0011 and only GLX with 0010, on both CPUs; the compiler warnings stayed
     at 6. The ARM64 build is not on the phone yet (the runtime is not rebuilt).

### Step 3: windows on the screen (2026-12-02, with the maintainer's OK)

x86-64 programs under FEX on `:0`, about 12 s each, the maintainer watching:

| Program | Draws with | Seen | Log |
| --- | --- | --- | --- |
| `vkcube` | Vulkan (Turnip), X11 swapchain | the spinning cube; its background **light pink**: the wallpaper showing through, lightened | "Selected GPU 0: Turnip Adreno (TM) 750", no error |
| `glxgears` | OpenGL through GLX (zink, kopper) | the gears on black | 106 fps in the first 5 s, then 120.0 fps: in step with the 120 Hz panel |
| `es2gears_x11` | OpenGL ES through EGL (zink) | the gears on black | nothing printed (its output probably still buffered when the timeout stopped it); no crash |

No GPU page fault, no crash, no FEX process left. **X11 programs under FEX draw on the GPU and show on
Lomiri, through Vulkan, GLX and EGL.**

**Found: opaque X11 windows are blended with the wallpaper.** `vkcube` clears its background with alpha
0.2 and asks for an opaque window (`VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR`); on X11 an opaque window has
depth 24, whose alpha is to be ignored. The port's backend hands every window and every DRI3 buffer to
Lomiri as `BGRA_8888` (`xwayland-0002`, for depth 24 and 32 alike), a format Lomiri blends by its alpha.
Android has no standard `BGRX` format: the same gap that made Unreal games see-through on Wayland,
fixed there by UTDeck's Mesa patch 0005 (RGBA byte order, so an opaque swapchain is `RGBX_8888`). The
gears looked right only because zink writes alpha 1 for a window without alpha. A Vulkan game that
leaves alpha below 1, as Unreal games did, would show the wallpaper through. Asked from the port
([stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P7, "Asked from UTDeck's
step 3"). Not seen yet: whether Desk Job is affected.

### Opaque windows: the port's fix, checked (2026-12-02)

The port answered the same day (giuliac-ut `f64d8ee`, `xwayland-0003`, Xwayland `9c7cc4f5...` in image
`3f6be1ed...`, installed on the Ace 5; read there: the image's file, no bind mount). Its findings:
- Lomiri blends every X11 window whatever the format says: libhybris reports `BGRA_8888` as RGBA and
  any other format as "external", which Mir also takes as having alpha. What decides the result is the
  alpha the driver samples.
- Qualcomm's own opaque `BGRX_8888` (0x112) is refused by gralloc. `RGBX_8888` samples alpha 1 but takes
  no glamor upload.
- The fix: only the window buffers of depth-24 windows (the buffers Lomiri gets, filled only by GPU
  copies) are `RGBX_8888`; the copy drops the alpha and converts the byte order. A depth-24 DRI3 buffer
  is no longer flipped. Depth 32 is unchanged.
- Live test with a buffer whose alpha is 0x33: pure colours, in both of Lomiri's modes, copied and
  presented; no GPU fault.

**UTDeck's view: the right fix now, with a cost to measure.** It is correct for any game, whatever
alpha it leaves. An opaque fullscreen game now costs two GPU copies per frame (about 14 MB read and 14 MB
written each at the Ace 5's 2780x1264), one more than UTDeck's Wayland path and two more than the flip the first
build allowed. Two ways to cut it are written in the port-items document (P7, "Checked in UTDeck: the
opaque fix"): one copy by a converting copy in Xwayland's Present path, or no copy if Xwayland marks
depth-24 windows opaque and Mir and qtmir draw them without blending. Only if Desk Job's numbers ask
for it.

**Seen on the Ace 5** (image `3f6be1ed...`, the maintainer's OK and eyes, 15:47): x86-64 `vkcube` under
FEX on `:0` for 12 s showed its cube on a solid dark grey background, the wallpaper no longer showing
through; no error, no GPU page fault.

**Also found by the port, and important for games:** Lomiri aborts when an X11 client dies before
Lomiri has checked its first window (Mir 1.8.3's X11 code): every app closes, the phone locks, and the
new Lomiri takes `:1`. A game that crashes at its first window would do that. Asked as a port item. On
UTDeck's side: X11 games get the display from the session (the user manager's environment says
`DISPLAY=:0`), and the launcher checks that its socket (`/tmp/.X11-unix/X0`, Lomiri's, owned by
phablet) exists before it starts an X11 game.

Next: Aperture Desk Job (step 2 of the order below).

## A swapchain smaller than its window (Mesa patch 0013, 2026-12-03)

Found with Aperture Desk Job (stage 7.5, L12). A game made for a compositor that scales (the Steam Deck's gamescope)
keeps a screen-sized window and makes its Vulkan swapchain at its own, smaller resolution, for the compositor to
scale. The port's Xwayland now does that scaling for a fullscreen window (giuliac-ut's P17). But Mesa's X11 surfaces
allowed only the window's size (`x11_surface_get_capabilities()`: `currentExtent`, `minImageExtent` and
`maxImageExtent` all the window's), so Desk Job set to 1576x720 made 2780x1264 images and drew its picture into
their top-left corner.

`tools/mesa-build/patches-26.3/0013` (`src/vulkan/wsi/wsi_common_x11.c`), on Xwayland only (`wsi_conn->is_xwayland`;
a real X server keeps upstream's rules):
- **The range:** `minImageExtent` 1x1; `maxImageExtent` and `currentExtent` stay the window's size. A program that
  takes `currentExtent` still gets window-sized images and their flips. Not larger than the window: Xwayland would
  clip it, and P17 scales only smaller pictures.
- **`UTDECK_X11_ANY_EXTENT=1`:** `currentExtent` undefined (`UINT32_MAX`), as Mesa's Wayland surface reports it, so
  that the program picks the size itself. Desk Job needs it: it takes `currentExtent` when it is defined. **Not for
  zink** (OpenGL on Vulkan; its instance's engine name is "mesa zink"): on X11, zink learns the window's size only
  from `currentExtent` (`zink_kopper.c` takes its own last size when it is undefined), so with the switch Goat
  Simulator kept a 640x480 swapchain after its window went fullscreen, and showed a corner of its picture, scaled,
  under a giant overlay (lessons-learned). An earlier note here said zink would take the window's size; that was a
  misreading.
- **`VK_SUBOPTIMAL_KHR`:** not for a swapchain made smaller than an unchanged window, neither at creation (upstream
  set it whenever the extent differed from the window's, so every present returned it) nor on Present's configure
  notify; but a change of the window's size, or a window smaller than the swapchain, still counts. A game that
  rebuilds its swapchain on `VK_SUBOPTIMAL_KHR` would otherwise rebuild it at every frame. The first version counted
  only a window smaller than the swapchain, and Desk Job, whose window grew from 2780x1192 to fullscreen
  2780x1264 after it made its swapchain, kept the small one (lessons-learned).
- **A log line:** each swapchain made on Xwayland once on stderr, "MESA: info: UTDeck: X11 swapchain WxH for a WxH
  window (Xwayland)", which lands in the game's run log.

With it and the switch, Desk Job at 1576x720 made a 1576x720 swapchain, Xwayland scaled it to the whole 2780x1264
screen, and the phone drew 6.2 W instead of 8-10 W at the same 30 fps (stage 7.5, L12).

## X11 images with the driver's row length (Mesa patch 0017, 2026-12-07)

Found with Steam on the GPU screen (stage 8.8): Chromium's GPU process failed three times at Steam's start
(`vkCreateSwapchainKHR() failed: -3`) and Steam then drew on the CPU for the session; Xwayland had refused a
476x466 buffer ("glamor hybris: refusing a 476x466 client buffer: pitch 2048 ..., the driver needs pitch 3072").
The port's Xwayland takes a client buffer only in the vendor driver's own layout (the vendor's driver takes the
pitch from its own rule, not from the buffer: P7), and that rule had been written down as "the width padded to 64
pixels", Turnip's own for linear images. Measured through libhybris for every width from 1 to 3000 (BGRA_8888,
Xwayland's usage): the driver adds 256 pixels when the padded width is a multiple of 512, so 320 widths differ:

| Widths | 64-pixel rule | Driver |
| --- | --- | --- |
| 449-512 | 512 | 768 |
| 961-1024 | 1024 | 1280 |
| 1473-1536 | 1536 | 1792 |
| 1985-2048 | 2048 | 2304 |
| 2497-2560 | 2560 | 2816 |

Any X11 Vulkan window of such a width failed (a game windowed at 1024x768 too; vkcube at 1024x512 and 500x500 had
failed the same way in earlier stages, unexplained then). `tools/mesa-build/patches-26.3/0017` (`src/vulkan/wsi/`,
builds without libdrm, that is KGSL, and Xwayland only): when the X server offers only LINEAR, a 32-bit swapchain
image gets an explicit layout with that row length (Turnip accepts any multiple of 256 bytes); its size stays
Turnip's (row length times height, in whole pages), which is what the driver needs. Checked on the Ace 5: vkcube
at 1024x512, 500x500, 476x466 and 2048x300 with no error and the picture right, and Steam's web helper on the GPU
for good (runtime 11.16-20261207.2). Mesa's code carries no comment for it (Mesa's rule for AI-written code); the
reasons are here.

## Sources

- giuliac-ut `c761e81`: `tools/xwayland/` (the two patches), `docs/stage3-display-performance.md`
  items 19 and 20, `docs/stage6-port-items-for-giuliac-ut.md` P7.
- UTDeck's Mesa patch 0009 (`tools/mesa-build/patches-26.3/`).
- Mesa 26.3.1 as UTDeck builds it (`build/mesa-src-26.3`): `src/vulkan/wsi/wsi_common_x11.c`
  (`x11_needs_wait_for_fences`, `wsi_x11_check_dri3_compatible`), `src/freedreno/vulkan/tu_knl_kgsl.cc`,
  `src/freedreno/vulkan/tu_wsi.cc`, UTDeck's Wayland patch (`vulkan/wsi/wayland: present through
  android_wlegl gralloc buffers`).
- Xwayland 23.2.6 as the port builds it: `hw/xwayland/xwayland-present.c` (`xwl_present_check_flip`),
  `hw/xwayland/xwayland-glamor.c` (`xwl_glamor_check_flip`).
- UTDeck's [stage3S-steam.md](stage3S-steam.md) (M11, hidden Steam), [stage7-roadmap.md](stage7-roadmap.md)
  (7.3).
