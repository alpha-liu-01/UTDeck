# Graphics paths: how many copies each frame costs, and how to cut them

Written 2026-12-02, after the port's X11 work (P7) and its opaque-window fix. It lists every way a
program's picture reaches the screen on UTDeck, how many times each frame is copied on the way, and
what could remove copies. The details of the X11 work are in [x11-with-the-gpu.md](x11-with-the-gpu.md);
what the port does is in [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md).

## Terms

- *Copy* here means a whole frame copied from one buffer into another by the GPU (a *GPU copy*) or the
  CPU (a *CPU copy*). At the OnePlus Ace 5's 2780x1264 (its 1264x2780 panel held sideways) a frame is
  about 14 MB, so each GPU copy reads and writes about 14 MB; at 60 fps one copy is about 1.7 GB/s of
  memory traffic.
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
| 5 | Linux game on X11, opaque window (depth 24) | X11, port with P7 | Turnip, or GLX or EGL through zink | **0 copies** since the port's C (2026-12-02): a buffer of the window's size is flipped (1607 of 1607 for `vkcube`); before C, 2 GPU copies (Present into the window, then the window into an opaque `RGBX_8888` buffer); a buffer of another size still gets those 2 | works (`vkcube`, `glxgears`, `es2gears_x11`, 2026-12-02) |
| 6 | Linux program on X11 with transparency (depth 32) | X11, port with P7 | as #5 | **0 copies** (a flip) | expected from the code, not measured; rare for games |
| 7 | Linux game on X11, port without the X11 work (stone, other phones) | X11 | Mesa's CPU fallback (`MESA_VK_WSI_DEBUG=sw`) | several **CPU** copies (read back, sent through the X server, drawn by its CPU, sent as shared memory) | not enabled; such games fail today |
| 8 | Steam's own interface (Big Picture, its dialogs) | X11 on UTDeck's GPU screen (a rootful Xwayland, shown on request; stage 8.8) | Chromium: ANGLE on Vulkan (Turnip); Steam's compositor: GLX through zink | the X server's own copies: a rootful screen has only the generic Present, which copies each frame into the screen, then the screen goes to Lomiri | works (stage 8.8, the default since 2026-12-07 where the port's Xwayland has P18; Xvfb and the CPU elsewhere, as before) |

**Fewer copies is not automatically faster.** In #5 and #6 the game draws into a linear buffer, the
only layout shared buffers can have here. In #1, #2 and #4 it draws into Turnip's own layout (possibly
compressed), and the copy converts. So a path with one copy less can still cost more if the game draws
much into its final image. Each change below is measured with a real game before it is kept.

## Potential optimizations

