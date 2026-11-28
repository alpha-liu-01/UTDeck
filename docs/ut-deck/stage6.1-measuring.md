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

## Status

- 2026-11-28: steps 1-3 done (the sampler changed and checked alone; the overlay read; `threads.py`).
- 2026-11-28: app 0.3.60 installed; Stray's baseline (held by heat; a busy `winedevice.exe` found).
