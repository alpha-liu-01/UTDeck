# Stage 6.4: synchronization (fsync, NTSync)

Roadmap item F4 ([stage6-roadmap.md](stage6-roadmap.md)): fast synchronization was off on both Wine
bases. Started 2026-11-29.

## Terms used here

- *Round trip* = a request from a game's thread to wineserver (Wine's central process) and the answer
  back, through a pipe. Under Wine, every wait on a Windows event, mutex or semaphore is one, unless one
  of the two below is on.
- *fsync* = Proton's way to wait on those objects with the kernel's `futex_waitv` call (Linux 5.16 and
  later): the objects live in shared memory (`/dev/shm/wine-<prefix inode>-fsync`), and most calls never
  reach wineserver.
- *NTSync* = a kernel driver (`/dev/ntsync`, Linux 6.14) that implements the Windows objects in the
  kernel itself; Wine uses it by itself when it is there and Wine was built with its header.
- *Ping-pong* = two threads waking each other in turn through two events: how fast a game can hand work
  from one thread to another.

## Step 1: what each base has (2026-11-29)

| | Hangover's Wine 11.16 (the default base) | Proton 11's Wine |
|---|---|---|
| fsync | none | yes, only with `WINEFSYNC=1` (`server/fsync.c`); falls back by itself where the kernel lacks `futex_waitv` (stone's 5.4) |
| NTSync | yes, but only when built with `linux/ntsync.h` (`HAVE_LINUX_NTSYNC_H`); our build image's kernel headers are 6.8, so it was compiled out | yes, with its own copy of the header (`ntsync_tmp.h`): tries `/dev/ntsync` first, then fsync, then wineserver |

On the OnePlus Ace 5 (kernel 6.1): `futex_waitv` is there (syscall 449 answers "Invalid argument" to an
empty call, not "Function not implemented"); `/dev/ntsync` is not yet (the port's P5); `/dev/shm` has
5.4 GB free.

fsync on Proton's base: `WINEFSYNC=1` in `defaults.env` (a game's `utdeck-env` can set 0). Proton's
wineserver removes its `/dev/shm` file when it exits normally, and a stale one when it starts again on the
same prefix; `game-run.sh` ends a game with `wineserver -k`, so it now also waits up to 10 s for the
prefix's server to end and removes a file left behind.

## Step 2: syncbench on both bases (2026-11-29)

[`syncbench`](../../tools/ut-probe/win/syncbench.c) (stage 3.3) on the OnePlus Ace 5, test prefixes
of their own (`prefix-utdeck-gfx`, `prefix-proton-sync`), runtime `.5` and Proton runtime
`11.0-20261128.3`, ARM64 and x86-64 (through FEX) builds:

| | Hangover base | Proton, fsync off | Proton, **fsync on** |
|---|---|---|---|
| One request (set or check an event) | 4.3-4.9 µs | 4.5-4.7 µs | **0.2 µs** |
| Ping-pong, one round (two wake-ups) | 18.9-19.8 µs | 18.6-20.2 µs | **64.6-83.0 µs** |
| `Sleep(0)`, no server | 0.78-0.80 µs | 0.74-0.80 µs | 1.65-1.74 µs |

(Each cell spans both builds and two runs, the second with the CPU boost games get: uclamp.min 1024
set on the shell the runs started from. The boost moved fsync's ping-pong from 75-83 to 65-68 µs.)

A request costs a twentieth with fsync: no round trip. Handing work to another thread costs three to
four times more: a waiting thread sleeps in the kernel on a futex, and its wake-up goes through the
scheduler, where through wineserver the server process does the waking and stays busy. (stone, stage
3.3: 16.6-24.9 µs per request, 57-60 µs per ping-pong; this phone's CPU is about four times faster at
both.) Which of the two a game does more decides whether fsync helps it, so the game is the test.

## Step 3: Need for Speed Most Wanted on both bases (2026-11-29)

The game chosen for the test (the maintainer): of 6.1's five, the one with the most wineserver load
(24-26 % of a core) and held by the CPU (the X4 at 98 %, 32-bit through FEX). Proton runtime
`proton11.0-20261129` built for it (Proton 11's Wine with our patches as before, plus DXVK 3.2, so both
bases run the same DXVK; `PARTS=dxvk3` repacks it around the existing Wine build) and installed on the
OnePlus Ace 5 with today's scripts. (The build script writes no `.sha256` beside a Proton archive, which
`get-runtime.sh` needs; written by hand.)

NFSMW switched to Proton's base (`UTDECK_RUNTIME=proton` in `compatdata/1262560/utdeck-env`, the old file
kept as `utdeck-env.before-6.4`). Its first start there makes a new prefix (`pfx-proton`), and Steam's
install script sets up the EA app in it; the maintainer signs in to EA (UTDeck copies no EA app files or
sign-in between prefixes). Saves are shared between the prefixes.

