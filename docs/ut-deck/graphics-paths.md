# Graphics paths: how many copies each frame costs, and how to cut them

Written 2026-12-02, after the port's X11 work (P7) and its opaque-window fix. It lists every way a
program's picture reaches the screen on UTDeck, how many times each frame is copied on the way, and
what could remove copies. The details of the X11 work are in [x11-with-the-gpu.md](x11-with-the-gpu.md);
what the port does is in [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md).

## Terms

- *Copy* here means a whole frame copied from one buffer into another by the GPU (a *GPU copy*) or the
  CPU (a *CPU copy*). At the panel's 2400x1080 a frame is about 10 MB, so each GPU copy reads and writes
  about 10 MB; at 60 fps one copy is about 1.2 GB/s of memory traffic.
- *Gralloc buffer* = Android's kind of picture buffer; Lomiri (Mir) shows only these, received through
  libhybris' `android_wlegl` protocol.
- *Linear* = a picture stored row after row. The GPU's own layouts (tiled, and *UBWC*, Qualcomm's
  compressed layout) are faster for it to draw into, but only the GPU itself can read them; anything
  shared with Lomiri or the X server here is linear.
- *Flip* = handing the program's own buffer to Lomiri instead of copying it into another one.
- *Depth 24 / depth 32*: an X11 window without transparency (nearly every game) / with it.

**Not counted** in the tables, because they are the same on every path:
- **Lomiri's own composition**: Lomiri draws every visible window into the screen's buffer with the
  GPU, once per frame, games included. Removing it (the panel showing a game's buffer directly,
  *direct scanout*) is port item P4, a large job.
- **The game's own last pass**: DXVK and VKD3D-Proton draw a Direct3D game's back buffer into the
  Vulkan swapchain image in a final pass of their own (for scaling, gamma and formats), and WineD3D does
  the same for its back buffer. That happens on any PC too. Native Vulkan games and most OpenGL games
  through zink draw straight into the swapchain image.

## Today

| # | Program | Window | Draws with | Copies per frame | State |
|---|---|---|---|---|---|
| 1 | Windows game, x86 or x86-64 (FEX) or ARM64; Direct3D 8-12 or Vulkan | Wayland (Wine's driver) | DXVK or VKD3D-Proton, then Turnip | **1 GPU copy**: Turnip draws into a private image in its own layout, then copies it into a gralloc buffer Lomiri allocated (Mesa patch 0000) | works (stages 1-6) |
| 2 | Windows game with OpenGL or old Direct3D (WineD3D) | Wayland | zink, then Turnip | **1 GPU copy**: zink presents through the same Vulkan code | works |
| 3 | Windows launchers and dialogs (2D) | Wayland | Wine draws on the CPU, shared memory | the CPU draws; Lomiri uploads the picture | works; not 3D, small windows |
| 4 | Linux game, x86-64 (FEX) or ARM64, Vulkan or OpenGL | Wayland (its SDL or GLFW) | Turnip or zink | **1 GPU copy**, as #1 | works (7.3: `vkcube-wayland`, `es2gears_wayland`) |
| 5 | Linux game on X11, opaque window (depth 24) | X11, port with P7 | Turnip, or GLX or EGL through zink | **2 GPU copies**: none in Mesa (the game draws straight into a linear buffer shared with Xwayland); in Xwayland, Present copies it into the window, then the window is copied into an opaque `RGBX_8888` buffer for Lomiri | works (`vkcube`, `glxgears`, `es2gears_x11`, 2026-12-02) |
| 6 | Linux program on X11 with transparency (depth 32) | X11, port with P7 | as #5 | **0 copies** (a flip) | expected from the code, not measured; rare for games |
| 7 | Linux game on X11, port without the X11 work (stone, other phones) | X11 | Mesa's CPU fallback (`MESA_VK_WSI_DEBUG=sw`) | several **CPU** copies (read back, sent through the X server, drawn by its CPU, sent as shared memory) | not enabled; such games fail today |
| 8 | Steam's own interface | hidden, on Xvfb | the CPU (llvmpipe) | never shown | as today; shown on Lomiri it would be #5 |

**Fewer copies is not automatically faster.** In #5 and #6 the game draws into a linear buffer, the
only layout shared buffers can have here. In #1, #2 and #4 it draws into Turnip's own layout (possibly
compressed), and the copy converts. So a path with one copy less can still cost more if the game draws
much into its final image. Each change below is measured with a real game before it is kept.

