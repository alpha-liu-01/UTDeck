# For stone-ut: what UTDeck's stage 6 leaves to the port

Written 2026-11-30 in UTDeck's repository, to be copied into stone-ut. Everything here was measured on
stone (Redmi Note 12 5G, Adreno 619) that day, read-only unless said otherwise. The same fault shows
on the OnePlus Ace 5 (giuliac, Adreno 750); stone comes first because it reproduces it reliably.
UTDeck's own record of the hunt is the lesson "The screen flashing to Lomiri's wallpaper" in
[lessons-learned.md](../lessons-learned.md).

## Status

| Item | State | Needed for |
|---|---|---|
| **S1** Lomiri frees its GPU textures too early with Wine's windows | fixed in stone-ut `26564e65d4a93c1509016b2d4e31344fb1854b92` (qtmir patches 0001 and 0002) | every game: after about 20 minutes of a game the screen flashes, then the shell's icons break and Lomiri dies |

## S1. Lomiri frees its GPU textures too early with Wine's windows

### What the user sees

After about 20 minutes of a game on screen, the whole screen starts flashing to Lomiri's wallpaper,
only while something moves (each new frame has a chance to show nothing); on a still picture the
wallpaper can stay until the next input. It gets worse over time and stays until Lomiri is restarted:
by then every Wayland client flashes, not only the game (UTDeck's app, a plain EGL test window). Later
the shell's own icons draw corrupted, screenshots fail to save, and Lomiri dies (killed after a GPU
context failure, or a crash: `SIGSEGV`, or an abort after glibc's "The futex facility returned an
unexpected error code.").

### How to reproduce it (about 20 minutes)

1. Restart Lomiri (`systemctl --user restart lomiri-full-greeter.service`) so it starts clean.
2. In UTDeck, start wiliwili (a Windows video client run through Wine, DXVK and UTDeck's Turnip; about
   75-80 fps uncapped, `mailbox` present mode) and leave it on a still page. Touching the screen now
   and then changes nothing.
3. At about 20 minutes the flashing starts (seen three times on stone on 2026-11-30, and on the
   Nothing Phone (1) on 2026-11-24 at 17-25 minutes). Keep going and the icons break and Lomiri dies.

A plain client does not trigger it (below); a Wine game does, also when started without UTDeck's app.

### What was measured

The kept kernel log (UTDeck's `kmsg-watch.sh`; stone's buffer only holds about 22 minutes) on the
Lomiri that died at 19:42:10, pid 407866:

```
GPU PAGE FAULT: addr = 4000307000 pid= 407866 name=lomiri drawctxt=407866 context pid = 0
context=gfx3d_user TTBR0=0x50000269b20000 (read translation fault)
FAULTING BLOCK: CCU
[00000040002F7000 - 0000004000307000] (pid = 407866) (renderbuffer)
...
GPU PAGE FAULT: addr = 4008D60580 pid= 407866 name=lomiri ...
context=gfx3d_user TTBR0=0x50000269b20000 (write translation fault)
FAULTING BLOCK: CCU
---- premature free ----
[4008D60000-4008DD1000] (texture) was already freed by pid 407866
CP opcode error interrupt | opcode=0x01ffffff
MISC: GPU hang detected
lomiri[407866]: gpu fault ctx 10 ctx_type GL ts 144526 status 00800005 ...
lomiri[407866]: gpu failed ctx 10 ts 145899
```

So Lomiri's GPU drew into and read from textures Lomiri had already freed (`premature free`), in its
own GL context. The first fault came about 9 minutes before the end, at about 19:33, near the start of
the second of three wiliwili runs on that Lomiri (up since 18:57:42; runs of about 26, 1.5 and 2
minutes, the first one flashing from minute 20); the faults came in bursts at the times
Lomiri logged `QOpenGLFramebufferObject: Framebuffer incomplete, missing attachment` (19:41:29,
19:42:05), when the icons broke and a screenshot failed. Lomiri was killed (`status=9/KILL`) less than
a second after `gpu failed`.

Lomiri's own log, at the start of every Wine game's window (and at its end):

```
WARNING: MirGlBuffer::~MirGlBuffer: no context. This should not happen!
```

It comes from qtmir (`qml-module-qtmir0.1` 0.7.2, `libqtmirapplicationplugin.so`): a client buffer's
GL side destroyed while no GL context is current, so its texture is not deleted the normal way.

What piles up in Lomiri while a Wine game runs (UTDeck's `lomiri-watch.sh` and `heap-types.py`, both
read-only; the second counts the words of a heap region that point into a library's read-only data,
which for C++ objects is their vtable, and prints only counts):
- Lomiri's memory grows about 1.7 MB a minute from the game's start, all in one malloc arena (about
  50 MB after 25 minutes); its GPU memory and GPU mappings stay flat.
- That arena is full of objects of the vendor's GLES driver: 61,460 at 19:23:58 and 63,131 at
  19:24:56 (about 29 a second with wiliwili at 80 fps), each with two pointers into
  `libGLESv2_adreno.so`'s read-only data (offsets `0x41ce80` and `0x41cf30`), about 800 bytes each.
  The driver has no type information and its symbol names are hashed, so the class is not known.
- Both flashing runs on stone reached about 350 MB of Lomiri memory at the 20-minute mark.

### What it is not

Counted on one Lomiri, with the driver objects before and after each run (19:26-19:38):

| Client | Frames | Driver objects added |
|---|---|---|
| none (idle, 20 s) | | 0 |
| `gltest wayland` (the vendor's GLES through libhybris, a fullscreen xdg window) | 900, then 1,800 | 0, then 1 |
| `gltest --subsurface` (drawn into a desync subsurface over an shm buffer, as Wine does; Lomiri logs `wl_subsurface.visiblity not implemented` per frame, as with Wine) | 1,800 | 0 |
| `gltest --interval 0` (224 fps, frames dropped by the compositor) | 1,800 | 0 |
| `gltest --buffer 2400x1081` and `--buffer 1280x720` (buffers that do not match the window) | 1,800 each | 0 and 0 |
| `vkcube-wayland` on UTDeck's Turnip (wiliwili's own driver; RGBX buffers through `android_wlegl.get_server_buffer_handle`), FIFO and `mailbox` | 1,800 each | 0 and 0 |
| **wiliwili** (Wine 11, DXVK, Turnip), 1 minute | 5,803 | **1,035** |

wiliwili's per-frame Wayland requests (`WAYLAND_DEBUG=client`) are the same as `gltest`'s (`attach`,
`damage_buffer`, `frame`, `commit`, then `release`), with five server-allocated 2400x1081 RGBX buffers.
What Wine does differently is not found yet: it opens several Wayland connections (one per Wine
process), a toplevel with an shm buffer and a subsurface, sets input regions now and then, and its
window is a separate client session in Lomiri. Not the cause either: input or its absence, the screen
timeouts (UTDeck keeps the screen on), the number of Lomiri's GPU mappings (553 on a clean stone).

### Ask

1. The fix belongs to qtmir's client buffers in Lomiri's renderer: why `MirGlBuffer` is destroyed
   without a GL context, and what happens to its texture then (deleted later in the wrong context,
   freed while the GPU still uses it, or never deleted). A fix would delete the texture on the render
   thread with its context current, after the GPU is done with it.
2. stone-ut already rebuilds UBports packages (telephony); a patched `qml-module-qtmir0.1` would be
   tested with the recipe above, and the fault is worth reporting to UBports' qtmir as well (it is not
   stone's: the Ace 5 shows it on an Adreno 750).
3. For a backtrace, stone has a user override (2026-11-30, UTDeck's hunt) that lets Lomiri write a core
   dump: `~/.config/systemd/user/lomiri-full-greeter.service.d/utdeck-coredump.conf`
   (`LimitCORE=infinity`; the dump goes to `/home/phablet/core`, about 9.7 GB free; delete the file
   to undo). A kill writes none; a `SIGSEGV` or abort does. The dump holds Lomiri's memory (typed text
   among it), so it stays on the phone. UTDeck's copy of Lomiri's 411 loaded libraries can turn it
   into a backtrace with `eu-stack` on the PC, as names of exported functions only (no debug symbols
   on the phone).

### Versions on stone (2026-11-30)

| Package | Version |
|---|---|
| `lomiri` | 0.5.0+0~20260910085057.5+ubports24.04.2~1.gbp0bd07c |
| `qml-module-qtmir0.1`, `qtmir-qt5-mir1` | 0.7.2+0~20260902145802.6+ubports24.04.2~1.gbp418ba7 |
| `libmir1server53` and the rest of Mir | 1.8.3-0ubports1+0~20260922183534.3 (Lomiri's log says 1.8.2) |
| `lomiri-system-compositor` | 1.0.0+0~20260819165408.1+ubports24.04.2~1.gbpee9e2e |
| `libhybris` | 0.1.0+git20260624+7079712-0ubports1+0~20261028125224.2 |
| `libqt5quick5-gles` | 5.15.13+dfsg-2 |
| vendor GLES | OpenGL ES 3.2 V@0530.0 (GIT@c263890aed), Adreno 619 |
| system | Ubuntu 24.04.5 (Ubuntu Touch 24.04), Mir platform `graphics-android2` |

### UTDeck's tools for this

All in UTDeck's `tools/ut-probe/`, read-only: `kmsg-watch.sh` (keeps the kernel log for a whole run),
`lomiri-watch.sh` (Lomiri's memory, GPU maps and files every 30 s), `heap-types.py` (what kind of
objects fill a heap region), and `gl/gltest.c` (`--subsurface`, `--buffer WxH`, `--interval 0`).
