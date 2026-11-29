# Stage 6.1: measuring on the OnePlus Ace 5

Started 2026-11-28 ([stage6-roadmap.md](stage6-roadmap.md)). Goal: this phone's temperatures and
battery current in UTDeck's sampler and overlay, a per-thread view for a game run, and a baseline of
five games before any of stage 6's changes.

## Terms used here

- *thermal zone* = one temperature sensor as the kernel lists it (`/sys/class/thermal/thermal_zone*`,
  its name in `type`).
- *hwmon* = the kernel's other sensor interface, where desktop CPUs report their temperature; this
  phone has none.
- *udev property* = a name and value the system's device manager attaches to a device; a port can use
  one to describe a device whose driver reports odd units.

## Step 1: the sampler's sensors (2026-11-28)

What was wrong (stage 6 F1): the sampler took only zone names ending in `-usr` (`cpu-*-usr`,
`gpuss-*-usr`, `msm-skin-therm-usr`), as older Qualcomm kernels name them. This phone's 6.1 kernel names
them without it, and the skin the other way round: `cpu-1-2-0`, `cpuss-0`, `gpuss-0`, `skin-msm-therm`.
Every `.sensors` file said "0 CPU zones, 0 GPU zones, skin none". And the battery current: this phone's
charger driver reports `current_now` in mA, not µA (the port's stage 4, item 9), so the sampler's
division by 1000 printed 0.

Changed in `game-run.sh`:
- zones by kind, with or without `-usr`: `cpu-[0-9]*`, `cpuss-[0-9]*`, `gpuss-[0-9]*`, any `*skin*therm*`,
  `quiet-therm*`, and OnePlus's surface estimates `shell_*` (fed by its horae service on this port) as a
  new `surface=` figure where they exist;
- the battery current scaled by the udev property the port already declares for its UPower,
  `UPOWER_BATTERY_CURRENT_NOW_SCALE` (1000 here; no property: the kernel's µA, as before). No phone name.

Checked on the phone (the block run alone for 7 s, no game): "19 CPU zones, 8 GPU zones, skin
thermal_zone47, 3 surface zones, battery current scale 1000"; `cpu=32 gpu=33 skin=29 surface=27` at idle.
App 0.3.60 built with it (not installed yet).

## Step 2: the overlay's sensors (2026-11-28)

Read, not changed:
- GPU temperature: MangoHud reads KGSL's own `temp` file (33.5 °C at idle): works.
- CPU temperature: no hwmon here, so MangoHud's fallback takes the first `cpuss-*` zone it lists
  (`thermal_zone2`, `cpuss-1`, the CPU complex's sensor), not the hottest core (the port saw cores at
  79-94 °C). Whether that matters is read from the baseline (the sampler logs the hottest core).
- Battery power: current times voltage, with the current taken as µA: 1000 times too low here. To fix
  with the port's udev property in MangoHud's battery patch, in the next runtime (with stage 6.3's
  changes).

## Step 3: the per-thread view (2026-11-28)

`tools/ut-probe/threads.py SECONDS [TOP]` (read-only, as phablet): the game recorded by `game-run.sh`
(its whole process tree and the wineservers), the cores grouped by the kernel's `cpu_capacity`, each
group's load and clock, the GPU's, and for the busiest threads their share of one core, where they ran
by core size, and their `uclamp_min`. It replaces `threads.sh`, which assumed stone's layout.

## Step 4: the baseline

With app 0.3.60 (installed 2026-11-28, the maintainer's OK) and `threads.py`: Stray, Tales of Arise, Ys
IX, Need for Speed Most Wanted and Celeste, each from a cool phone, overlay Full, a few minutes in one
spot, then `threads.py 10`. The port's state: runtime `11.16-20261128`, the boost through `Boost1`
(`uclamp_min` 1024 on every thread), the port's thermal rules (skin 55 °C: GPU, A720s and A520s give
way; 62 °C: the X4, not below 2.5 GHz).

`threads.py` first missed the game: Wine detaches a game's processes, and Steam's `reaper` (a
subreaper) adopts them, so they are not below `game-run.sh`. It now finds them by the `WINEPREFIX` in
their environment.

**Stray** (2026-11-28, 12:52-13:00, 1280x720, the phone on its charger, battery full):

| Time in | Frame rate | GPU clock / allowed | X4 | A720 (cpu 2-4) | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- |
| 0-1 min (menu) | 60 | 231 / 903 | 3244 | 2707 / 3148 (the vendor's cap) | 72-86 °C | 32-39 °C |
| 1.5-4 min | 32, 28, 26, 25, 25 | 629-680 / 903 | 3244 | 2131-2707 | 94-97 °C | 41-54 °C |
| 4.5 min on | 21, 19, 18, 18, then 15 | 310 / 310, then 231 / 231 | 3244-3302 | 1497-2630 / 2188-2515 | 81-97 °C | 55-56 °C |

`threads.py` at about 6 minutes (throttled): the GPU 94 % busy at 266 MHz; the X4 74 % busy at 3255 MHz,
the A720s 45 % and 15 %, the A520s 64 % at 677 MHz (none of the game's threads there). The game's threads
162 % of one core, all with `uclamp_min` 1024: `RenderThread` 38.5 % (95 % of the time on the X4), the
game thread 17.5 %, the audio mixer 14.7 %, `dxvk-cs` 14.5 % (80 % on the A720s), wineserver 9.7 %.

What it says:
- Stray is held by heat, not by its threads: once the skin reaches 55 °C the GPU gives way first and
  ends at its lowest steps, while the X4 stays at its full clock and 84-97 °C. For a GPU-bound game the
  heat goes to the CPU and the GPU pays for it: stage 6.6 (the size of the boost) and the port's
  per-game thermal profile (its P1) are where that is decided.
- Even before throttling the GPU ran at 629-680 of 903 MHz: the port's governor item (P3).
- **A new loss**: a `winedevice.exe` (the one with `mountmgr.sys`, `ndis.sys`, `nsiproxy.sys`) used 30 %
  of an A720, unboosted, with one thread always woken: mostly in `ppoll` with 3 sockets open, so a socket
  that is always ready (most likely `nsiproxy.sys` reading the kernel's network change messages, which a
  phone with many modem interfaces sends often). To confirm with a trace and fix (stage 6.8, with 5.4's
  losses).

**Tales of Arise** (2026-11-28, 17:16-17:22, 1576x720, standing in one spot, the phone on its charger;
runtime `11.16-20261128.5`, app 0.3.64). Not from a cool phone: it started at skin 45 °C, warm from the
controller tests, so this is a warm-start baseline; a cool start is still to be taken.

| Time in | Frame rate | GPU busy, clock / allowed | X4 | A720 cpu 2-4 / 5-6 (allowed) | A520 (allowed) | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0-1 min | 60, then 54 | 36-55 %, 231 / 903 | 3244, 88-99 % busy | 2707 / 1612-2707 | 1459-1804 | 90-95 °C | 45-53 °C |
| 1-2 min | 48, 45 | 61-74 %, 231 / 770, then 422 | 3244 | 960-2707 / 499-960 (2438-3014) | 1344 (1344-2035) | 94-95 °C | 55-57 °C |
| 2-5 min | 43, 42, 38, 37, 36 | 46-64 %, 231 / 231 | 3244, 92-97 % busy | 499-2246 (499 from 3.5 min) | 364-672 (364) | 88-92 °C | 57-58 °C |

`threads.py` at 1.5 minutes (50 fps): the X4 89 % busy at 3244 MHz, the A720s 40 % and 14 %, the GPU
69 % busy at 231 MHz. The game's threads 178 % of one core: the game thread 47 % (90 % of the time on
the X4), `RenderThread` 37 % (60 % on the X4), a `TaskGraphThread` 22 %, `dxvk-cs` 15 % (90 % on the
A720s), wineserver 15 %; `winedevice.exe` only 2.8 %.

`threads.py` at 5 minutes (36 fps): the X4 95 % busy at 3206 MHz; the A720s 54 % and 31 % at 499 MHz,
their lowest step; the A520s 84 % at 364 MHz; the GPU 52 % busy at 231 MHz. The game's threads 200 % of
one core: the game thread 39 % (95 % on the X4), `RenderThread` 37 % (85 % on the X4), `dxvk-cs` 24 %
(now 70 % on the A720s at 499 MHz), a `TaskGraphThread` 22 % (85 % on the X4), wineserver 20 % (80 % on
the X4); `winedevice.exe` 4.8 %, on the A520s and A720s, unboosted.

What it says:
- Unlike Stray, Tales of Arise ends held by the **CPU**, not the GPU: at 36 fps the GPU is only about
  half busy at its lowest clock, while the X4 is 95 % busy. The port's thermal rules let every other
  cluster fall to its lowest step (the A720s to 499 of 3148 MHz, the A520s to 364 of 2265) and keep the
  X4 at its full clock, so the game thread, `RenderThread`, a task worker and wineserver all crowd onto
  that one core (`uclamp_min` 1024 sends them to the biggest), and what spills over (`dxvk-cs`) runs on
  an A720 at 499 MHz.
- So the heat budget goes almost entirely to one core, and the frame rate follows how much of the
  game's work fits on it: 60 to 36 fps in 4 minutes. A spread that keeps two A720s at a middle clock
  instead of the X4 at its top may give more frames for the same heat: the port's per-game thermal
  profile (P1) and UTDeck's placement and boost size (stage 6.6), measured against this run.
- `winedevice.exe`'s busy loop seen in Stray (30 % of an A720) is not here (3-5 %): it may depend on
  what the game does with the network, or on the moment; to be looked at with stage 6.8.

**Tales of Arise from a cool start** (2026-11-28, 23:25-23:31, the same spot and settings: 1576x720,
render scale 50 %, the lowest preset; runtime `11.16-20261128.6`, app 0.3.65). Started at skin 41 °C.

| Time in | Frame rate (per 30 s) | GPU busy, clock / allowed | X4 | A720 cpu 2-4 / 5-6 (allowed) | A520 (allowed) | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0-1 min | 60, 59 | 52-59 %, 231 / 903 | 3244-3302, 90-100 % busy | 1612-2707 / 499-2246 | 1248-1804 | 87-95 °C | 47-51 °C |
| 1-3.5 min | 52, 53, 54, 54, 54 | 72-74 %, 231 / 903 | 2688-3244, 90-92 % busy | 2707 / 2438-2707 | 1132-1459 | 92-94 °C | 53-55 °C |
| 3.5-6 min | 52, 48, 44, 42, 39 | 54-71 %, 231 / 629, then 231 | 3244, 87-93 % busy | 2438, 2035, 1401, then 614 / 499-1075 (as allowed) | 1017, then 364 (as allowed) | 87-91 °C | 55-56 °C |

`threads.py` at 6 minutes (39 fps): the X4 94 % busy at 3246 MHz; the A720s 45 % and 28 % at 499 MHz; the
A520s 84 % at 364 MHz; the GPU 53 % at 231 MHz. The game's threads 190 % of one core: the game thread
40 % (65 % on the X4), `RenderThread` 35 % (55 % on the A720s), `dxvk-cs` 21 %, a `TaskGraphThread` 20 %
(90 % on the X4), wineserver 18 %. Hitches: 17 and 14 in the first two minutes (worst 534 and 236 ms),
then 6-12 a minute, the worst 59-74 ms. Memory: the game 2.2 GB, 4.7 GB free, 699 MB in swap.

What it says, against the warm start:
- A cool phone buys about two and a half minutes at 52-54 fps (the warm start was at 45 by 2 minutes),
  then the same slide: at skin 55 °C the port's rules cut the A520s, the A720s and the GPU's allowed
  clock step by step (from 3.5 minutes on), the X4 stays at 3244, and the frame rate follows down to
  39 fps at 6 minutes, toward the warm run's 36. So the end state does not depend on the start: Tales
  of Arise is held by the X4 alone once the skin set point is reached.
- Even before any limit, the GPU stays at its lowest clock while 72-74 % busy, and the frame rate is set
  by the X4 at 90-100 %: 52-54 fps is what one core gives this game. More frames need the game's work
  spread off the X4 (stage 6.6's placement) or a level that holds two A720s higher at the X4's cost
  (6.9), not a higher GPU clock.
- Hitches go on all run long here (6-12 a minute after loading), unlike Celeste and NFSMW: the X4 at
  90 % and more leaves no room for a late frame, the case 6.1's per-frame times and fsync (6.4) are for.

**Ys IX** (2026-11-28, 19:46-19:53, 1280x720, standing in one spot, the phone on its charger; runtime
`11.16-20261128.5`, app 0.3.64). Started at skin 37 °C, close to a cool start.

| Time in | Frame rate (per 30 s) | GPU busy, clock / allowed | X4 | A720 cpu 2-4 / 5-6 | A520 | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0-2 min | 55 (loading), 60, 59, 58 | 79-85 %, 578-629 / 903 | 3244, 88-95 % busy | 2707 / 2707 | 1344-1804 | 94-97 °C | 37-55 °C |
| 2-4 min | 57, 50, 60, 56 | 77-94 %, the cap moving between 231 and 903 | 3244 | 2438-2707 / 1612-2707 | 902-1344 | 93-95 °C | 55-57 °C |
| 4-5.5 min | 42, 37 | 92-93 %, 231 / 231 | 3244, 96-97 % busy | 1920, then 1190 / 1612, then 844 | 364 | 95 °C | 56-57 °C |
| 5.5-7 min | 34, 33, 34 | 60-83 %, 231 / 231 | 3244, 89-94 % busy | 499 / 499 | 364 | 90 °C | 57 °C |

`threads.py` at 2 minutes (60 fps): the X4 88 % busy at 3244 MHz, the A720s 63 % and 52 % at 2707 MHz,
the GPU 83 % busy at 574 MHz. The game's threads 357 % of one core: `MainThread` 82 % (75 % of the time
on the X4), the draw thread `PH3_DrawThreadR` 55 % (80 % on the A720s), `dxvk-cs` 27 %, wineserver 15 %,
and ten `libcpu` worker threads at 11-14 % each, almost all on the A720s.

`threads.py` at 5 minutes (about 30 fps): the GPU 84 % busy at 231 MHz; the X4 90 % busy at 3244 MHz;
the A720s at 1459 and 1143 MHz and falling; the A520s 85 % busy at 364 MHz. The game's threads 310 %:
`MainThread` 57 % (all on the X4), the draw thread 30 %, wineserver 20 %, `dxvk-cs` 15 %, the workers
11-15 % each.

`threads.py` at 7 minutes (34 fps): the GPU 83 % busy at 231 MHz; the X4 94 % busy at 3244 MHz; both
A720 groups at 499 MHz, their lowest step (68 % and 53 % busy); the A520s 84 % at 364 MHz. The game's
threads 333 %: `MainThread` 53 %, the draw thread 29 %, a worker 22 %, wineserver 21 %, `dxvk-cs` 17 %;
`winedevice.exe` not among the busiest.

What it says:
- 60 fps holds for about 3.5 minutes, with the GPU at 578-629 of its 903 MHz (the governor item, P3,
  again) and the skin past 55 °C from 1.5 minutes on. The thermal rules then take the GPU to its lowest
  step first (4 minutes in, about 40 fps), then the A720s to theirs (5.5 minutes in), and the frame rate
  ends at 33-34 fps.
- At the end it is held by both sides: the GPU at its lowest clock, and the game's spread-out work
  (ten workers, the draw thread, `dxvk-cs`, mostly on the A720s) on cores at 499 MHz, while the X4 alone
  keeps 3244 MHz. Ys IX spreads its work more than Tales of Arise, so it pays the most for cutting the
  A720s: the clearest case for a heat budget that keeps the A720s and the GPU at a middle step rather
  than the X4 at its top (the port's P1, UTDeck's stage 6.6).
- Memory is no limit: the game held 3.5 GB, 1.9 GB stayed free, swap did not grow.

**Need for Speed Most Wanted** (2012, 32-bit, through FEX; 2026-11-28, 20:05-20:13, 1576x720, standing in
one spot, the phone on its charger; runtime `11.16-20261128.5`, app 0.3.64; started through the EA app,
whose processes count in the game's tree). Started at skin 42 °C.

| Time in | Frame rate (per 30 s) | GPU busy, clock / allowed | X4 | A720 cpu 2-4 / 5-6 | A520 | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.5-2 min | 58, 49, 39 | 37-71 %, 231-366 / 903 | 3244, 93-98 % busy | 1075-2707 / 499-1708 | 1132 | 93-95 °C | 49-54 °C |
| 2-4 min | 40, 39, 33, 32 | 66-90 %, 231-366 / 231-680 | 3244, 89-94 % busy | 2035-2707 / 1497-2515 | 364-902 | 95-96 °C | 55-56 °C |
| 4-8 min | 30, 26, 26, 26, 26, 25 | 66-77 %, 231 / 231 | 3244, 98 % busy | 499 / 499 (from 5 min) | 364 | 92-99 °C | 56-57 °C |

`threads.py` at 2 minutes (about 40 fps): the X4 90 % busy, the A720s 36 % and 19 % at 2.4 and 2.3 GHz,
the GPU 71 % busy at 382 MHz. The game's threads 208 % of one core: `dxvk-cs` 54 % (75 % of the time on
an A720), the main thread 37 % (85 % on the X4), wineserver 26 % (75 % on the X4), more game threads at
9-19 %, `dxvk-queue` 9 %.

`threads.py` at 7 minutes (26 fps): the X4 98 % busy at 3244 MHz; the A720s 35 % and 20 % at 499 MHz;
the A520s 78 % at 364 MHz; the GPU 68 % busy at 231 MHz. The game's threads 194 %: `dxvk-cs` 43 %, the
main thread 27 %, wineserver 24 %, game threads 10-13 %, `dxvk-queue` 12 %; `winedevice.exe` 6 % on the
A520s, unboosted.

Hitches (F14's rough count): 10 seconds of 44 in the first minute (720 ms at most, the loading), none
after it (the longest frame 42-83 ms at 26-40 fps).

What it says:
- Held by the **CPU**, as Tales of Arise: the GPU has room at its lowest clock (66-77 % busy) while the
  X4 is 98 % busy. Its work is a translated 32-bit game's: the X4 carries the main thread and most of
  the game's other threads, and what spills over (`dxvk-cs`, `dxvk-queue`) runs on A720s at 499 MHz.
  60 fps lasts less than a minute.
- **wineserver at 24-26 % of a core**, the most of the four games: the clearest case for fsync (6.4).
- No hitches after the first minute: a steady, low frame rate.
- **The sound broke up** (the maintainer). Not the game's threads: Wine's DirectSound mixer
  (`wine_dsound_mix`) uses 0.6 % of a core and no game thread waits more than 0.09 ms for one. The game
  also **records from the microphone** the whole time (a source output, 11025 Hz mono, most likely its
  voice chat), which keeps the phone's input (`source.primary_input`) running next to its output. With
  it running, the game's playback buffer in PulseAudio was under 2 ms in 10 of 40 samples (4 a second,
  lowest 0.2 ms: a buffer that runs dry); with the input suspended by hand
  (`pactl suspend-source source.primary_input 1`), in none (lowest 9.2 ms, mean 24.4 ms instead of 18.9). The maintainer, by ear: the sound clean with the input suspended. The
  input released again after the game closed.
  PulseAudio's own main threads also waited as long for a core as they ran (8-14 %), on an A520 at
  364 MHz (stage 6.6's placement).
- **Fixed in the port** (its item 17, UTDeck's P10, image of 2026-11-28 22:02): PulseAudio's droid
  source now reads the microphone in a thread of its own, so a program's record-latency queries no
  longer hold the server. Rechecked with the game running and its mic open: the playback buffer mean
  29.7 ms, lowest 13.0 ms, none of 40 samples under 2 ms (better than with the input suspended before);
  the recording at its full rate (100.0-100.3 % at 11025, 44100 and 48000 Hz). The maintainer: sound
  usable with the recording on.

**Celeste** (FNA, 64-bit; 2026-11-28, 23:04-23:10, 2780x1264 (the panel's own size), standing in one
spot, the phone on its charger, battery full; runtime `11.16-20261128.6`, app 0.3.65; the DualShock 4
clone, read through Wine's Xbox 360 copy, since Steam Input does not serve the game). Started warm, at
skin 49 °C, right after a short Stray run.

| Time in | Frame rate (per 30 s) | GPU busy, clock / allowed | X4 | A720 cpu 2-4 / 5-6 | A520 | Hottest CPU zone | Skin |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0-5.5 min | 58 (loading), then 60 for every 30 s | 36-37 %, 231 / 903 | 3302 (one sample 1708), 44-48 % busy | 614-2707 / 499-844, 10-17 % busy | 556-1459, 46-58 % busy | 65-80 °C | 49-50 °C |

`threads.py 10` at 5 minutes: the X4 37 % busy at 2965 MHz mean, the A720s 11 and 17 %, the A520s 48 %, the
GPU 36 % at 231 MHz. The game's main thread 37.9 % of a core (85 % of it on the X4), all the game's
threads 58 % of one core; wineserver 3.7 %, `winedevice.exe` 3.6 % (on the A520s, uclamp 0).
Hitches: 10 in the first minute (loading, worst 424 ms), then none in 4.5 minutes, the worst second's
frame 31 ms.

What it says:
- **Nothing holds it**: 60 fps (the game's own cap) with the GPU at its lowest step and the X4 at half
  load; no device gave way, and skin stayed at 49-50 °C (it did not rise from a warm start). The
  frame time is steady after loading. Celeste is the light end of the set: the reference for what a
  game costs when nothing is held.
- **The A520s are the busiest cluster after the X4**, at 46-58 %, and the game's threads hardly run
  there: that is the system's own work (the compositor's path, PulseAudio, interrupts: the port's P2).
  In the heavier games it is a cost paid on top; here it is most of what the phone does besides the
  game.
- The X4 sits at 3.3 GHz for 45 % load because the boost asks for it (`uclamp_min` 1024 on every game
  thread), not because the game needs it: a smaller boost for a light game (stage 6.6's boost size,
  6.9's levels) would save heat and battery here, where nothing else limits the frame rate.

## Step 5: every frame's time (F14, 2026-11-28)

The `.frames` file has one line a second, so stutters could only be counted roughly: seconds whose
longest frame is over twice their mean. Now Wine keeps every frame:

- Wine patch 0031 (Proton's base: 0027), on top of 0007: with `UTDECK_FRAMETIMES` set, each process
  that draws keeps each frame's time (since its previous present, in microseconds, a little-endian
  32-bit number) and appends them to `<run>.frametimes.<pid>` once a second, with one write, next to
  the per-second line. One stored number per frame and about 240 bytes a second at 60 fps; one file per
  process, so a launcher drawing at the same time does not mix in. Runtimes `11.16-20261128.7` and
  `proton11.0-20261128.3`.
- `tools/ut-probe/frametimes.py RUN [--from S] [--to S] [--short]` reads a run: the frame rate, the
  frame times' median, the 1 % and 0.1 % longest frames (the time from which the slowest 1 % or 0.1 %
  start, and the frame rate it stands for, the usual "1 % low"), the worst frame, the hitches (a frame
  over twice the median of the 60 frames before it), and the same per minute. A gap over 1 s (a pause,
  a loading screen that draws nothing) is counted on its own and left out.
- `game-run.sh` sets the variable and adds the summary to the run's `.log` when the game ends.

Checked with Celeste (2026-11-28, 23:48-23:51, installed with the maintainer's OK): the same 7941
frames as the `.frames` file over the first 133 s, the same worst frame each minute (407.4, 46.4,
28.9 ms). The whole run, from its `.log`: 193.8 s, 11571 frames, 59.7 fps; median 16.7 ms, the 1 %
longest from 20.5 ms (48.7 fps), the 0.1 % from 42.1 ms; 16 hitches. The per-second count had seen 7 in
the first minute where there were 10: several hitches can fall in one second.

From here on, a run is judged on its 1 % longest frames and its hitches a minute as well as its frame
rate.

## Step 6: the sensors on stone (2026-11-29)

Checked on stone (kernel 5.4, `-usr` zone names) by running the sampler's code from a temporary file,
then with app 0.3.66 and runtime `11.16-20261128.8` installed (the maintainer's OK):
- The sampler: both clusters (`c0-5`, `c6-7`), the skin (`sdm-skin-therm-usr`), the board sensor
  (`quiet-therm-usr`), GPU load and clock. It counted 22 CPU zones where stage 5.1 had 12: step 1's
  wider pattern also took stone's `cpu-*-step` zones (a cooling step's copy of the same sensor, the same
  values). `game-run.sh` now skips `*-step` zones: 12 again.
- The overlay's GPU temperature: KGSL's own `temp` file reads 0 on stone, so the overlay would have
  shown 0 °C. MangoHud patch 0005 takes the hottest `gpuss-*` zone (never a `-step` one) when KGSL reads
  nothing; unchanged where KGSL reads (the OnePlus Ace 5). With PvZ Replanted on stone: the overlay
  showed the GPU at 49 °C (the maintainer), the sampler's `gpu=` 49-50 over the same seconds (GPU 95 %
  busy at 700 of 700 MHz).
- The overlay's CPU temperature: no hwmon on stone either, so MangoHud takes the first `cpuss` zone
  (`cpuss-0-usr`), as on the OnePlus.
- The battery current: stone's `battery/current_now` is in mA (-392 where the charger's `sm5602_bat`
  reads -392000 µA) and negative while charging, so `bat_mA` reads 0. The port's to fix, with the udev
  property `UPOWER_BATTERY_CURRENT_NOW_SCALE=1000` as the OnePlus Ace 5's port does (handed to
  stone-ut).

## The five games side by side

At the port's state (its thermal rules, the boost through `Boost1`), standing in one spot, overlay Full,
the phone on its charger. Hitches: seconds whose longest frame is over twice their mean (F14's rough
count, from the `.frames` file); the loading minute is left out of "after loading". Stray's and Ys IX's
counted afterwards from their `.frames` files.

| Game | Picture | Skin at start | Frame rate | Held by, at the end | At the end: X4 / A720s / GPU (MHz) | Skin at the end | Hitches after loading |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Stray | 1280x720 | 32 °C | 60 (menu), 25-32 at 1.5-4 min, 15-18 from 4.5 min | the GPU (heat) | 3244-3302 / 1497-2630 / 231 of 231 | 55-56 °C | 7 in the second minute, then none (worst 68-99 ms at 15-18 fps) |
| Tales of Arise, warm | 1576x720 | 45 °C | 60 → 36 in 5 min | the X4 alone (95 % busy) | 3206 / 499 / 231 of 231, 52 % busy | 57-58 °C | 3-10 a minute, 90-130 ms |
| Tales of Arise, cool | 1576x720 | 41 °C | 60, then 52-54 to 3.5 min, 39 at 6 min | the X4 alone (94 % busy) | 3246 / 499 / 231 of 231, 53 % busy | 55-56 °C | 6-14 a minute, worst 59-236 ms |
| Ys IX | 1280x720 | 37 °C | 60 for 3.5 min, 33-34 from 5.5 min | the GPU and the A720s | 3244 / 499 / 231 of 231 | 57 °C | 0-6 a minute, worst 36-279 ms |
| Need for Speed Most Wanted | 1576x720 | 42 °C | 58 → 26 by 4 min, 25-26 to 8 min | the X4 (98 % busy; 32-bit through FEX) | 3244 / 499 / 231 of 231, 66-77 % busy | 56-57 °C | none (worst 42-83 ms) |
| Celeste | 2780x1264 | 49 °C | 60 throughout (its cap) | nothing | 3302, 45 % busy / 614-2707 / 231 of 903, 36 % busy | 49-50 °C | none (worst 31 ms) |

Read across:
- Every game that is not light ends at the same place: skin 55-58 °C, the port's set point, with the
  A720s at 499 and the GPU at 231 (its lowest steps) and the X4 at its top. What then sets the frame rate
  is how much of the game's work fits on the X4 (Tales of Arise, NFSMW) or how much the GPU does at
  231 MHz (Stray, Ys IX). One thermal order cannot suit both kinds (F13, stage 6.9).
- A cool start only delays that end (Tales of Arise: 2.5 minutes more at 52-54 fps, then the same
  slide).
- Hitches are worst where the X4 has no room left (Tales of Arise, all run long); where the frame rate is
  steady and low (NFSMW, Stray at the end) they stop after loading.
- The A520s carry the system's own work in every game (46-86 % busy, mostly not the game's threads):
  the port's P2.

## Status

- 2026-11-28: steps 1-3 done (the sampler changed and checked alone; the overlay read; `threads.py`).
- 2026-11-28: app 0.3.60 installed; Stray's baseline (held by heat; a busy `winedevice.exe` found).
- 2026-11-28: Tales of Arise's warm-start baseline (held by the CPU: the heat budget on the X4 alone).
- 2026-11-28: Ys IX's baseline (60 fps for 3.5 minutes, then 34: the GPU and the A720s at their lowest
  steps, the X4 alone at its top).
- 2026-11-28: Need for Speed Most Wanted's baseline (held by the CPU, 26 fps; wineserver the busiest of
  the four; its broken-up sound linked to the microphone it keeps open).
- 2026-11-28: NFSMW's sound with the mic open fixed in the port (P10) and rechecked here.
- 2026-11-28: Celeste's baseline (60 fps, nothing held; the A520s busy with the system's own work).
  The five games' baselines are done.
- 2026-11-28: Tales of Arise from a cool start (52-54 fps for 3.5 minutes, then down to 39 at 6: the same
  end state as the warm start, held by the X4). Step 4 done.
- 2026-11-28: the five games side by side (6.1's table).
- 2026-11-28: every frame's time kept (step 5: Wine patch 0031 / 0027, `frametimes.py`), checked with
  Celeste.
- 2026-11-29: the sensors on stone (step 6): the sampler's `-step` zones skipped, the overlay's GPU
  temperature from the GPU zones where KGSL reads 0 (MangoHud patch 0005); the battery current's unit
  handed to stone's port. 6.1 done.