## Potential optimizations

| # | Path | Today | Could become | How | Work, and where | Risks and open questions |
|---|---|---|---|---|---|---|
| A | #1, #2, #4: every Wayland game, Windows and Linux | 1 GPU copy | **0 copies** | Turnip draws straight into Lomiri's gralloc buffers: the swapchain images get the buffers' dma-buf as their memory (linear, with the buffers' row length), instead of a private image plus a copy into that dma-buf. Mesa patch 0000 already imports exactly that dma-buf today, as the copy's destination. | UTDeck's Mesa only (the Wayland swapchain, patch 0000's path); no port change | The game draws into a linear buffer: to measure against the copy it saves (see above). The row length: gralloc pads rows to 64 pixels, the same rule Turnip uses for linear images (found by the port, `fd6_layout.c`), so they should match; to check per format. Lomiri reads a buffer the game may be drawing into: the CPU wait before each present (patch 0000) stays. Keeping the copy as a per-game switch. |
| B | #5: opaque X11 windows | 2 GPU copies | **1 GPU copy** | In Xwayland's Present path, a depth-24 client buffer the size of its window copied straight into a fresh opaque `RGBX_8888` window buffer, in place of the copy into the window and the second copy | the port's Xwayland only (`tools/xwayland/`) | Present's rules for what the window holds afterwards (X11 programs may read their window back). |
| C | #5: opaque X11 windows | 2 GPU copies | **0 copies** (flips, as #6) | Lomiri draws opaque X11 windows without blending, so their buffers can stay `BGRA_8888` and be flipped again: Xwayland marks depth-24 rootless windows opaque (`wl_surface_set_opaque_region`; today only its rootful root window gets it), Mir 1.8.3 keeps that region (`WlSurface::set_opaque_region` is empty today), and qtmir draws a fully opaque surface without blending | the port: Xwayland, Mir and qtmir (all three already built there) | Three components; qtmir's drawing of surfaces with and without alpha to read first. Wayland programs that mark their surfaces opaque would gain too (whether Wine, SDL or Mesa do: not checked). The game still draws into a linear buffer. |
| D | #5 today, until B or C | 2 GPU copies | **1 GPU copy** | Run a game on Wayland (#4) instead of X11 when it can: `UTDECK_LINUX_WINDOW=wayland` in its launch options. `utdeck-linux` picks X11 by default when the X server offers DRI3, because X11 is what Linux games are made for and some need it (Desk Job). | none (a setting) | Only games whose SDL can do Wayland (through the runtime's SDL2) and whose renderer is not X11-only. To decide per game, measured, once a second X11-capable game is tried. |
| E | #7: other ports | several CPU copies | #5's copies | The port's P7 work (Xwayland with a libhybris backend and DRI3, then the opaque fix) on that port | each port (stone-ut first) | Gralloc's row rule and its formats must be measured on that phone, not assumed. |
| F | #3: Windows 2D windows | CPU drawing | not worth it | | | Small windows, not games. |
| G | #8: Steam's interface, if it is ever shown | (#5) | as #5 after B or C | Steam on an X server with DRI3 and UTDeck's Mesa (see [x11-with-the-gpu.md](x11-with-the-gpu.md), "Steam itself") | as #5 | A measurement first, as written there. |
| H | All paths | Lomiri's composition | the panel showing the game's buffer (direct scanout) | port item P4 | the port, large | Out of scope until P4 is taken up. |

**State (2026-12-02):** A is built (Mesa patch 0012, off by default, below); the others are not started.