| # | Path | Today | Could become | How | Work, and where | Risks and open questions |
|---|---|---|---|---|---|---|
| A | #1, #2, #4: every Wayland game, Windows and Linux | 1 GPU copy | **0 copies** | Turnip draws straight into Lomiri's gralloc buffers: the swapchain images get the buffers' dma-buf as their memory (linear, with the buffers' row length), instead of a private image plus a copy into that dma-buf. Mesa patch 0000 already imports exactly that dma-buf today, as the copy's destination. | UTDeck's Mesa only (the Wayland swapchain, patch 0000's path); no port change | The game draws into a linear buffer: to measure against the copy it saves (see above). The row length: gralloc pads rows to 64 pixels and adds 256 when that is a multiple of 512 (measured 2026-12-07, [x11-with-the-gpu.md](x11-with-the-gpu.md), "Mesa patch 0017"; the port had found only the 64), while Turnip uses 64 alone for linear images (`fd6_layout.c`): here the buffers' own row length is given, so it matches. Lomiri reads a buffer the game may be drawing into: the CPU wait before each present (patch 0000) stays. Keeping the copy as a per-game switch. |
| B | #5: opaque X11 windows | 2 GPU copies | **1 GPU copy** | In Xwayland's Present path, a depth-24 client buffer the size of its window copied straight into a fresh opaque `RGBX_8888` window buffer, in place of the copy into the window and the second copy | the port's Xwayland only (`tools/xwayland/`) | Present's rules for what the window holds afterwards (X11 programs may read their window back). |
| C | #5: opaque X11 windows | 2 GPU copies | **0 copies** (flips, as #6): **done in the port 2026-12-02**, checked (see below) | Lomiri draws opaque X11 windows without blending, so their buffers can stay `BGRA_8888` and be flipped again: Xwayland marks depth-24 rootless windows opaque (`wl_surface_set_opaque_region`; today only its rootful root window gets it), Mir 1.8.3 keeps that region (`WlSurface::set_opaque_region` is empty today), and qtmir draws a fully opaque surface without blending | the port: Xwayland, Mir and qtmir (all three already built there) | Three components; qtmir's drawing of surfaces with and without alpha to read first. Wayland programs that mark their surfaces opaque would gain too (whether Wine, SDL or Mesa do: not checked). The game still draws into a linear buffer. |
| D | #5 today, until B or C | 2 GPU copies | **1 GPU copy** | Run a game on Wayland (#4) instead of X11 when it can: `UTDECK_LINUX_WINDOW=wayland` in its launch options. `utdeck-linux` picks X11 by default when the X server offers DRI3, because X11 is what Linux games are made for and some need it (Desk Job). | none (a setting) | Only games whose SDL can do Wayland (through the runtime's SDL2) and whose renderer is not X11-only. To decide per game, measured, once a second X11-capable game is tried. |
| E | #7: other ports | several CPU copies | #5's copies | The port's P7 work (Xwayland with a libhybris backend and DRI3, then the opaque fix) on that port | each port (stone-ut first) | Gralloc's row rule and its formats must be measured on that phone, not assumed. |
| F | #3: Windows 2D windows | CPU drawing | not worth it | | | Small windows, not games. |
| G | #8: Steam's interface | the GPU, X server copies: **done 2026-12-07** (stage 8.8) | | Steam on a rootful Xwayland of UTDeck's with UTDeck's Mesa (see [x11-with-the-gpu.md](x11-with-the-gpu.md), "Steam itself") | | Fewer copies (flips) would need the rootful screen to have Xwayland's own Present; not needed: Big Picture costs nearly nothing while nothing moves. |
| H | All paths | Lomiri's composition | the panel showing the game's buffer (direct scanout) | port item P4 | the port, large | Out of scope until P4 is taken up. |

**State (2026-12-02):** A is done: Mesa patch 0012, measured and made the default (result below); not in a runtime release yet. C is done in the port and checked (below), so B is not needed for a swapchain of the window's size. The others are not started.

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

### Step 1 on the Ace 5 (2026-12-02): correct

The x86-64 Turnip with 0012 in the phone's x86 system (the one before kept), x86-64 `vkcube-wayland`
under FEX for 12 s each way: the same picture (the maintainer looked), the log said "drawing straight
into the compositor's buffers" for each swapchain (500x500, then 1264x2652 after Lomiri sized the
window; format 37, `R8G8B8A8_UNORM`), no layout or import error, no GPU fault.

### Step 2 on the Ace 5: Ys IX (Direct3D 11 through DXVK), 2026-12-02

The ARM64 Turnip with 0012 in the runtime (`lib/gpu/vulkan/`, the runtime's own kept as
`libvulkan_freedreno.so.before-0012`; the direct path off unless a game's `utdeck-env` asks). The same
steady spot, frame limiter off (the game holds itself near 60 fps), about 2 minutes each; the switch
added to the game's `utdeck-env` for run 2 and taken out after. The log of run 2: "2780x1264 format 37
usage 0x12: drawing straight into the compositor's buffers"; the maintainer saw no difference; no GPU
fault. From the game's `.sensors` and `.frames`, the steady part only:

| | Run 1: copy | Run 2: direct |
| --- | --- | --- |
| Frame rate | 58.9 fps (lowest 51.6) | 57.7 fps (lowest 51.2) |
| Frame time | 17.80 ms | 17.86 ms |
| Seconds with a frame over 33 ms | 8 | 8 |
| GPU busy, mean clock | 80 %, 601 MHz | 81 %, 615 MHz |
| GPU work (busy times clock) | 484 | 503 (+4 %) |
| Power | 7388 mW | 7529 mW (+2 %) |
| CPU load | 75 % | 73 % |
| GPU temperature, skin | 61.7 °C, 44.9 °C | 67.0 °C, 50.1 °C |

**No measurable difference.** Run 2 started seconds after run 1 and ran about 5 °C hotter, which alone
can account for 2-4 % more power and GPU work. The game is not GPU-bound here (its big CPU core at 98 %,
the GPU well below its top clock), and the copy saved (about 14 MB per frame read and written at this
size, about 1.6 GB/s) is small next to the rest. A fairer comparison needs the same starting
temperature (or the order reversed in a second pair) and a GPU-bound game.

**The swapchain's size:** DXVK presents Ys IX's 1280x720 picture to a 2780x1264 swapchain. That is the
panel's own size held sideways (the Ace 5's panel is 1264x2780), so nothing is drawn larger than the
screen. (First written here as "larger than the 2400x1080 panel": that is stone's size, UTDeck's
earlier phone, taken from older notes and not checked on this phone; corrected the same day.)