Starts: a warm-up (the new prefix, shaders), then from a cool phone, the usual place: Proton with fsync
off, Proton with fsync on, and Hangover's base (no fsync).

The warm-up start on Proton's base with fsync (the maintainer: "an EXTREME improvement"; skin 47 °C at the
start, so not a measurement): `fsync: up and running.`; 58-60 fps for 1.5 minutes, then 41-43; the X4
75-79 % busy, wineserver not among the busiest threads (under 6 %), the GPU 93-94 % busy at 338-366 MHz:
now the GPU is the limit, no longer the X4 (6.1 on Hangover's base: the X4 98 % busy, wineserver 24-26 %,
the GPU 66-77 % at 231 MHz, 26 fps by 4 minutes).

On that start the game showed "Controller not setup" again and again, though the pad worked. The first
guess was wrong: Steam's virtual controller reached the game by another road on Proton's base (evdev, a
made-up serial) than on Hangover's (SDL, the real pad's serial). Proton patch
[`0028-winebus-Steam-s-virtual-controller-through-SDL-as-on-the-other-base.patch`](../../tools/wine-build/patches-proton/0028-winebus-Steam-s-virtual-controller-through-SDL-as-on-the-other-base.patch)
does take that controller through SDL there too (evdev only when SDL is off; Proton runtime
`proton11.0-20261129.2`), but the warning stayed. What the next start showed:

- Steam made no virtual controller for NFSMW at all (no 28de:11ff in `/proc/bus/input/devices`; Steam's
  `controller.txt`: "Controller 0 mapping uses xinput : false" for the game). The Xbox 360 pad in the
  prefix (`...\33024&0000FFFFFFFF028E045E&0&0&1`) is the real DS4 as SDL reads it through evdev (33024 is
  0x8100, the DS4's version number), shown as an Xbox 360 controller by our patch 0025.
- The game's own controller settings (`Documents/Criterion Games/Need For Speed(TM) Most Wanted/Save/
  <id>/controls.NFS13Save`, a text file shared by both prefixes) list three devices: the keyboard,
  "Xbox 360 Controller for Windows" with a full layout, and "Wireless Controller", the raw DS4 that Wine
  also offers (from its hidraw node, through DirectInput), with every binding empty. That second pad is
  the one "not set up". Its DirectInput instance GUID is time-based and dates from 13:31, the first
  start on Proton's base.

NFSMW has no DualShock support, so its `utdeck-env` gets `UTDECK_PAD_NATIVE=0` (stage 6.1's switch:
`controllers-hidraw-off.reg`, the Xbox 360 copy only, no raw pad). Why Hangover's base never showed the
raw pad to this game is not known: Steam's log does not reach back to those starts. If Steam then made a
virtual controller for the game, its ignore list hid the real DS4 on every path, hidraw too, which would
explain it.

Checked on the next start (15:43): `controllers: registry settings imported (controllers-hidraw-off.reg)`,
the raw DS4's HID device gone from the prefix (only the Xbox 360 copy left), and the maintainer drove with
the pad: no warning.

### The measured starts

Each from a cool phone (skin 36-40 °C at the sampler's first line), in the usual place, the phone
charging; measured from minute 4 (16:07 for the first): threads.py over 10 s, `wineserver-cost.sh` (20 s
untouched, then 20 s with wineserver traced by `strace -c`), and the frame times of minutes 0-3 (from
the first frame; minute 4 holds the traced 20 s, which is not the game's own pace).

| | Proton, fsync on | Proton, fsync off | Hangover's base |
|---|---|---|---|
| Start (skin) | 37 °C (16:03) | 36 °C (16:31) | 41 °C (16:52) |
| fps by minute 0-3 | 59.7, 60.0, 45.8, 39.0 | 56.6, 39.4, 37.1, 35.7 | 54.6, 38.2, 37.1, 34.0 |
| Minutes 0-3: fps, median, 1 % longest from | 51.0 fps, 18.0 ms, 32.9 ms | 42.1 fps, 24.0 ms, 36.4 ms | 40.8 fps, 25.0 ms, 37.3 ms |
| Hitches a minute (minutes 0-3) | 2.3 (all in minute 0) | 3.3 (12 of 13 in minute 0) | 4.6 (all in minute 0) |
| wineserver (untouched) | 1 % of a core, 1217 context switches/s | 26 % of a core, 45044 context switches/s | 21 % of a core, 46804 context switches/s |
| fps untouched, then wineserver traced | 31.9, then 32.9 | 35.9, then **1.8** | 31.6, then 9.5 |
| X4 (core 7) / GPU at minute 4 | 74 % busy / 92 % busy at 231-366 MHz | 89 % busy / 70 % busy at 366 MHz | 97 % busy / 86 % busy at 231 MHz |
| Game threads, all | 186 % of a core (dxvk-cs 58 %) | 217 % of a core (dxvk-cs 53 %), wineserver 27 % besides | 204 % of a core (dxvk-cs 58 %), wineserver 22 % besides |

Proton with fsync on: wineserver nearly idle (6.1 on Hangover's base: 24-26 % of a core), and tracing it
cost the game nothing, so the game no longer waits on the server. The limit is the GPU, held at 231-366
MHz from minute 2 by the heat (skin 55-56 °C): the frame rate follows that clock down, as Stray's did.

Proton with fsync off, the same Wine with its waits back on wineserver: the server back at 26 % of a
core, 45 000 context switches a second (37 times more), and tracing it brought the game down to 1.8 fps,
so every frame waits on it. The X4 is the limit again (89-100 % busy) while the GPU has room (42-46 %
busy at 231 MHz in minute 1, 70 % at minute 4). The clearest minute is minute 1, before the heat sets in,
with the GPU not the limit in either run: 60.0 fps with fsync (the most this run ever reached, a ceiling), 39.4 without.
Later the two come closer because the fsync run makes more frames and so more heat: its GPU is held
lower (231-366 MHz against 310-422) and becomes its limit; at minute 4, untouched, 31.9 fps with fsync
against 35.9 without, each at its own GPU clock (234 against 357 MHz), so not a like-for-like pair.

Hangover's base (its own prefix `pfx`, `UTDECK_PAD_NATIVE=0` kept so the controllers match): the same as
Proton with fsync off, within a frame or two a second. Its start was 4-5 °C warmer than the other two, but
in minute 1 its GPU was at 231 MHz and only 34 % busy while the X4 was at 100 %: the limit was the CPU,
not the heat, so the start temperature did not shape the result. Tracing its wineserver cost less (9.5
fps against 1.8) though it handled more calls a second (31 898 against 11 009): strace's own cost differs
between the two servers, so only "the game waits on the server" is read from that line, not how much.

So on this game the gain is fsync's, not Proton's: Proton's Wine without fsync is no faster than
Hangover's, and with fsync the server's load is gone (26 % of a core to 1 %), the X4 is no longer the
limit, and the game holds 60 fps while the phone is cool (38-39 fps on the other two). Once the phone is
hot, the GPU's thermal limit caps all three near 32-36 fps.

## Step 4: NTSync (started 2026-11-29)

The maintainer's choice after step 3: try NTSync now rather than settle on fsync; if NTSync gains as
much or more, fsync stays a proof of concept. NTSync needs a kernel driver that 6.1 lacks, so the work
is in two parts: the module is the port's (`stage6-port-items-for-giuliac-ut.md`, P5: an existing GKI
6.1 backport found, upstream v6.18 builds on this kernel without its timer change, signed with the
port's key, loaded by hand first), and UTDeck's part is:

1. **Hangover's base:** `linux/ntsync.h` (upstream v6.18, checksum pinned) into the wine build image,
   where the Wine build looks for it, then the wine part rebuilt; checked: `HAVE_LINUX_NTSYNC_H` in
   its `config.h`, `/dev/ntsync` among its wineserver's strings (today it has neither; Proton's
   wineserver has both, from its own `ntsync_tmp.h`).
2. **A switch on both bases:** Proton's Wine skips `/dev/ntsync` with `PROTON_NO_NTSYNC=1`; upstream
   Wine, and so Hangover's base, opens it whenever it exists. A small Wine patch gives Hangover's base
   the same variable and Proton's log line (`ntsync: up and running.`).
3. **`game-run.sh`:** a per-game `UTDECK_NTSYNC=0` (sets `PROTON_NO_NTSYNC=1`; ARMDeck saw NTSync hang
   Subnautica, so a game must be able to opt out), and one log line naming what the run uses: NTSync,
   fsync or wineserver. On Proton's base NTSync comes before fsync by itself, so `WINEFSYNC=1` stays as
   the fallback where the module is not loaded.
4. **Measured as in steps 2 and 3:** `syncbench` on both bases, then NFSMW from a cool phone with NTSync
   on each base, against step 3's fsync run; then a few of 6.1's other games for hangs before NTSync
   is on by default.

Parts 1 to 3 can be done before the module exists (without `/dev/ntsync` nothing changes: both bases
fall back as today); part 4 waits for the port's first load.

### NTSync on the phone (2026-11-29)

The port's module (`/usr/lib/modules/giuliac/ntsync.ko`, loaded by hand with `sudo insmod`; again after
every reboot until the port's unit is enabled in a later image): `/dev/ntsync` is `crw-rw-rw-` with no
udev rule (the driver's own mode), and its taint flag is only `O` (out of tree: the signature was
accepted).

`syncbench` on Proton's base (`prefix-proton-sync`, Proton runtime `proton11.0-20261129.2`, no boost),
ARM64 and x86-64 builds, the three ways in one session; wineserver's own line confirmed each:

| | Proton, **NTSync** | Proton, fsync (`PROTON_NO_NTSYNC=1`) | Proton, wineserver |
|---|---|---|---|
| One request (set or check an event) | 0.3-0.8 µs | 0.2 µs | 4.7-5.4 µs |
| Ping-pong, one round (two wake-ups) | 68.2-72.3 µs | 55.8-73.9 µs | 17.9-18.5 µs |
| `Sleep(0)`, no server | 1.70-1.80 µs | 1.80-1.84 µs | 0.71-0.74 µs |

NTSync behaves like fsync here: no round trip for a request, and a hand-over between threads costs a
wake-up through the scheduler, three to four times the server's. The game decides, as in step 3.

### NFSMW with NTSync on Proton's base (2026-11-29)

The same settings as step 3's fsync run (`UTDECK_RUNTIME=proton`, `WINEFSYNC=1`): with `/dev/ntsync`
there, Proton's Wine takes NTSync first (`ntsync: up and running.`, 61 NTSync objects in the game, no
fsync file in `/dev/shm`). Measured as in step 3:

| | Proton, fsync (step 3) | Proton, **NTSync** |
|---|---|---|
| Start (skin) | 37 °C (16:03) | 40 °C (17:55) |
| fps by minute 0-3 | 59.7, 60.0, 45.8, 39.0 | 59.8, 59.1, 40.0, 36.7 |
| Minutes 0-3: fps, median, 1 % longest from | 51.0 fps, 18.0 ms, 32.9 ms | 48.8 fps, 18.3 ms, 32.9 ms |
| Hitches a minute (minutes 0-3) | 2.3 (all in minute 0) | 2.3 (all in minute 0) |
| wineserver (untouched) | 1 % of a core, 1217 context switches/s | 1 % of a core, 1167 context switches/s |
| fps untouched, then wineserver traced | 31.9, then 32.9 | 35.6, then 31.6 |
| X4 (core 7) / GPU at minute 4 | 74 % busy / 92 % busy at 231-366 MHz | 70 % busy / 92 % busy at 231-366 MHz |
| Game threads, all | 186 % of a core | 163 % of a core |

The same as fsync: 60 fps while the phone is cool, wineserver idle, the GPU the limit once it is hot.
Minutes 2 and 3 are lower because of the heat, not the method: this start was 3 °C warmer, and its GPU
was held at 231 MHz from 17:57:36, half a minute sooner into the run than the fsync run's (still 366
MHz at the same point). So on Proton's base NTSync gains what fsync gains, no more. Its own advantages
are elsewhere: Windows' exact rules in the kernel, and Hangover's base can use it (runtime `.7`), so a
game would not have to move to Proton's base and a new prefix to get the gain.

### Hangover's base with NTSync: runtime `.7` (2026-11-29)

Runtime `11.16-20261129.7` (wine and gpu parts rebuilt: `HAVE_LINUX_NTSYNC_H 1` from the image's new
header, Wine patch 0032; the GPU part byte-identical to `.5`'s, the experimental Mesa patch 0008 left
out) installed on the OnePlus Ace 5 with the new `game-run.sh`. `syncbench` in `prefix-utdeck-gfx`:

| | Hangover `.7`, **NTSync** | Hangover `.7`, `PROTON_NO_NTSYNC=1` |
|---|---|---|
| wineserver's line | `ntsync: up and running.` | `wineserver: using server-side synchronization.` |
| One request (set or check an event) | 0.2-0.3 µs | 4.4 µs |
| Ping-pong, one round (two wake-ups) | 64.6-65.6 µs | 21.4-21.6 µs |
| `Sleep(0)`, no server | 1.68-1.72 µs | 0.82-0.88 µs |

The same as Proton's base with NTSync, and patch 0032's switch works. NFSMW switched to Hangover's base
for its NTSync run (`utdeck-env` with `HODLL` and `UTDECK_PAD_NATIVE=0`; the Proton one kept as
`utdeck-env.proton-ntsync`).

### NFSMW with NTSync on Hangover's base (2026-11-29)

Runtime `.7`, the old prefix `pfx` (`ntsync: up and running.`, 61 NTSync objects in the game), measured
as before:

| | Hangover, no NTSync (step 3) | Hangover, **NTSync** | Proton, NTSync |
|---|---|---|---|
| Start (skin) | 41 °C (16:52) | 42 °C (18:19) | 40 °C (17:55) |
| Hottest skin in the run | 56 °C | 60 °C | 56 °C |
| fps by minute 0-3 | 54.6, 38.2, 37.1, 34.0 | 59.0, 55.7, 33.1, 31.4 | 59.8, 59.1, 40.0, 36.7 |
| Minutes 0-3: fps, median, 1 % longest from | 40.8 fps, 25.0 ms, 37.3 ms | 44.7 fps, 18.6 ms, 39.7 ms | 48.8 fps, 18.3 ms, 32.9 ms |
| Hitches a minute (minutes 0-3) | 4.6 (all in minute 0) | 3.8 (10 in minute 0, 5 in minute 1) | 2.3 (all in minute 0) |
| wineserver (untouched) | 21 % of a core, 46804 context switches/s | 2 % of a core, 1145 context switches/s | 1 % of a core, 1167 context switches/s |
| fps untouched, then wineserver traced | 31.6, then 9.5 | 30.3, then 29.1 | 35.6, then 31.6 |
| At minute 4: X4 / A720s (cpu 2-4) / GPU | 97 % / 2176 MHz / 86 % at 231 MHz | 93 % / 499 MHz / 86 % at 231 MHz | 70 % / 2106 MHz / 92 % at 266 MHz |

NTSync takes wineserver's load away on Hangover's base too (21 % of a core to 2 %), and tracing the
server no longer slows the game: minute 1 goes from 38.2 to 55.7 fps. Against Proton's base with
NTSync, minute 1 is 3.4 fps lower, with 5 hitches in it. From minute 2 this run was the hottest of all
(skin 60 °C; at minute 4 the A720s held at 499 MHz, against about 2100 MHz in the other two), so its
later minutes compare heat, not synchronization. The minute-1 gap is the GPU's clock, not the base: the
maintainer watched MangoHud during the runs, and the frame rate followed the GPU's frequency exactly;
both bases held the 60 fps cap at first. (The sensor lines agree: this run's GPU was held at 500 MHz
from 18:21:42, the Proton run's still at 629 MHz at the same point.) So with NTSync the two bases
perform the same on NFSMW, and Hangover's base, the default, gets fsync's gain without a new prefix.

### Ys IX with and without NTSync (2026-11-29)

Hangover's base, runtime `.7`, 1280x720, standing in one spot (as in 6.1), the phone on its charger;
measured at minute 6 (threads.py, then `wineserver-cost.sh`), frame times of minutes 0-5. NTSync off
through the new per-game switch (`UTDECK_NTSYNC=0` in its `utdeck-env`: `ntsync: off for this game`,
then `wineserver: using server-side synchronization.`, no NTSync object in any of its processes).

| | NTSync **on** (18:41) | NTSync off (19:35) |
|---|---|---|
| Start (skin) | 40 °C | 35 °C |
| fps by minute 0-5 | 63.6, 67.9, 48.1, 30.6, 26.4, 26.3 | 77.8, 64.0, 43.1, 30.2, 26.7, 26.5 |
| Minutes 0-5: fps, median, 1 % longest from | 45.4 fps, 17.4 ms, 44.1 ms | 46.3 fps, 17.6 ms, 40.2 ms |
| Hitches a minute (most in minutes 0-2) | 16.4 | 13.6 |
| GPU at its lowest step (231 MHz) from | 2 minutes in | 2.5 minutes in |
| wineserver (untouched, minute 6) | 16 % of a core, 3390 context switches/s | 18 % of a core, 6152 context switches/s |
| wineserver system calls | 4844 a second (ioctl, close and sendmsg among them) | 18191 a second (read, write, epoll) |
| fps untouched, then wineserver traced | 26.5, then 24.2 | 26.7, then 25.5 |
| Game threads / MainThread | 330 % / 80 % of a core | 301 % / 62 % of a core |

- No hang in either run (7 minutes each).
- The frame rate is the GPU's: both end at about 26.5 fps with the GPU at 231 MHz and the A720s at 499
  MHz. Minute 0 of the second run is higher because it started 5 °C cooler.
- NTSync takes three quarters of wineserver's system calls away, but its CPU time only from 18 to 16 %
  of a core: Ys IX's server traffic is mostly other requests, not waits. With NTSync the server also
  passes NTSync objects to the game (sendmsg, close: about 210 a second), so the game keeps making new
  ones.
- With NTSync the game's MainThread is busier for the same frames (80 % of a core against 62 %), the
  game's threads 330 % against 301 %. Likely: the game polls its objects without waiting, and each poll
  is now a cheap ioctl instead of a round trip, so the loop just runs more often. No cost here (the GPU
  is the limit); in a game held by the CPU it would be more heat for nothing, so worth watching.
- Different from 6.1: the game now runs above 60 fps at first (68-78), where 6.1 held 60 (runtime `.5`
  then had Mesa 26.2.5), so it heats up and is throttled sooner (6.1: GPU at its lowest from 4
  minutes, 33-34 fps at the end). Not a synchronization matter; noted for 6.7 (frame caps).

### Tales of Arise with and without NTSync (2026-11-29)

Hangover's base, runtime `.7`, 1576x720, render scale 50 %, the lowest preset, standing in one spot (as
in 6.1), the phone on its charger; measured at minute 4 as NFSMW, frame times of minutes 0-3.

| | NTSync **on** (19:58) | NTSync off (20:23) |
|---|---|---|
| Start (skin) | 42 °C | 37 °C |
| fps by minute 0-3 | 56.8, 59.8, 59.9, 59.8 | 59.9, 55.0, 55.1, 55.0 |
| Minutes 0-3: fps, median, 1 % longest from | 59.1 fps, 16.5 ms, 24.0 ms | 56.3 fps, 16.9 ms, 28.4 ms |
| Hitches by minute 0-3 | 68, 3, 3, 6 | 36, 51, 3, 4 |
| fps untouched (minute 4), then wineserver traced | 59.9, then 58.4 | 54.5, then 6.8 |
| wineserver (untouched) | 1 % of a core, 686 context switches/s | 16 % of a core, 13071 context switches/s |
| X4 / GPU at minute 4 | 79 % busy / 83 % busy at 231 MHz | 93 % busy / 73-75 % busy at 231-242 MHz |
| Game threads | 198 % of a core | 188 % of a core |

With NTSync the game holds its 60 fps cap through minute 4 with the X4 at 79 %; without it the X4 is the
limit (93 %) and the game stays at 55, though that run started 5 °C cooler. wineserver's load goes from
16 % of a core to 1 %, and tracing it no longer slows the game (58.4 against 6.8 fps). No hang in either
run. (6.1's cool start, runtime `.6` of 2026-11-28: 52-54 fps in minutes 1-3.5, wineserver 18 %.) The
second run's frames dipped for a few seconds after the trace and came back by themselves.

### What step 4 shows

| Game | Held by | NTSync |
|---|---|---|
| Need for Speed Most Wanted | the CPU, through wineserver | 38 to 60 fps on a cool phone, the same on both bases (fsync gains the same on Proton's) |
| Tales of Arise | the X4 | 55 to the 60 fps cap, the X4 from 93 to 79 % busy |
| Ys IX | the GPU | no change in frame rate; its server traffic is mostly not waits |

No game hung in about 25 minutes of measured play (two NFSMW runs, Ys IX, Tales of Arise). NTSync is used by every game on both bases wherever the module
is loaded (`UTDECK_NTSYNC=0` per game to opt out), so fsync stays what the maintainer called it: a proof
of concept, and the fallback on Proton's base where `/dev/ntsync` is missing. Games stay on Hangover's
base (NFSMW back on it: no new prefix needed for the gain).

### NTSync on older kernels (searched 2026-11-29)

The OnePlus Ace 5's port now builds the module into its image and loads it at every boot. For stone
(kernel 5.4) NTSync would be the only fast synchronization: 5.4 has no `futex_waitv`, so no fsync.

- No backport to 5.4 exists that we could find. The nearest is the
  [FlopKernel backport to Android's 5.10](https://github.com/FlopKernel-Series/flop_s5e8825_kernel/pull/24)
  (a Samsung Exynos 1280 kernel, merged 2026-10-30): the upstream driver built into the kernel, plus
  lockdep's newer assertion macros (`lockdep_assert`, `lockdep_assert_not_held`, `LOCK_STATE_*`) added
  to `lockdep.h` and `lockdep.c`. As a module those macros can be defined in the module instead: with
  lockdep off (stone's running config) upstream makes them empty anyway.
- What upstream's v6.18 driver needs, checked against stone's kernel tree (`5.4.302-qgki`, the running
  build in the stone port's `kernel/build`): everything is there except those lockdep macros.
  `compat_ptr_ioctl` (5.5 upstream) is in this Android 5.4; the driver uses no scoped locking; every
  symbol it calls is exported, `schedule_hrtimeout_range_clock()` too (the port's unflashed Halium 14
  build, `kernel/build-14`, does not export that one: it would need the GKI backport's own timer).
- stone's kernel takes modules (`CONFIG_MODULES=y`, no signing, `MODVERSIONS=y`), but is built with
  Clang CFI and LTO (*CFI* = a check that every indirect call lands on a valid function): the module must
  be built with the kernel's own toolchain and flags, through its build (`M=`), or the first call into
  it can stop the kernel.
- The Nothing Phone (1) runs 5.4 too, but its port is not ours, so it gets NTSync only if its port
  builds the module.

UTDeck needs nothing more for stone: runtime `.7` (and Proton's) use `/dev/ntsync` by themselves, and
the new `game-run.sh` (not yet on stone) logs it. The gain may be larger there: a wineserver round trip
costs 17-25 µs on stone against about 5 µs on the Ace 5 (stage 3.3).

### NTSync on stone (2026-11-29)

stone (Adreno 619, kernel `5.4.283~positron`, the Halium 14 build) got the module from its port (loaded,
`/dev/ntsync` `crw-rw-rw-`, taint `O` only), then runtime `.7` and the new scripts from UTDeck. The
kernel's only warnings since boot are the two `pm_qos_remove_request` ones from PulseAudio's ALSA
threads at 19.8 and 25.0 s, which stone's port records as older than the module (its
`roadmap-release.md`); the warning lists every loaded module, `ntsync(O)` among them.

`syncbench` in `prefix-utdeck-gfx`:

| | stone, **NTSync** | stone, `PROTON_NO_NTSYNC=1` (wineserver) | the Ace 5, NTSync / wineserver |
|---|---|---|---|
| One request (set or check an event) | 0.7 µs | 17.8 µs (ARM64), 43.4 µs (x86-64 through FEX) | 0.2-0.3 / 4.4 µs |
| Ping-pong, one round (two wake-ups) | 114.8-122.8 µs | 65.9-79.9 µs | 64.6-65.6 / 21.4-21.6 µs |
| `Sleep(0)`, no server | 2.30-2.62 µs | 2.07-2.12 µs | 1.68-1.72 / 0.82-0.88 µs |

A request costs 25 (ARM64) to 60 (through FEX) times less with NTSync on stone, against 15 to 20 times
on the Ace 5: stone's slow round trip is what NTSync removes. A hand-over between threads costs about
1.6 times the server's (on the Ace 5 three times).

#### ATRI on stone

Hangover's base, runtime `.7`, the busy scene of stage 3.3 (the game's fullscreen option), measured from
the moment the maintainer reported the scene (threads.py over 10 s, then `wineserver-cost.sh`).

| | NTSync **on** (21:56) | NTSync off (22:02) |
|---|---|---|
| Start (skin) | 35 °C | 36 °C |
| fps per second in the scene, before the trace | mostly 20-38 (40-118 before the scene) | mostly 20-38, the same sequence |
| fps untouched (20 s), then wineserver traced | 31.4, then 18.6 (-41 %) | 30.5, then 16.6 (-46 %) |
| wineserver (untouched) | 3 % of a core, 556 context switches/s; its calls: read, ioctl, epoll, write | 7 % of a core, 1066 context switches/s; read, write, epoll |
| Main thread | 90-96 % of a core, all on the big cores (A78, 2016 MHz) | 84-89 % of a core, the same cores |
| GPU | 31-34 % busy at 395-435 MHz | 31-45 % busy at 422-501 MHz |

Stage 3.3 (server-side synchronization, 2026-11-20): 26.1 fps in the same scene, and tracing wineserver
took it to 6.0 (-77 %).

No gain and no loss: the per-second frame rates in the scene follow the same sequence in both runs
("62 31 46 60 35 13 34 38 21 37 38" with NTSync, "62 31 42 51 30 13 33 36 21 33 38" without), so the
scene's animation and the game's own main thread set the pace, not the server: its traffic is small
(556-1066 context switches a second). Tracing the server costs about the same in both, from the requests
NTSync does not cover (window messages, timers; with NTSync the server makes its own NTSync calls for
them). Since stage 3.3 the runtime changed enough that its -77 % is not comparable. No hang.

#### Ys: Memories of Celceta on stone

Hangover's base, runtime `.7` (DXVK 2.7.1, chosen for the Adreno 619), a 3D area, NTSync on (17 NTSync
objects in the game): 60.1 fps untouched, the GPU 90 % busy at its top clock (700 MHz), so held by the
GPU; wineserver 9 % of a core, 1170 context switches a second (as Ys IX on the Ace 5: requests that are
not waits, and NTSync objects passed to the game); tracing it 54.0 fps (-10 %). The same as 6.3 on
runtime `.5` without NTSync (59-60 fps, the GPU at 700 MHz, 87 % busy). No new kernel warning.

Then 5 minutes of play (walking, fights, new areas): no freeze; 52-54 fps every minute, 5 gaps over 1 s
(the loading screens between areas). Two more kernel warnings came during the tests, at 22:01 and 22:05
(around ATRI's and Celceta's starts, when PulseAudio opens its output again), both the same older
`pm_qos_remove_request` warning from PulseAudio's `alsa-sink-Multi` thread.

So on stone: NTSync takes a request from 17.8-43.4 µs to 0.7 µs, ATRI (held by its own main thread)
and Celceta (held by the GPU) run as before, and nothing hung. (Goat Simulator, below, turned out to be
the game held by wineserver on stone.)

#### Goat Simulator on stone

The maintainer's find: at 640x480 the game ran at 30 fps, where it "could barely do 10" before NTSync.
Hangover's base, runtime `.7` (DXVK 2.7.1), Unreal Engine 3, 32-bit through FEX; measured during play.

| | NTSync **on** (22:21) | NTSync off (22:28) |
|---|---|---|
| Start (skin) | 41 °C | 41 °C |
| fps per second in the place | mostly 28-32 | mostly 13-18 |
| fps untouched (20 s), then wineserver traced | **30.6**, then 26.6 (-13 %) | 15.9, then 3.9 (-75 %) |
| NTSync objects in the game | 1582 (the other games: 17-85) | 0 |
| wineserver (untouched) | 10 % of a core, 1478 context switches/s | 30 % of a core, 9932 context switches/s |
| Busiest threads | RenderingThread 80-90 %, the game thread 56-61 %, dxvk-cs 35-37 %, FAudio 25 % | RenderingThread 31-37 %, the game thread 34 %, wineserver 30 %, dxvk-cs 10-14 % |
| Game threads, all | 277 % of a core | 150 % of a core |
| Big cores (cpu 6-7) / GPU | 91 % busy / 87-95 % busy at 700 MHz, its top clock | 68 % busy / 47-52 % busy at 571-649 MHz |

(The second run was measured 3.5 minutes in, when the maintainer reached the place; its first two
minutes, 37 and 29 fps, are the menu and loading, 39 fps flat.)

NTSync nearly doubles the game on stone: 15.9 to 30.6 fps (+92 %) in the same place. Without it the
game waits on wineserver (30 % of a core, ten thousand context switches a second, tracing it leaves 3.9
fps), the GPU is half idle and the game's own threads do half the work; with it, the waits leave the
server, the threads run, and the GPU at its top clock becomes the limit. Unreal Engine 3 keeps its
threads in step through many Windows events (1582 NTSync objects), each a slow round trip on stone
(17.8-43.4 µs). The maintainer's earlier "barely 10" fits the run without NTSync. The game's own
settings back afterwards (its `utdeck-env`, kept as `utdeck-env.before-6.4-ntsync` during the test).