**Order, if the numbers ask for it:** A first: it is UTDeck's own work and helps every game that runs
today, Windows ones included. Then C in the port, which makes X11 as cheap as Wayland would be after A,
or B as the smaller step if C turns out too large. D is a setting available meanwhile. Each step is
measured (GPU time per frame, power) on the same game before and after.

**Not possible this way:** a Wayland game whose buffers the program allocates itself (as on a desktop
with `zwp_linux_dmabuf_v1`): Lomiri takes only gralloc buffers, and building a gralloc buffer around a
program's own memory needs the vendor's gralloc in the program's process, which an x86 program under
FEX cannot load. The port's Xwayland can do it for X11 clients because it runs on the phone's side;
path A gets the same result on Wayland the other way round, by drawing into Lomiri's own buffers.

## A: zero copies on Wayland (Mesa patch 0012)

Started 2026-12-02 (the maintainer; Desk Job's X11 work parked meanwhile, see
[stage7-roadmap.md](stage7-roadmap.md)).
[`0012-vulkan-wsi-wayland-wlegl-draw-straight-into-the-gralloc-buffers.patch`](../../tools/mesa-build/patches-26.3/0012-vulkan-wsi-wayland-wlegl-draw-straight-into-the-gralloc-buffers.patch),
on top of 0000-0011. **Off unless `UTDECK_WLEGL_DIRECT=1`**, so every game keeps today's path until
the measurements decide; a game's `utdeck-env` can turn it on for that game.

**What it does.** Lomiri still allocates one gralloc buffer per swapchain image, as before. Instead of
a private image plus a copy into that buffer, each swapchain image is created as a linear image with
the buffer's exact row length (Vulkan's "explicit layout": `VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT`,
modifier `LINEAR`, one plane, `rowPitch` from the buffer) and gets the buffer's pixel dma-buf as its
memory (imported, as patch 0000 already imports it for the copy). The game then draws into the very
buffer Lomiri shows. The CPU wait before each present stays (KGSL puts no fence on a dma-buf), now
waiting for the game's drawing instead of the copy.

**Why it should fit**, read in Turnip's source (`fd6_layout.c`): gralloc pads rows to 64 pixels (the
port measured it); Turnip's own linear images use the same 64-pixel rule for 4-byte pixels, and an
image with an explicit layout needs only a 64-byte multiple. So the buffer's row length is always
accepted. Drawing into linear images is a case Turnip supports (its layout code notes the 16x4
alignment that drawing through GMEM, the GPU's on-chip tile memory, needs).

**Safety nets:**
- Before the swapchain is made, the driver is asked whether a linear image of that format, with the
  game's requested uses, can be imported from a dma-buf
  (`vkGetPhysicalDeviceImageFormatProperties2`). If not, the swapchain copies as before.
- After each image is made, its real layout is compared with the buffer (offset 0, the same row length,
  a size that fits). A mismatch fails that swapchain instead of drawing outside the buffer.
- With the variable set, Mesa logs once per swapchain which way it went: "UTDECK_WLEGL_DIRECT: WxH
  format F usage U: drawing straight into the compositor's buffers" or "... not supported, copying as
  before"; and an error line if a layout or an import fails.

**Checked on the PC:** both builds (ARM64, x86-64) pass; only Turnip changed; the compiler warnings
stayed at 6. **Not run on the phone yet.**

**To test on the Ace 5 (with the maintainer's OK each time):**
1. x86-64 `vkcube-wayland` under FEX: today's copy, then with `UTDECK_WLEGL_DIRECT=1`. The picture
   must be the same; the log says which path; no GPU fault. (Only the x86 system's Turnip changes.)
2. A real game each way, with the ARM64 Turnip in the runtime (one file, the old one kept): a Direct3D
   11 game through DXVK and an OpenGL one through zink (Celeste). Measured as in stage 6.1: the GPU's
   busy share and power at the same frame cap, and the frame rate without a cap. The direct path is kept
   only where it is not slower (the linear drawing could cost more than the copy it saves).
3. If it wins, the default is turned around (copy only with a variable), in a runtime release.