### Step 2 on the Ace 5: Stray (GPU-bound), 2026-12-02

Chosen by the maintainer because it is GPU-bound. Direct path first this time, then the copy, at the
same steady spot, about 2 minutes each (the copy run started after a shorter cool-down, about 2 °C
warmer). Besides the game's own sampler, a memory sampler of ours ran beside it (read only, as root,
from `/tmp`, every 2 s): the DDR clock as the chip measures it (`measure_only_mccc_clk` in the debug
filesystem: the closest to "memory controller load" the phone shows; it has no bytes-per-second
counter), the DDR and LLCC votes (`/sys/devices/system/cpu/bus_dcvs/`), the bandwidth everyone requests
from the DDR (`ebi` in the interconnect summary), and GPU memory from KGSL (its total, and per process:
the game's and Lomiri's, which KGSL counts under `kernel`, plus what each imported).

| | Run 1: direct | Run 2: copy |
| --- | --- | --- |
| Frame rate | 30.02 fps (held at 30) | 30.03 fps |
| GPU busy, clock | 86.9 %, 629 MHz (its ceiling then) | 85.4 %, 629 MHz |
| Power | 6422 mW | 6463 mW |
| DDR clock, measured | 3539 MHz (3194-3690; the top step 4224) | 3488 MHz |
| DDR vote, LLCC vote | 3396, 826 MHz | 3364, 838 MHz |
| Bandwidth requested from DDR | 13.8 GB/s | 14.0 GB/s |
| Stray's GPU memory (and imported) | **1784 MB** (+67) | **1854 MB** (+67) |
| KGSL total, Lomiri's | 2169 MB, 334 MB | 2237 MB, 335 MB |
| GPU temperature, skin | 63.0 °C, 47.6 °C | 65.5 °C, 50.4 °C |

The log of run 1: "2780x1264 format 37 usage 0x12: drawing straight into the compositor's buffers";
none in run 2; no GPU fault; the maintainer saw no difference. Both runs import Lomiri's buffers (67
MB): the copy path imports them as the copy's destination, the direct path as the images.

**Read together with Ys IX:**
- **Speed and power: no measurable difference** in either game. The direct path asked about 1.6 % less
  of the DDR and drew 41 mW less in Stray, with the GPU 1.5 points busier; all within the noise
  between runs and temperatures. The copy it saves is about 0.8 GB/s at 30 fps, against the 14 GB/s
  Stray moves.
- **Memory: about 70 MB less GPU memory**, exactly the five private swapchain images (2780x1264, about
  14 MB each) the direct path no longer makes.
- **Not yet measured, and the riskier case: OpenGL games through zink.** With DXVK and VKD3D-Proton only
  their last pass draws into the swapchain image, so only that pass becomes linear. zink draws the whole
  OpenGL frame into the swapchain image, so with the direct path every pass would be linear, which the
  GPU does more slowly. Celeste first, before the default is changed.
