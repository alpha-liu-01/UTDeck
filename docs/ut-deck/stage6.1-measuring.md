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

## Status

- 2026-11-28: steps 1-3 done (the sampler changed and checked alone; the overlay read; `threads.py`).
- 2026-11-28: app 0.3.60 installed; Stray's baseline (held by heat; a busy `winedevice.exe` found).
- 2026-11-28: Tales of Arise's warm-start baseline (held by the CPU: the heat budget on the X4 alone).
- 2026-11-28: Ys IX's baseline (60 fps for 3.5 minutes, then 34: the GPU and the A720s at their lowest
  steps, the X4 alone at its top).
- 2026-11-28: Need for Speed Most Wanted's baseline (held by the CPU, 26 fps; wineserver the busiest of
  the four; its broken-up sound linked to the microphone it keeps open).
- 2026-11-28: NFSMW's sound with the mic open fixed in the port (P10) and rechecked here.
