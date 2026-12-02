# X11 with the GPU: what the port's P7 makes possible

Written 2026-12-02, after giuliac-ut's commit `c761e81` ("X11 support from UTDeck P7"). It says what
UTDeck can now offer on a port that carries this work, what each kind of program still needs from
UTDeck, and what Steam itself could gain. Nothing here has run in a game yet: the parts marked
*expected* come from reading the code (Mesa 26.3.1 as UTDeck builds it, the port's Xwayland), and each
has a test in the order at the end.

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
| X11 with P7, a fullscreen game (*expected*) | none: a flip hands the game's own buffer to Lomiri as an `android_wlegl` buffer |

The flip: the port's backend sets no flip check of its own and can turn a DRI3 pixmap into an
`android_wlegl` buffer, so Xwayland's general rules decide (`xwayland-present.c`,
`xwl_present_check_flip`): the image exactly the window's size, no offset, no child windows over it. A
fullscreen game normally meets them. So a fullscreen X11 game could reach Lomiri with one GPU copy
fewer than a Wayland game does today. Not measured: the port's live test showed a window, not a flip.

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
- **The portrait X screen.** Lomiri reports the panel as portrait (1080x2400) to every client, and a
  rootless Xwayland's screen has that size (stage 3S, M11). A game that takes the "desktop" resolution
  may pick 1080x2400, and touches beyond the screen's width are cut off near the middle (M11). A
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

**Today.** Hidden Steam runs as a systemd user unit on an Xvfb of UTDeck's own (`:50`, a screen in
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
   step 2b, `Xwayland :N -geometry 2400x1080 -fullscreen`, now with the port's binary) gives a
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
   (the fence patch, 0009, is done). On the Ace 5: x86-64 `vkcube` (X11) and `glxgears` or `es2gears_x11` under FEX on `:0`,
   then the same in ARM64. A way to see whether Xwayland flips (a counter or a log line in the port's
   backend) is to be agreed with the port.
2. **Aperture Desk Job** through `utdeck-linux` with `DISPLAY=:0` (7.3's exit), with the open points above.
3. **A GLX game**: the Linux build of one of the maintainer's games, revisiting 3.7's rule.
4. **The Steam measurement** above.
5. **Other ports**: the same Xwayland work would be a port item for stone-ut; its gralloc's row rule
   must be measured there, not assumed.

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