- **The swapchain's size is the panel's** (2780x1264, the Ace 5's 1264x2780 panel sideways), not larger
  as first written; no saving there.

**State after Stray:** the direct path works (no fault, the same picture, in `vkcube` and two games),
saves memory, and costs nothing measurable with DXVK. Off by default until zink was measured (next).

### Step 2 on the Ace 5: Celeste (OpenGL through zink), 2026-12-02

The case where every pass of the game draws into the swapchain image. Direct path first, then the copy,
same spot, about 2 minutes each, our memory sampler beside the game's; closer temperatures this time.
Celeste does write the frame log (`.frames`: 2780x1264, the size it draws at). Logs: four swapchains
"2780x1264 format 37 usage 0x12: drawing straight into the compositor's buffers" in run 1, none in
run 2; no GPU fault.

| | Run 1: direct | Run 2: copy |
| --- | --- | --- |
| Frame rate | 60.00 fps | 60.00 fps |
| Frame time (mean of each second's worst) | 16.67 ms (19.78 ms) | 16.67 ms (19.66 ms) |
| Seconds with a frame over 25 ms | 2 | 0 |
| GPU busy at 231 MHz | **34.2 %** | **36.2 %** |
| Power | 5414 mW | 5505 mW |
| DDR clock measured, bandwidth requested | 2572 MHz, 8.6 GB/s | 2606 MHz, 7.8 GB/s |
| Celeste's GPU memory (and imported) | **1649 MB** (+54) | **1703 MB** (+54) |
| GPU temperature, skin | 59.6 °C, 48.0 °C | 61.4 °C, 49.4 °C |

**zink is not slower drawing into linear memory**, at least for a light 2D game: the frames are the same,
and the GPU is 2 points less busy on the direct path (the copy gone), with 91 mW less. The requested
bandwidth went the other way, but that figure also follows the CPU side's requests and swings between
samples, so it is not read as a result. The memory saving again: 54 MB, Celeste's swapchain images.

## A: the result (2026-12-02)

| Game | Route | Speed | Power | GPU memory |
| --- | --- | --- | --- | --- |
| `vkcube` (x86-64, FEX) | Vulkan | the same picture | | |
| Ys IX | Direct3D 11, DXVK | same (within temperature drift) | same | |
| Stray | Direct3D, DXVK, GPU-bound | same (30 fps held, GPU 87 % vs 85 %) | -41 mW | -70 MB |
| Celeste | OpenGL, zink | same (60 fps), GPU 34 % vs 36 % | -91 mW | -54 MB |

Correct everywhere (no fault, no layout or import error, nothing the maintainer could see), never
measurably slower, a little less GPU work with zink, and 54-70 MB less GPU memory per game. The copy it
removes is small next to what these games move (about 0.8-1.6 GB/s against 8-14 GB/s), so A's gain
is mostly memory, not frame rate. Not covered: a heavy 3D OpenGL game through zink (every pass linear
under load); none is in the maintainer's library yet.

**Proposed, for the maintainer to decide:** the direct path on by default in the next runtime release
(the copy kept with `UTDECK_WLEGL_DIRECT=0` for a game that needs it), with its log line kept, so a game
round shows which path each game took.

**Decided (the maintainer, 2026-12-02): the direct path is the default.** Patch 0012 now draws straight
into Lomiri's buffers unless `UTDECK_WLEGL_DIRECT=0` (a game's `utdeck-env`), which keeps the copy;
Mesa logs which way each swapchain went ("drawing straight into the compositor's buffers", or
"UTDECK_WLEGL_DIRECT=0: ... copying into the compositor's buffers"). Both builds pass, only Turnip
changed. It reaches games with the next runtime release (the release itself with the maintainer's OK).

**Heights that are not a multiple of 4 (Mesa patch 0018, 2026-12-09).** Both Windows builds of wiliwili
showed a white screen (with sound) once the direct path was the default: their window is 2780x1265, one row
taller than the screen. Turnip lays out a linear image with its height rounded up to 4 rows (the GPU's
copies between its tile memory and the image work in blocks 4 rows high and may touch the rows after the
last one, the "16x4" alignment above), so a 1265-row image needs 1268 rows, more than Lomiri's 1265-row
buffer holds. The size check after each image refused the buffer, as it should, but that failed the whole
swapchain, and DXVK tried again forever.

Two ways were weighed (the maintainer chose, 2026-12-09): copying for such heights (the direct path given
up for them), or keeping the direct path with a taller buffer. Cutting the image to 1264 rows inside Mesa
was not possible: DXVK draws all the rows it was promised, so the GPU would write past the buffer. Patch
0018 keeps the direct path:
- Before the swapchain is made, Mesa creates a throwaway image of the same format and size with an
  explicit linear layout and asks Turnip how many rows its plane takes (its size divided by its row
  length). That is the driver's own answer, not a copy of its rounding rule.
- Lomiri is asked for gralloc buffers that many rows tall (1268 for a 1265-row window); the game draws its
  1265 rows into them, and Lomiri shows the whole buffer (it has no `wp_viewporter`, the Wayland feature
  for cropping a picture, so a surface is as tall as its buffer). For a full-screen game the extra rows
  fall below the screen's edge, where the 1265th row already was. A windowed game with such a height
  would show a strip of at most 3 rows of leftover pixels under its picture.
- The safety net: if the driver's answer is fewer rows than the image or more than 15 extra, or the
  throwaway image fails, the swapchain copies as before 0012 instead of failing. The size check after each
  image stays.
- The log says "drawing straight into the compositor's buffers, 1268 rows tall for the driver's layout"
  when the buffer is taller, "the driver's layout needs N rows, copying as before" when it falls back.

**Checked on the Ace 5 (2026-12-09):** the runtime's Turnip swapped for one with 0018 (the one before kept as
`libvulkan_freedreno.so.before-0018`). wiliwili ARM64 and x64 (Direct3D 11 through DXVK) both draw again; each
log has one swapchain, "2780x1265 ... drawing straight into the compositor's buffers, 1268 rows tall for the
driver's layout", no layout mismatch, no Vulkan error, 387 lines (510,000 in the failing run). Celeste (from
Steam) at the screen's own size is unchanged: its swapchains log the plain "2780x1264 ... drawing straight into
the compositor's buffers", buffers as tall as the image. In runtime
11.16-20261209 (only its GPU part rebuilt), listed by app 0.3.114. The x86 system (Linux x86 games) has it from
`utdeck-x86-system-20261209` (its Mesa rebuilt with 0000-0018, which also brings stage 8.8's X11 fixes 0014-0017,
and MangoHud with 0001-0013); checked on the Ace 5 with Desk Job (X11 through Xwayland, a 2780x1264 swapchain,
the overlay and the in-game menu, no Mesa or Vulkan error).

See [lessons-learned.md](../lessons-learned.md).

## C: zero copies for opaque X11 windows (done in the port, 2026-12-02)

giuliac-ut `9b48935` ("opaque windows without copies", image `bada4daa...`): `xwayland-0004` gives each
rootless depth-24 window an opaque region of its whole size and flips its client buffers again;
`mir1-0002` wraps a hardware buffer the opaque region covers entirely, so it reports a format without
alpha (qtmir then has Qt draw it without blending, unchanged) and its texture samples alpha as 1. The
port's own probe saw flips and exact colours. Checked in UTDeck the same day:
- **Read:** the region check cannot overflow (one rectangle containing the buffer; Wine's region is
  `0, 0, INT32_MAX, INT32_MAX`, and `0 + INT32_MAX` fits). The swizzle is set right after the wrapped
  buffer's own bind on `GL_TEXTURE_2D`, and Mir's Android platform binds every client buffer that way,
  "external" formats (`RGBX_8888`) included, so it reaches the right texture.
- **On the Ace 5** (image `bada4daa...`: the image's Mir `c4dff45c...` and Xwayland `dd538515...`, no
  bind mounts): x86-64 `vkcube` (X11; Ubuntu 24.04's build has no WSI option and no window name) under
  FEX on `:0` for about 13 s, with a watcher of ours selecting Present's completion reports on every
  top-level X11 window (`presentwatch.py`, read only): **1607 of 1607 presentations flipped**, none
  copied, about 123 per second (the 120 Hz panel). The maintainer: a solid background, a smooth cube with
  no tearing or half-drawn frames, "spinning much faster than our original 2-copy path" (vkcube turns
  by a fixed step per frame; the old path's rate was not counted). No GPU fault. The flip is also where
  Mesa patch 0009 matters: Lomiri reads the game's own buffer, finished before it is handed over.
- **Path #5 is now 0 copies** for a game presenting buffers of its window's size (a Vulkan swapchain,
  GLX or EGL through zink); 2 GPU copies remain only for a buffer of another size, and core X11 drawing
  keeps its one copy.

**It also changes every Windows game on Wayland.** UTDeck's Wine patch 0011 marks each game's picture
surface opaque (`0, 0, INT32_MAX, INT32_MAX`); Lomiri used to ignore that, so Mesa patch 0005 had to
keep opaque games from being see-through. With `mir1-0002` the region is honoured: a game's gralloc
buffer is now drawn without blending, its alpha read as 1, which is right and a little cheaper for
Lomiri. Mir logged "Opaque Wayland buffers: alpha sampled as 1 (OpenGL ES 3.2 ...)" when the first such
buffer was drawn after the boot. Seen on the phone the same day (the maintainer): Celeste (Windows,
OpenGL through zink, on Wayland; the runtime's Turnip still copying, as the direct path was not yet the
default there) looked normal at a steady 60 fps, and so did UTDeck's overlay and the semi-transparent
touch controls above it; the on-screen keyboard and the app switcher looked as before. No GPU fault;
Lomiri logged nothing about drawing (only two QML warnings of its launcher and panel, unrelated).

**Found on the way** (the watcher, not the port): Present's event mask has ConfigureNotify at 1 and
CompleteNotify at 2 (the first try used 1 and saw nothing); and the session's environment carries
`WAYLAND_DISPLAY`, so a test meant for X11 must not rely on a program choosing X11 by itself.
