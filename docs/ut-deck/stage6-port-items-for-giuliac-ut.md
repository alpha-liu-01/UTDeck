# For giuliac-ut: what UTDeck's stage 6 leaves to the port

Written 2026-11-28 in UTDeck's repository, to be copied into giuliac-ut. UTDeck's side of the same
work is UTDeck's `docs/ut-deck/stage6-roadmap.md`; the numbers here come from the port's own stage 3
notes (`docs/stage3-display-performance.md`) and from the phone (read-only, 2026-11-28).

Each item is something only the port can do: vendor services, the kernel, Mir and Lomiri, the vendor's
values. UTDeck asks for them through interfaces in its own namespace and never names a phone, as with
`DisplayTiming1` and `Boost1`.

## Status and order (2026-11-30, P7 updated and done, P12 added 2026-12-02)

UTDeck's stages 6.1 to 6.5 are done, 6.7 on the Ace 5 too. Read on the phone that day: `sched_fmax_cap`
`1804800 2707200 2707200 2147483647` at idle (lifted only while a game holds P1), `core_ctl` parks cpu 5-6
and cpu 7 at idle (`min_cpus` 0), the GPU's governor `msm-adreno-tz` with its own tunables.

| Item | State | Needed for |
|---|---|---|
| P5 NTSync | done (`2225fba`, in the kernel, every boot) | |
| P8 a pad's raw node | done (`70-giuliac-gamepad-hidraw.rules`) | |
| P10 playback while recording | done (`4f49be0`) | |
| P11 a CPU floor in a user's cgroups | done (`5b4005f`) | |
| **P1** "game in front" | **done** (2026-11-30, image `41880290...`; see P1 below); both follow-ups fixed the same day (the perf lock's client, a bridge across a hot level switch), image `7c8a38d7...`; asked next from 6.9's measurements and done the same day: the skin stages at 62/66 °C with a battery guard, and clock ceilings in a hold (`HoldProfile`, version 2), image `23d2818b...`; floors not done (only if the ceilings are not enough) | used by UTDeck's 6.6 (the caps lifted during a game) and 6.9 (the levels, then the profiles) |
| P3 the GPU governor | **done, no change** (2026-11-30; see P3 below): in Stray the limit was the 55 °C rule, not the governor | for 6.6: a GPU-bound game needs P1's level 4 or 5, or the GPU ends at 231 MHz after about 2 minutes |
| **P2** the system's work off the game's cores | open | before 6.6 (recommended): 6.6's first step moves UTDeck's helpers and Steam onto the A520s, where Lomiri's render thread, PulseAudio and most interrupts partly run today |
| P4 the frame's way to the panel | open | later: large, and UTDeck's limiter adapts to the latency |
| P6 Q-Sync for power | open | later: only if it measures lower power |
| **P7** X11 with the GPU | **done in the port** (2026-12-02, giuliac-ut `c761e81`, `tools/xwayland/`: Xwayland with a libhybris glamor backend and DRI3, `XwaylandShm: false`); in image `612d5204...`, installed on the Ace 5 and read there the same day (the image's Xwayland on `:0` without `-shm`, on the GPU). One correction from UTDeck: MAILBOX is not safe either (see "Checked in UTDeck" under P7) | x86-64 Linux games that present only through X11 (UTDeck's stage 7.3: Aperture Desk Job), OpenGL (GLX) games, and possibly Steam's own interface; UTDeck's side is [x11-with-the-gpu.md](x11-with-the-gpu.md). **Asked 2026-12-02:** opaque (depth-24) windows reach Lomiri as `BGRA_8888` and are blended with what is behind them (see P7, "Asked from UTDeck's step 3"); **fixed in the port the same day** (`xwayland-0003`, Xwayland `9c7cc4f5...`, in image `3f6be1ed...`, installed on the Ace 5 the same day); checked by UTDeck: the right fix for now, at two GPU copies per frame for a fullscreen opaque game (see P7, "Checked in UTDeck: the opaque fix"); **its optimization C done in the port the same day** (`mir1-0002` and `xwayland-0004`: an opaque game's buffers flipped again, no copy; live-tested, in image `bada4daa...`, installed on the Ace 5 the same day (boot clean); see P7, "Done in the port: opaque windows without copies"). **Asked 2026-12-02:** a landscape X screen for games held sideways; **done in the port the same day** (Lomiri patch 0002, `qtmir-0004`, `mir1-0003`: the X screen follows Lomiri's orientation, screen-sized X11 windows go fullscreen; live-tested, in image `d06696b4...`, installed on the Ace 5 the same day (boot clean); see P7, "Asked from UTDeck: a landscape X screen") |
| P9 smaller items | open | only if a measurement asks |
| **P12** Mir's warning on every game frame | **done** (2026-12-02, `tools/mir1/`; Lomiri logged 0 lines in 20 s of Celeste, 1200 before); installed on the Ace 5 by the maintainer the same day (the packaged path holds `5a26e728…`, no bind mount, after a boot at 10:50) | every game: Lomiri logs one line per frame (3600 a minute at 60 fps); see P12 |
| **P13** Lomiri aborts when a minimized X11 window is activated | **fixed in the port** (2026-12-02, `tools/qtmir/` `qtmir-0003`, qtmir's server library `46b1afe7...`; live-tested, in image `67923212...`, installed on the Ace 5 the same day (boot clean); see P13, "Done in the port") | X11 games that minimize themselves on focus loss (SDL), Desk Job first |
| **P14** Lomiri undoes an X11 game's fullscreen right after it starts | **fixed in the port** (2026-12-02: `mir1-0004`, the real cause, in Mir; `qtmir-0005`, the race UTDeck read in Lomiri; live with Desk Job: 6 of 6 starts fullscreen, 3 played into the level with no GPU fault; in image `5006d032...`, installed on the Ace 5 on 2026-12-03 (boot clean); see P14, "Done in the port") | X11 games that ask for fullscreen right after mapping (Desk Job), or before it (SDL2) |
| **P15** lower resolutions for X11 games | asked (2026-12-03, see P15 below): Xwayland emulates a smaller mode by itself (no `wp_viewporter` in Mir), screen-shaped modes, fit with bars, touch scaled; **done in the port the same day** (`xwayland-0005`, and `mir1-0005`: Mir's X11 window manager keeps a fullscreen window at its game's mode's size; live-tested with a test client; giuliac-ut `16a020d`, on the Ace 5 since a boot at 17:49; read and checked in UTDeck, see P15, "Checked in UTDeck"); with a game in UTDeck: stage 7.5, L12 | X11 games held by the GPU at the full size (UTDeck stage 7.5, L12: Desk Job at 2780x1264) |
| **P16** touch controls for X11 games | asked (2026-12-03, see P16 below): Xwayland sends fingers on UTDeck's touch controls to UTDeck's input helper instead of the X client, as UTDeck's Wine does for Windows games; **done in the port** (2026-12-06, `xwayland-0007`, Xwayland `66163a00...`; live-tested with a stand-in helper; in image `17b04117...`, installed on the Ace 5 the same day (boot clean)). **Changed from the ask, the maintainer's choice:** the controls cover the whole screen, bars included, not the game's picture, so UTDeck's drawing and the lookup disagree for a picture with bars until UTDeck draws the controls outside the picture (see P16, "Done in the port") | UTDeck stage 8.3's on-screen gamepad for Linux games (Desk Job); stage 7.5, L16 |
| **P17** scale a picture smaller than its fullscreen window | asked (2026-12-03, see P17 below): Xwayland scales a fullscreen window's presented picture when it is smaller than the window, with P15's scaling; **done in the port the same day** (`xwayland-0006`; live-tested with a test client presenting DRI3 frames, in the overlay for the next image; see P17, "Done in the port"); **Desk Job does not reach it yet:** its swapchain is the window's size, because UTDeck's Mesa allows no other on X11; asked from UTDeck: a Mesa change (see P17, "Found with Desk Job"); **works with Desk Job** once UTDeck's Mesa 0013 allows the smaller swapchain (2026-12-03: 1576x720 filling the screen, 6.2 W against 8-10 W at 2780x1264; see P17, "Checked in UTDeck") | X11 games that make only their picture smaller and expect the compositor to scale it, as on the Steam Deck (UTDeck stage 7.5, L12: Desk Job, which P15 does not reach) |
| **P18** a rootful Xwayland window that is an app's and fullscreen | **asked** (2026-12-06, see P18 below): the port's Xwayland, started rootful by an app (`-geometry WxH -fullscreen`), gives its window the app id from an environment variable, and goes fullscreen (no top bar) without `wp_viewporter` when its size is the output's; **added 2026-12-07** (see P18, "Addition"): the window starts hidden, is shown and hidden on UTDeck's request, and a close from Lomiri hides it instead of ending the X server; **done in the port the same day** (`xwayland-0008`, Xwayland `590527b3...`: `XWAYLAND_APP_ID`, fullscreen unscaled without a viewport, `XWAYLAND_HIDDEN` and the root window's `_XWAYLAND_SHOWN`; live-tested with a test client; on the Ace 5 with the next image; see P18, "Done in the port") | UTDeck stage 8.8: Steam's own interface on a rootful Xwayland of UTDeck's, shown on the GPU as part of UTDeck's card |
| **P19** give a background process's GPU memory back | **asked** (2026-12-07, see P19 below): UTDeck marks the processes of Steam's interface "background" in the GPU driver (KGSL) while a game runs and "foreground" after it, so the driver can push their GPU memory out; today the switch (`/sys/class/kgsl/kgsl/proc/PID/state`) is root's only; **done in the port the same day** (`Performance1` version 3: `GpuBackground(au pids, u pid) -> (u id, au set)`, `GpuForeground(u id)`; kernel patch 0010, `/proc/sys/vm/shrink_module`, so the driver pushes the memory out at the call and not only when memory is short; kernel `6.1.175-halium-g101ab54c2109` and image `b3ca51e8...` installed on the Ace 5 (boot clean); see P19, "Done in the port"); **checked in UTDeck** (2026-12-07: 288 of Steam's 312 MB pushed out within 4 s, all back within 2 s of the game's end; see P19, "Checked in UTDeck") | UTDeck stage 8.8 (way A): Steam's interface on the GPU keeps 42-700 MB of GPU memory, which the cgroup reclaim UTDeck uses during games does not reach |

UTDeck's 6.7 (the display choices in the app) needs nothing more from the port (`DisplayTiming1` runs)
and can be done meanwhile.

## P1. A "game in front" interface: `io.github.alphaliu01.utdeck.Performance1`

What Android's performance HAL does for a game, which nothing does here (port item 12):
- `sched_fmax_cap` is `1804800 2707200 2707200 2147483647` until a hint lifts it: the A520s at 1.8 of
  2.27 GHz, both A720 clusters at 2.7 of 3.15 and 2.96 GHz (the vendor's
  `init.kernel.post_boot-pineapple_default_2_3_2_1.sh`, a resource of `perf2-hal`'s
  `commonresourceconfigs.xml`);
- `core_ctl` parks cpu 5-6 and cpu 7 at idle (`min_cpus` 0), so a game can start on five cores;
- the thermal order (item 23): the X4 last suits a translated game; another program may want another.

Proposed: one call when a game comes to the front and one when it leaves (or its process ends, as
`RequestCap` holds by pid), with a profile name ("translated game"). The service sends the vendor's own
hints (the perf HAL's hint IDs for a game, as Android does) rather than writing the files, so the vendor
values stay the vendor's. Lifting the cap is a vendor value: the maintainer's OK first (port item 12's
open question). UTDeck calls it from `game-run.sh` when the service exists.

The profiles (added 2026-11-28, UTDeck's stage 6.9): five thermal balance levels, one chosen per game in
UTDeck. 1 CPU max (today's rules: the GPU and the A720s give way first, the X4 last); 2 CPU (the X4 and
the A720s held at a middle step, the GPU first); 3 balanced (every device steps together); 4 GPU (the
A520s and A720s first, the X4 held at a middle step); 5 GPU max (the GPU last, the X4 first). The steps
and set points are the port's, checked against the vendor's values; the skin set point and the vendor's
own limits stay the same at every level (a level only changes which device gives way first). Why: in
UTDeck's baseline Stray ends held by the GPU, Tales of Arise by the X4 alone, Ys IX by the GPU and the
A720s at 499 MHz, so one order cannot suit all three.

### Done in the port (2026-11-30)

giuliac-ut's `docs/stage3-display-performance.md`, item 12, "a 'game in front' interface"; image
`41880290...`. Checked from UTDeck the same day (read-only):

- `io.github.alphaliu01.utdeck.Performance1` (`/io/github/alphaliu01/utdeck/Performance1`, D-Bus
  activated, ends 5 minutes after the last hold): `Hold(u level, u pid) -> (u id)` (level 0 is the
  port's default, 1), `Release(u id)`; properties `Version` 1, `Levels`
  (`1 cpu-max, 2 cpu, 3 balanced, 4 gpu, 5 gpu-max`), `Level`, `Boosting`. As `RequestCap`: held until
  the process ends, the newest hold wins, level 1 and the vendor's caps after the last.
- The caps: a perf lock through the vendor's perf HAL with exactly the cap resources of its
  "Performance mode" (`sched_fmax_cap` for the four clusters and the partial halt cap to none), put back
  by the HAL. The maintainer's choice: the caps only, not that mode's raised minimum clocks, uclamp
  boost, cache vote or idle bias; `core_ctl` still parks the fast cores at idle (to be judged in 6.6).
  At idle: `1804800 2707200 2707200 2147483647` and 1190400, the vendor's.
- The levels, one rule file each (level 1 is the boot's), all at the same skin set points (55 °C,
  released below 53; 62 °C, below 59) and the vendor's own limits above them; each floor an entry of
  its device's table (cpu2-4 2188.8 MHz, the upper of its two middle steps of 32; cpu5-6 2035.2; cpu7
  2112.0, at level 1 2496.0; the GPU 680 MHz):

| Level | At 55 °C | At 62 °C |
| --- | --- | --- |
| 1 cpu-max | the GPU, the A720s, the A520s | the X4, not below 2496 MHz |
| 2 cpu | the GPU, the A520s | the A720s and the X4, down to their middle steps |
| 3 balanced | every device | |
| 4 gpu | the A520s, the A720s, the X4 down to its middle step | the GPU |
| 5 gpu-max | the X4, the A720s, the A520s | the GPU, not below 680 MHz |

**A follow-up for the port: a level switch on a hot phone.** `set_level()` stops thermal-engine, sets
all five devices it steers to state 0 (no limit) and starts it again (the engine does not release a
device it stops controlling, so the reset is needed), and the engine steps each device down one level
per 5 s sample. With the skin already past a set point, the devices run without their limit until
stepped back: up to about 75 s for the X4 (15 steps were seen at level 1), 45 s for the GPU (9), and
with the caps lifted. It happens when a game starts on a phone still hot from the last one with
another level (and at the last release, on an idle phone). The vendor's own limits stay (cpufreq at 90
°C, the GPU at 95 °C, core pauses at 108 and 110 °C), so it is no damage risk, but it overshoots the
skin limit chosen in item 23. To try: reset only the devices the new level does not steer, or give a
device both levels steer its earlier state back; first a test of what the engine does with a device
already at a state when it starts (a switch with the skin above 56 °C, the states read every second).

Done in the port (2026-11-30, giuliac-ut's `docs/stage3-display-performance.md`, item 12, "the perf
lock's client and a level switch on a hot phone"; image `7c8a38d7...`). The test, with probe
rules at 30 °C standing in for a hot skin: on a restart the engine itself sets every device it steers
whose sensor is past the set point to no limit, then steps it again from 0. It leaves a device it steers
but that is cool, and one it does not steer, at the state it had. So neither suggestion above can work
inside the engine. Instead, the maintainer's choice, a bridge:
- Before the switch, every throttled device is held at the clock limit in force then, through the
  kernel's user limit (`scaling_max_freq` of the cluster's policy; the GPU's `devfreq/max_freq`), which
  the kernel combines with the engine's (the lower wins). The held clock is never below the new rule's
  floor.
- A bridge ends when the engine has stepped the device back to its state, when the sensor is below the
  new rule's clear point (or the new level has no rule for the device), or after (state + 2) samples.
- Only values already in force are written.

Live, from state 7: the GPU (still hot) was held at 500 MHz while the engine stepped back, then went on
down from 422 MHz with no jump. The X4 (with a floor) was held at its floor. The devices cool under the
new rules or not steered by them were released at once. Afterwards, every user limit was back at the
top. On a phone in use, a hot switch now keeps each device's limit.

**A second follow-up, found from UTDeck (2026-11-30): the perf lock is dropped after 6-10 s.** In
UTDeck's first game with the hold (Stray, level 4; UTDeck's `stage6.9-thermal-levels.md`), the level
worked but `sched_fmax_cap` read the vendor's values throughout, with the service still holding its
lock. A hold from a shell (level 1, no engine restart) lifted the caps at once, and they came back after
6.2 s and 9.4 s. The cause: Android's container has a pid namespace of its own (`NSpid` of the perf HAL:
3453 outside, 839 inside; Android's init 1856 and 1), and `PerfHal._reserved()` passes the service's own
tid and pid (48611), which do not exist inside it. The HAL checks its clients through
`/proc/<pid>/status` (`libqti-perfd.so`: "Client %u does not exist, remove lock (handle=%d) associated
with client") and removes the lock at its next check. Ways to fix it (the port's choice):
- a keeper process inside the container for each hold (started with `lxc-attach`, its inside pid read
  from `NSpid` in `/proc/<outside pid>/status`), passed as the client and ended at the release; the HAL
  then also drops the lock by itself if the keeper dies;
- or a long-lived process inside the container (its init, 1) as the client, with the release left to
  the service and its crash clean-up (`--reset`, `ExecStopPost`), as today.
To check after it: a hold of 90 s or more with `sched_fmax_cap` read every second (the earlier tests
read within the first 10-15 s, before or near the HAL's check).

Done in the port (2026-11-30, the same section; image `7c8a38d7...`): the first way. For each
lock the service starts a keeper inside the container: `lxc-attach` runs a shell that prints its own pid
there (`echo $$`, so no `NSpid` lookup) and becomes `cat` on a pipe from the service. That pid is passed
as both tid and pid. The release ends the keeper, and if the service ends in any other way, the pipe
closes and the keeper with it, so the HAL drops the lock by itself. The HAL's check runs at irregular
times: with the old client, the lock went after 17 s in one test and outlived 30 s in another. Live:
- a lock for a keeper held for 95 s, then for 240 s (`sched_fmax_cap` read every second);
- a keeper ended with no release: the caps were back 14 s later;
- through D-Bus, `Hold(4, a 110 s process)` as phablet: the caps lifted the whole time, then level 1 and
  the vendor's caps.

On image `7c8a38d7...`, `Hold(4, a 70 s process)` as phablet kept the caps lifted for all 70 s, then
level 1 and the vendor's caps came back. 6.9's measurements can use it.

UTDeck's part: `game-run.sh` holds `Performance1` with the game's level and process when the service
exists (as it holds `RequestCap`); done 2026-11-30 (6.9's first step), a per-game level in the app comes
with 6.9.

### Asked from UTDeck's 6.9 measurements (2026-11-30)

UTDeck measured Stray at levels 1, 3 and 4 and Tales of Arise at levels 1 and 2, 10 minutes each on
image `7c8a38d7...` (UTDeck's `stage6.9-thermal-levels.md`). The caps stayed lifted in every run. What
the runs showed:
- At a skin stage the phone can spend about a fixed power; a level only decides who loses it. The engine
  steps each device once per 5 s from the top, and the GPU has 12 steps where the CPUs have about 30, so
  the mix it lands on follows the step counts and the order, not the game: Stray at level 4 ended with
  the X4 at its 2112 MHz floor and the A720s at 499 MHz (their lowest) while the GPU had room (23.4 fps);
  at level 3 the GPU fell to about 300 MHz in 2 minutes (17.9 fps); at level 1 to 231 MHz (13.8 fps).
  Tales of Arise at level 1 ran the X4 at 3.3 GHz and the A720s at 499 MHz while two of its threads
  needed fast cores (47.5 fps); at level 2, which keeps the A720s until 62 °C, it held its 60 fps cap.
- Both games use 2-2.5 cores in all, no thread a full one: the mix that suits them is a big core and
  three medium cores at reasonable clocks, with the GPU at a reasonable clock.
- Where every device a 55 °C rule steers reached its lowest or its floor, the skin settled at 58-59 °C,
  between the stages; at level 2 it sat at 62 °C. The battery reached 46-47 °C (the phone on a PC's port
  at 500 mA, discharging about 850 mA during the games).

The maintainer's answers the same day: only the device's safety limits the temperatures (the phone is
held in a controller), so the skin stages may go to 62/66 °C; and the mix should be chosen rather than
left to the throttling, with frame caps first. Asked from the port:

1. **The skin stages at 62 and 66 °C, with a guard on the battery.** `skin-msm-therm` reads hotter than
   the surface (horae's estimate is about 11 °C below it), so 62/66 °C there is not 62/66 °C on the
   phone. What the device needs stays the vendor's: read from the device tree (`oplus,comm`): the
   battery's charging thresholds `batt-them-thr` -10, 0, 5, 12, 16, 35, 45, 53 °C (the regions the
   vendor's charger switches at; above 53 °C it most likely stops charging, to be confirmed in the
   charger's code or by its log), power off at 72 °C (`poweroff_high_batt_temp`) and 77 °C
   (`poweroff_emergency_batt_temp`); the CPUs' own limits at 90 °C and the GPU's at 95 °C. A higher skin
   stage moves the battery up too, so a rule on the battery's sensor (every device stepped down when it
   passes a set point below 53 °C, with a margin) keeps the charger in its normal regions whatever the
   skin stage is.
2. **A clock profile in `Hold`.** Optional ceilings with the level, for example `HoldProfile(u level, a(su)
   ceilings, u pid)` or a dictionary, whichever the port prefers: a maximum clock for each CPU policy
   and for the GPU, set through the kernel's user limits (`scaling_max_freq` of the policy, the GPU's
   `devfreq/max_freq`) for as long as the hold lasts, and put back at the release and by `--reset` after
   a crash. These are the files the level-switch bridge already writes, and the kernel applies the lower
   of the user limit and the engine's, so the thermal rules stay underneath as the safety net. Each
   ceiling a value of the device's own table (the service rounds a request down to the nearest entry and
   reports what it set), never above the table's top: a ceiling only lowers a clock. Why: with the
   ceilings at a mix the phone can hold (for example the X4 2.5 GHz, cpu2-4 2.0 GHz, the GPU 500 MHz) and
   a frame cap, the phone should settle there instead of throttling into a worse mix; the Steam Deck does
   the same with its power and GPU clock limits. A property listing each device's table (`a(sau)` by
   policy name, and the GPU's) lets UTDeck offer only real values without naming a phone. The newest
   hold's profile wins, as its level does.
3. **Floors, if the profile is not enough:** the levels' floors set so that the order of the cut no longer
   matters as much (the A520s and cpu5-6 first, then the X4, cpu2-4 and the GPU each down to a floor).
   Second to 2, since floors that together need more than a stage allows move the skin up to the next
   stage.

UTDeck's side meanwhile: a power reading (the USB input and the battery), and frame caps with smaller
boosts at the current levels (Stray 30 fps at level 4, Tales of Arise 45 fps at level 2), so the profile
can be judged against them.

#### Done in the port (2026-11-30)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 23 and 12: the skin stages at 62/66 °C, a
battery guard and clock ceilings"; image `23d2818b...`, which boots with the new level 1 rules
active.

1. **The stages and the guard.** The maintainer's values:
   - stage 1 at 62 °C, released below 60 °C;
   - stage 2 at 66 °C, released below 63 °C;
   - the battery guard at 50 °C, released below 48 °C. That is 3 °C under the vendor's 53 °C region
     boundary (`batt-them-thr` confirmed on the phone: -10, 0, 5, 12, 16, 35, 45, 53 °C; power off at 72
     and 77 °C).

   Every level keeps its order and floors and gets five more rules, one per device, on the kernel's
   `battery` zone. Tested first with probe rules: the engine takes `battery` as a sensor, and of two
   rules on one device the stricter wins. All five level files load with every section active as
   written. Level 1 (the boot's rules) changes the same way, so a phone without a game also runs at
   62/66 °C.
2. **Clock ceilings.** `Performance1` version 2 (`Hold` and the rest unchanged):
   - `HoldProfile(u level, a(su) ceilings, u pid) -> (u id, a(su) set)`: each ceiling is (device, kHz),
     0 for none. The devices are `policy0`, `policy2`, `policy5`, `policy7` and `gpu`, with every clock
     in kHz, the GPU's too. Each ceiling is rounded down to an entry of the device's table (below the
     lowest, the lowest), and the call returns what was set.
   - Property `Tables` (`a(sau)`): each device's clocks in kHz, lowest first. The X4's includes its four
     boost clocks up to 3302.4 MHz, which its cpufreq lists apart.
   - Property `Ceilings` (`a(su)`): the ceilings in force now; it is in `PropertiesChanged`.
   - The newest hold's ceilings win, as its level does; a plain `Hold` has none.
   - They are set through the kernel's user limits, shared with the level-switch bridge (each limit the
     lower of the two). The thermal rules stay underneath.
   - They are put back at the release, and by `--reset` after a crash.

   Live as phablet: `HoldProfile(4, policy7 2500000, policy2 2000000, gpu 500000, a 40 s process)`
   returned `policy2` 1920000, `policy7` 2496000, `gpu` 500000. The user limits held those for all 40 s,
   then every limit was back at the top. An unknown device name is refused with the list of names. The
   phone was idle, so a clock held under a ceiling in a game is still to be seen in UTDeck's `.sensors`.
3. **Floors:** not done, as asked: only if the ceilings are not enough.

## P2. The system's own work off the cores a game needs

Port item 12: Lomiri's render thread, USC (`Mir/Comp`), the vendor's composer HAL, PulseAudio and 59 %
of all interrupts sit partly on cpu 0-1; the Android side's `top-app` and `foreground` cpusets are
empty. Which cores each of them should use (the A520s for audio and interrupts, the A720s for the
compositor and composer, so a frame's path is never on a 379-capacity core) is the port's, judged by
item 17's swap-to-commit latency on a cool phone. UTDeck's stage 6.6 places the game and UTDeck's own
helpers. P1 is best in place before UTDeck's 6.6, since lifted caps and unparked cores change what
that tuning measures.

## P3. The GPU governor

Port item 6, measured in item 23's run: `msm-adreno-tz` holds 310 to 578 MHz at 70 to 83 % busy with
all 12 levels allowed. Its own tunables only (as stone's `mod_percent`), never the frequency table.

### Measured in the port (2026-11-30)

giuliac-ut's `docs/stage3-display-performance.md`, item 6, "the governor in a game". Nothing changed in
the image.

- **The tunable works.** `devfreq/mod_percent` (the vendor's 100) is honoured. The other tunables,
  `dcvs_tuning_*`, are undocumented and stay at 0.
- **The governor already reaches the top.** With a synthetic GPU-bound load through the vendor's GL
  driver, 100 already reached 903 MHz (90 fps, 903 MHz 81 % of the time); 150, 200 and 300 gave nothing
  more. Where the panel caps the frame rate, a higher value only raises the clock (300: 903 MHz at 35 %
  busy against 500 MHz at 62 %), which costs power and heat.
- **In Stray, the thermal rule set the clock.** The game ran at 720p, standing still, at level 1
  (no hold), the phone charging:
  - On a cool phone the GPU was at 903 of 903 MHz at 77 to 89 % busy.
  - From a 55 °C skin, stage 1 stepped its maximum down one step every 5 s: 903 to 231 MHz in about a
    minute. It then stayed at 231 to 366 MHz while the skin sat at 55 to 56 °C, because it steps back
    up only below 53 °C.
  - Stray went from 75 fps (36 s in) to 41 (56 s) and then 14 to 21 fps (from 107 s).
  - Alternating 100 and 200 every 20 s in that state changed nothing: the GPU was at its allowed
    maximum in every sample, 87 to 97 % busy.
- **For UTDeck:** the clocks UTDeck read as the governor's (6.3 to 6.5) need the GPU's allowed maximum
  beside them (`/sys/class/kgsl/kgsl-3d0/devfreq/max_freq`, or the `.sensors` log's "cur/max"). Where
  the two are equal, the thermal rule set the clock. For a GPU-bound game, P1's level 4 (the GPU's
  rule at 62 °C) or level 5 (floor 680 MHz) is what keeps the GPU up.
- **Skipped:** item 23's run (310 to 422 MHz at 73 to 83 % busy, nothing throttled) is not explained by
  Stray's. An A/B on a cool phone could test `mod_percent` there, but the maintainer skipped it: under
  the current thermal rules the GPU holds 903 MHz for only a few seconds, too short to measure.
  `mod_percent` stays at the vendor's 100.

## P4. The frame's way to the panel

Lomiri commits about 19.5 ms (plus or minus 3) after a frame is handed over (item 17): two refreshes of
latency, and its spread is what keeps 40 fps on 120 Hz a few percent uneven. Stone's present-fence fix
(item 2) and a direct display plane for a fullscreen game (item 18, step 2) are the port's. UTDeck's
limiter and phase search already adapt to whatever the latency is.

## P5. NTSync

Item 21. Updated 2026-11-29, when UTDeck's stage 6.4 measured fsync on Proton's base: on Need for Speed
Most Wanted (32-bit, the most wineserver load of 6.1's games) fsync took wineserver from 21-26 % of a
core to 1 % and the game from 38-39 to 60 fps on a cool phone. NTSync does the same work in the kernel,
with Windows' own rules, and both UTDeck bases can use it, so the maintainer chose to try it next and
compare it with fsync. *NTSync* = the kernel driver behind `/dev/ntsync` (Linux 6.14) that implements
Windows' events, mutexes and semaphores, so a Wine program waits on them without asking wineserver.

### What the port does

1. **The driver source.** Upstream's `drivers/misc/ntsync.c` and `include/uapi/linux/ntsync.h` from
   v6.18 (identical to v6.17), plus upstream fix `61611481f7b5` ("ntsync: reject wait ioctls with zero
   owner", four lines). Not needed on this kernel:
   - the timer change of the existing GKI backport below: this Halium kernel exports
     `schedule_hrtimeout_range_clock()` (`out/kernel/Module.symvers`), which stock GKI trims away;
   - upstream fix `180a232ea780` (time namespaces): it calls `do_timens_ktime_to_host()`, which this
     kernel does not export, and nothing on the phone runs Wine in a time namespace;
   - the later upstream changes (`kzalloc_obj`, `FD_PREPARE`): new kernel APIs only, no behaviour.
   The driver uses no scoped locking (`guard()`), so the hand rewrite item 21 expected is not needed.
2. **The build.** An external module, the same way as `hci_vhci.ko` (`tools/build-rootfs.sh`: `make
   -C kernel/sm8650 O=out/kernel M=... modules` with `clang-r563880c`), the `vermagic` checked against
   `out/kernel/include/config/kernel.release` (`6.1.175-halium-g401c752bf56d`), and signed with the
   build's own key (`out/kernel/certs/signing_key.pem`, `scripts/sign-file`). The kernel checks
   signatures but does not require them (`CONFIG_MODULE_SIG=y`, no `MODULE_SIG_FORCE`): unsigned, it
   still loads but marks the kernel tainted.
3. **The first load, by hand.** `insmod` after the phone has booted, only with the maintainer's OK at
   that moment, then: `/dev/ntsync` present as `crw-rw-rw-` (the driver sets mode 0666 itself since
   upstream `fa2e55811ae2`, so a udev rule is likely unnecessary: check), `dmesg` free of warnings, and
   the existing backport's `test/ntsync_test.py` passing. Then UTDeck's tests (below).
4. **Loading at every boot, only once proven.** A systemd unit after the session is up, never in early
   boot, with a guard: a marker written before `insmod`, removed after 60 s stable; a marker still
   there at the next boot means the last load crashed the phone, so that boot skips the module and
   switches it off. Why: the GKI backport below first loaded its module at boot and left its device in
   a boot loop that ended in a factory reset; its fixed version loads 15 s after boot with this guard.
5. **What UTDeck needs from the port:** only `/dev/ntsync`, readable and writable by phablet, and the
   module named `ntsync` (UTDeck's logs read `/sys/module/ntsync`). No D-Bus interface.

Risk: a bug in the driver is a kernel crash (the phone reboots), not damage; it touches no hardware
value. Until it has run games for a while, it stays loaded by hand.

### Existing backports (searched 2026-11-29)

- [The412Banner/ntsync-ayaneo-pocket-fit-g3gen3](https://github.com/The412Banner/ntsync-ayaneo-pocket-fit-g3gen3)
  (GPL-2.0, 2026-10): upstream 6.17 for a Snapdragon G3 Gen 3 handheld's stock Android 14 kernel
  (`6.1.75-android14-11`, GKI), built with clang against `android14-6.1-2024-05_r1`. The closest to
  this port: the same kernel family and architecture, tested with Proton 11 and a game (DiRT Showdown),
  with a test script. Its only change to upstream is the timer replacement, not needed here.
- [ActiumDev/debian-ntsync-dkms](https://github.com/ActiumDev/debian-ntsync-dkms) (GPL-2.0, 2025-03):
  upstream 6.14 as a DKMS package for Debian Bookworm (Linux 6.1, x86). Older driver, a desktop kernel.
- The AUR's `ntsync-dkms`: users report build failures on kernels before about 6.12.

### What UTDeck does (its stage 6.4)

- Proton's base already uses `/dev/ntsync` (its own copy of the header) and prefers it over fsync;
  `PROTON_NO_NTSYNC=1` turns it off. Hangover's base is rebuilt with `linux/ntsync.h` (the same v6.18
  header) and gets the same switch through a small Wine patch, as upstream Wine has none.
- `game-run.sh`: a per-game `UTDECK_NTSYNC=0` (ARMDeck saw NTSync hang Subnautica) and a log line naming
  the synchronization in use.
- Measured with `syncbench` and `wineserver-cost.sh` on NFSMW against fsync (stage 6.4's numbers), then
  on other games before NTSync is a default.

## P6. Q-Sync's frame-driven mode for power

Item 18: with config 3, Q-Sync mode 3 and the 30 Hz minimum, the panel refreshes once per frame (about
45 times a second for a 47 fps game instead of 120). It does not make frames even on this panel, but it
may lower the power during games. If it measures lower, `RequestCap` (or P1) can use it while a game
holds the panel.

## P7. X11 with the GPU

Items 19 and 20: Xwayland with libhybris glamor, then OpenGL inside X11 programs. Hidden Steam's
interface is drawn by llvmpipe on Xvfb today; how UTDeck would use Xwayland for it (Steam must stay
invisible) is decided once item 19 runs.

### Update 2026-12-02: what UTDeck's stage 7.3 found

UTDeck's `docs/ut-deck/stage7-roadmap.md` (7.3) has the details. Item 20 as written ("OpenGL inside X11
programs" through libhybris) does not reach the programs that now need X11 most, so this update says
what they need instead.

**Who needs X11 on this phone.**
1. **x86-64 Linux games that present only through X11**, run under FEX (the x86 emulator) in Steam's
   container. The first one found is Aperture Desk Job (Source 2). Its Vulkan renderer links `libxcb`
   itself and creates its surface with `vkCreateXcbSurfaceKHR`, and it has no Wayland code, so moving its
   SDL to Wayland did not help. Other engines are likely the same (many Unity builds, not checked yet).
   These games draw with **UTDeck's x86-64 Mesa** (Turnip over KGSL, zink for OpenGL). An x86 program
   cannot load libhybris, whose Android libraries are ARM64 code, so a libhybris GL inside X11 programs
   is of no use to them.
2. **Hidden Steam's interface** (ARM64, on its own Xvfb `:50`, drawn by llvmpipe). Steam's SDL3 has no
   Wayland, and its web helper needs an X11 window. Its EGL is UTDeck's ARM64 Mesa, not libhybris:
   libhybris's EGL fails in Steam's processes ("cannot allocate memory in static TLS block").

**What such a client needs from the X server.** Mesa 26.3's Vulkan presenting on X11
(`src/vulkan/wsi/wsi_common_x11.c`; zink's OpenGL on X11 goes through the same code):
- **DRI3 and Present**, for the GPU path: the client draws into its own GPU buffers (KGSL memory, as
  dma-bufs), hands them to the X server as pixmaps (DRI3 `PixmapFromBuffers`) and presents them
  (Present). Without DRI3 Mesa refuses: "No DRI3 support detected - required for presentation". DRI3 1.2
  with Present 1.2 adds format modifiers; 1.4 explicit sync, which is not needed.
- **Without DRI3, only a CPU path:** `MESA_VK_WSI_DEBUG=sw` reads each frame back and sends it through
  the X socket as `PutImage`. Mesa uses MIT-SHM (shared memory) for that only when DRI3 and Present are
  both offered, so on a server without DRI3 each frame (3.7 MB at 1280x720) crosses the socket.

**Read on the Ace 5 (2026-12-02).** Lomiri's Xwayland runs as `:0`: `Xwayland :0 -rootless -listen ...
-wm ... -terminate -shm`. It is started on demand by Mir's own X11 support (the `-wm` socket is Mir's X
window manager) and exits when its last client closes. Its extensions: BIG-REQUESTS, Composite, DAMAGE,
DOUBLE-BUFFER, GLX, Generic Event Extension, MIT-SHM, Present, RANDR, RECORD, RENDER, SHAPE, SYNC,
X-Resource, XC-MISC, XFIXES, XFree86-VidModeExtension, XINERAMA, XInputExtension, XKEYBOARD, XTEST,
XVideo, XWAYLAND. **No DRI3** (DRI3 comes with glamor). Hidden Steam's Xvfb `:50` has the same list
without DRI3 either.

**The catch for glamor through libhybris: importing the client's buffers.** DRI3 means Xwayland takes
in the client's dma-bufs. The description of the Lomiri presenting patch UTDeck's Mesa carries (written
for Droidian's phoc, not tested against this phone's EGL) says the vendor's Android EGL cannot import
dma-bufs. That is why Lomiri offers no `zwp_linux_dmabuf_v1`, and why UTDeck's Vulkan presents through
android_wlegl's gralloc buffers instead. So glamor with a plain `EGL_EXT_image_dma_buf_import` would
probably not accept these clients' pixmaps. Ways that could work, to be judged in the port:
1. **DRI3 buffers turned into Android buffers.** Xwayland takes the client's dma-buf fds, stride and
   format, imports them on the Android side as a native buffer (the reverse of what android_wlegl's
   server does), and makes an `EGLImage` of it (`EGL_NATIVE_BUFFER_ANDROID`) for glamor. To answer
   first: whether the vendor's gralloc can import a KGSL dma-buf that Turnip exported.
2. **Fullscreen pass-through.** Xwayland's Present can flip: a fullscreen window's buffer goes to the
   compositor as a `wl_buffer` with no copy. Here it would have to go as an android_wlegl buffer, the
   kind Lomiri accepts. For a fullscreen game this is the efficient path; windows that are not
   fullscreen can still be composed by glamor.
3. **DRI3 with a copy.** Xwayland accepts the dma-buf and copies it into its own buffer on the CPU. That
   is one copy instead of the client's readback and the socket, but still a copy per frame.

Whichever is chosen, a buffer Xwayland cannot use should be refused at `PixmapFromBuffers`, so Mesa sees
the error at once, rather than failing later when it is drawn.

**Practical points for a game.**
- **Starting Xwayland.** UTDeck starts games from systemd user units, not through Lomiri's launcher.
  With `-terminate` and start on demand, UTDeck needs a documented way to have `:0` running before an
  X11 game starts (a call, or socket activation), or to keep it while a game holds it.
- **Fullscreen and landscape.** An X11 game's window in rootless Xwayland should become fullscreen and
  landscape as UTDeck's Wayland games do (UTDeck's Wine patches 0020 and 0022 do this on the Wayland
  side).
- **Input:** touch and the controller reach the game through Xwayland (the controller also through SDL's
  own device reading).
- **Hidden Steam** must stay invisible. A rootless Xwayland window would show on the screen, so Steam
  may well stay on its Xvfb; P7 matters most for the games.

**Test clients UTDeck can give the port.** UTDeck's Mesa is built for Wayland only today, for ARM64 and
x86-64 (`tools/mesa-build/build-zink.sh`, `TARGET=x86_64`). For P7 tests UTDeck can build either with X11
too, then: x86-64 `vkcube` (X11) and `es2gears_x11` from UTDeck's x86 system (`tools/fex-rootfs/`) under
FEX with `DISPLAY=:0`, and Aperture Desk Job through Steam (`utdeck-linux`). Without DRI3 they can only
use the CPU path above, which is the baseline to measure P7 against.

**What UTDeck does meanwhile.** UTDeck had proposed the CPU path (Mesa with X11 and
`MESA_VK_WSI_DEBUG=sw` on Lomiri's `:0`) to get X11 games running at once, at a cost of a few copies per
frame. The maintainer chose to do P7 first (2026-12-02). UTDeck's x86-64 route is otherwise in place:
Steam's FEX tool, the soldier container, UTDeck's x86-64 Turnip as the graphics provider, and Wayland
games drawing on the GPU (stage 7.3).

### Read in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 19 and 20, read first". Read only, nothing
changed on the phone:
- **Xwayland** is Ubuntu's 23.2.6 package. UBports' wrapper adds `-shm` on hybris devices, so every X11
  window reaches Lomiri as shared memory drawn by the CPU. Its glamor and DRI3 need GBM and `wl_drm` or
  `zwp_linux_dmabuf_v1`, which this phone does not have.
- **Starting it:** Lomiri itself holds `:0`, and Mir starts Xwayland when the first client connects
  (and again after `-terminate` ends it). A game only has to connect to `:0`, so UTDeck needs no call or
  socket of its own.
- **Lomiri** (Mir 1.8.3) takes GPU buffers only through libhybris' `android_wlegl`: Mir has no
  `zwp_linux_dmabuf_v1` and no `wl_drm`.
- **The vendor's EGL** has no `EGL_EXT_image_dma_buf_import`; it makes images from Android (gralloc)
  buffers only. Turnip's shareable buffers come from `/dev/dma_heap/system`.
- **Mesa 26.3's X11 swapchain** sends its own buffers with `PixmapFromBuffers`. If `DRI3Open` gives no
  device it assumes the same GPU, so the missing DRM device does not stop it. With DRI3 and Present
  offered, its CPU path uses MIT-SHM too.
- **Earlier work:** UBports' focal `xwayland-hybris` had a glamor backend that makes window pixmaps
  gralloc buffers and hands them to the compositor as `android_wlegl` buffers. It offered a hybris-only
  `drihybris` instead of DRI3. Xwayland 23.2.6 still has the backend layer it plugs into.

Proposed in the port: Xwayland 23.2.6 rebuilt with that backend and standard DRI3, `-shm` off. The open
question is the client's direction (`PixmapFromBuffers`): whether the vendor's gralloc accepts a handle
built around Turnip's dma-buf. If not, a CPU copy in Xwayland, or UTDeck's X11 swapchain changed to
draw into the server's pixmaps (`BuffersFromPixmap`), as its Wayland swapchain does with
`android_wlegl`. Tested next on the phone, with test programs only.

### Tested in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 19 and 20: the first phone tests", with
`tools/phone-debug/gralloc-import-probe.py` (Python run over ssh, nothing installed):
- **Gralloc's handles** are QTI's: 2 fds (pixels, a 32 KB metadata buffer, both from the `qcom,system`
  heap) and 26 ints. They are linear even for GPU-only usage, with rows padded to 64 pixels.
- **The answer to the open question:** yes. A handle built around a dma-buf from `/dev/dma_heap/system`
  (Turnip's heap) imports through the vendor's mapper and works as an `EGLImage`: the GPU reads what the
  CPU wrote, and the CPU reads what the GPU drew. That held with A's metadata, with new zeroed metadata,
  and with a copy. So `PixmapFromBuffers` can take Turnip's buffers with no copy.
- **The limit:** the vendor's driver takes the pitch from its own rule (64 pixels), not from the handle.
  A 304-pixel pitch gave shifted rows and GPU page faults in the test's own process. The server has to
  refuse any buffer whose pitch is not the width padded to 64 pixels, or that is too small for that.
  Turnip's linear images use the same rule (`fd6_layout.c`) unless their layout is given explicitly.
  **Corrected in UTDeck (2026-12-07):** the driver's rule is the width padded to 64 pixels, plus 256 more when
  that is a multiple of 512 (measured for every width from 1 to 3000 through libhybris: widths 449-512, 961-1024,
  1473-1536, 1985-2048 and 2497-2560 differ; UTDeck's `x11-with-the-gpu.md`, "Mesa patch 0017"). The port's
  Xwayland was right all along (it asks gralloc for the pitch of each size); only this description was short,
  and Turnip, which uses 64 alone, now gives X11 swapchain images the driver's row length (Mesa patch 0017).
- **For UTDeck to check:** that its Turnip gives the X11 swapchain dma-buf export, and what pitch its
  swapchain images get.

### Built in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 19 and 20: Xwayland with a hybris backend and
DRI3". In the overlay for the next image:
- **Xwayland:** Ubuntu's own 23.2.6 rebuilt with a glamor backend for libhybris (`tools/xwayland/`), plus
  `XwaylandShm: false` in the deviceinfo. X11 drawing is on the GPU.
- **DRI3 1.2:**
  - The modifier list is LINEAR only.
  - `PixmapFromBuffers` takes a buffer from `/dev/dma_heap/system` with no copy, if its pitch is the
    width padded to 64 pixels and it is big enough.
  - Anything else is refused: another pitch, a short buffer, UBWC. Each refusal leaves a line on
    Xwayland's standard error ("glamor hybris: refusing ...").
  - `DRI3Open` fails, so Mesa assumes the same GPU.
- **Live test:**
  - A Python X11 client did what Mesa's swapchain does, and it worked both ways.
  - The three bad cases were refused.
  - A window was composited by Lomiri in the right colours.
  - No GPU fault.
- **For UTDeck:**
  - A game through X11 is the next test.
  - Use MAILBOX: in FIFO, Mesa on Xwayland does not wait for a frame's fence before presenting, and
    KGSL may not give implicit sync.
  - Xwayland runs until Lomiri stops, so a changed Xwayland takes effect only after a Lomiri restart
    or a reboot.

### Checked in UTDeck (2026-12-02)

Read on the Ace 5 (read only, image `612d5204...`): `/usr/bin/Xwayland` is `6fe3d315...`, running as
`Xwayland :0 -rootless -listen ... -wm ... -terminate` without `-shm`, with 40 KGSL mappings; the
deviceinfo has `XwaylandShm: false`. Read in UTDeck's Mesa (26.3.1 with its patches):
- **The client side fits.** Turnip on KGSL allocates its shareable images from `/dev/dma_heap/system`
  and exports them as dma-bufs (`tu_knl_kgsl.cc`), the buffers the port's probe tested. With DRI3 1.2
  the X11 swapchain asks for modifiers, gets LINEAR, and uses Turnip's default 64-pixel rule. A failed
  `DRI3Open` makes it assume the same GPU (`wsi_x11_check_dri3_compatible`).
- **A correction: MAILBOX is not safe either.** In 26.3, `x11_needs_wait_for_fences` returns false for
  any Xwayland server, in every present mode (upstream code, not a UTDeck patch): on Xwayland, Mesa
  never waits for a frame's fence and relies on implicit sync, which KGSL does not give. UTDeck's Mesa
  now carries patch 0009 (2026-12-02): on KGSL its X11 swapchain waits for each frame on its own present
  thread, in every mode, before the frame goes to Xwayland. Compiled on the PC, not run on the phone
  yet (UTDeck's Mesa is still built for Wayland only).
  The port's `docs/stage3-display-performance.md` ("Still open", pacing) says MAILBOX is safe and could
  take the same correction.
- **Flips look possible.** The backend sets no `check_flip` and can make an `android_wlegl` buffer of a
  DRI3 pixmap, so Xwayland's own rules decide (`xwl_present_check_flip`: the image exactly the window's
  size). A fullscreen X11 game could then reach Lomiri with no copy at all, one GPU copy fewer than a
  Wayland game today. That is exactly where the fence wait matters most: Lomiri reads the game's own
  buffer. Not measured yet; a way to see flips (a counter or a log line in the backend) would help.
- **Asked next, only if Desk Job shows it:** the rootless X screen is portrait (1264x2780 on the Ace 5, as
  Lomiri reports the panel), so a game taking the desktop resolution may pick it, and touches past the
  screen's width are cut off (UTDeck's stage 3S, M11). Now that the port builds Xwayland, a fix could
  live there.

### Asked from UTDeck's step 3 (2026-12-02): opaque windows are blended

UTDeck's Mesa now has X11 (Vulkan surfaces, EGL, GLX; patches 0009-0011, `docs/ut-deck/x11-with-the-gpu.md`).
On the Ace 5, x86-64 `vkcube`, `glxgears` and `es2gears_x11` under FEX on `:0` all drew on the GPU and
showed on Lomiri (glxgears at 120 fps, in step with the panel), with no GPU fault. One problem, on the
port's side:
- `vkcube` clears with alpha 0.2 in an **opaque** window (depth 24, `VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR`),
  and Lomiri showed the wallpaper through it, lightened.
- `xwayland-0002` hands every window and DRI3 buffer to Lomiri as `HYBRIS_PIXEL_FORMAT_BGRA_8888`,
  depth 24 and 32 alike, so Lomiri blends by an alpha that X11 says to ignore. On a desktop, Xwayland
  sends a depth-24 window as `XRGB8888`, which the compositor never blends.
- Android has no standard `BGRX` format. UTDeck's Wayland path met the same gap (Unreal games were
  see-through) and solved it on the client side (Mesa patch 0005: an opaque swapchain is `RGBX_8888`);
  on X11 the server picks the format, so the fix is the port's.

What would fix it, for the port to judge (none tested):
1. A Qualcomm-private opaque `BGRX` gralloc format, if the vendor's gralloc and Lomiri's EGL import
   accept it (the port's `gralloc-import-probe.py` could check, as for the dma-buf import). Depth-24
   windows and DRI3 buffers would then go to Lomiri as that, flips included, with no copy.
2. Otherwise depth-24 windows not flipped, and glamor's copy into the window buffer writing alpha 1:
   one GPU copy, as UTDeck's Wayland path has anyway.
3. Or depth-24 windows as `RGBX_8888`, with red and blue swapped in that copy.

Depth-32 windows (programs that really want transparency) keep `BGRA_8888`.

#### Done in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 19 and 20: opaque depth-24 windows";
`tools/xwayland/xwayland-0003`, Xwayland `9c7cc4f5...` in the overlay for the next image.
- **Why Lomiri blends:** libhybris reports `BGRA_8888` as RGBA and every other format as "external",
  which Mir also takes for alpha. So Lomiri blends every X11 window, and the alpha the driver samples
  decides the result.
- **Read on the phone:**
  - Gralloc refuses QTI's `BGRX_8888` (0x112), so idea 1 is out.
  - `RGBX_8888` samples alpha 1, and GPU drawing into it comes out right.
  - It refuses glamor's `GL_BGRA_EXT` uploads, though, so idea 3 (every depth-24 pixmap as
    `RGBX_8888`) would break `PutImage`.
- **Done: idea 2, with one copy more than hoped.**
  - Only the window buffers of depth-24 windows are `RGBX_8888`. Those are the buffers Lomiri gets,
    and glamor fills them only by GPU copies, which drop the alpha.
  - A depth-24 DRI3 buffer stays `BGRA_8888` and is no longer flipped. Present copies it into the
    window, then the window is copied into a window buffer: two GPU copies per frame.
  - No red and blue swap is needed: GL converts the byte order in the copy.
  - Depth 32 is unchanged, flips included.
- **Live, in windowed and phone mode:** a client buffer with alpha 0x33 in a depth-24 window.
  - On image `612d5204`: each stripe plus 0.8 times the wallpaper behind it, in both modes (red read
    255, 32, 50 windowed and 255, 37, 70 in phone mode, from screenshots; by eye only "a bit odd").
  - With the fix: pure colours in both modes, copied and presented.
  - No GPU fault; the DRI3 checks unchanged.
- **For UTDeck:** `vkcube` should now show solid on the next image. A fullscreen depth-24 game costs
  two GPU copies per frame where a flip would have cost none. The flip only comes back if the
  client draws into an opaque format itself, which X11's DRI3 has no way to say.
- **Found on the way:** Lomiri aborts (Mir 1.8.3: "surface observer should have been deleted, but was
  not") when an X11 client exits before Lomiri has checked its first window, and comes back on `:1`. A
  game that crashes at its first window would do the same.

#### Checked in UTDeck: the opaque fix (2026-12-02)

Read on the Ace 5 (read only): `/usr/bin/Xwayland` is `9c7cc4f5...` from the image (no bind mount,
booted at 15:36), so image `3f6be1ed...` is installed. Read in the patch and in Xwayland 23.2.6 and
Mir 1.8.3:
- **It is the right fix now.** It is correct for every program, whatever alpha it leaves, in both of
  Lomiri's modes, and depth 32 keeps its flips. The one alternative that would keep a depth-24 flip
  needs Lomiri itself to draw that window without blending (below), a larger change across Mir and
  qtmir. Seen on the Ace 5 the same day with image `3f6be1ed...`: UTDeck's x86-64 `vkcube` under FEX
  showed a solid dark grey background (the wallpaper showed through it before); no GPU fault.
- **What it costs a game.** An opaque game (depth 24, the usual case) is no longer flipped: Present
  copies its frame into the window, then glamor copies the window into an `RGBX_8888` window buffer.
  At the panel's 2780x1264 each copy reads and writes about 14 MB, so two copies at 60 fps move about
  3.4 GB/s more than a flip would, on the GPU. UTDeck's Wayland path makes one such copy. So an X11 game
  now costs one GPU copy more per frame than the same game on Wayland, and two more than the flip the
  first build promised. To measure with Desk Job (GPU time per frame, power) before deciding anything.
- **Two ways to cut it later, only if Desk Job's numbers ask for it:**
  1. **One copy (Wayland's cost):** in Xwayland's Present path, a depth-24 client buffer the size of its
     window copied straight into a fresh `RGBX_8888` window buffer and attached, in place of the copy
     into the window and the second copy. Xwayland only.
  2. **No copy:** Lomiri would have to draw a depth-24 window without blending. Three parts: Xwayland
     marking such windows opaque (it calls `wl_surface_set_opaque_region` only for its rootful root
     window, `xwl_create_root_surface`, not for rootless windows such as `:0`'s), Mir 1.8.3 keeping the
     region (`WlSurface::set_opaque_region` is empty: "could enable optimizations"), and qtmir drawing a
     fully opaque surface without blending. Depth-24 buffers could then stay `BGRA_8888` and be flipped
     again. All three are built by the port already (`tools/xwayland/`, `tools/mir1/`, `tools/qtmir/`).
     Wayland programs that set an opaque region would gain too.
- **The abort found on the way matters to UTDeck.** A game that crashes at its first window would take
  Lomiri down (every app closed, the phone locked), and the new Lomiri takes `:1`, where UTDeck would
  still send games to `:0`. Asked as a port item for Mir 1.8.3's X11 code (the port has its sources).
  UTDeck meanwhile takes the X display from the session (the user manager's environment had
  `DISPLAY=:0`, read the same day) and checks that its socket exists before starting an X11 game.
- The port's `docs/stage3-display-performance.md` ("Still open", pacing) still says MAILBOX is safe;
  UTDeck's patch 0009 makes every mode wait, so the line can go.
- Every graphics path and its copies, with the ways to cut them (the port's part: B and C for X11, P4
  for Lomiri's composition), is in UTDeck's `docs/ut-deck/graphics-paths.md`. UTDeck's own part, A,
  could make every Wayland game zero-copy: Turnip drawing straight into Lomiri's gralloc buffers.

#### Done in the port: opaque windows without copies (2026-12-02)

Optimization C of UTDeck's `docs/ut-deck/graphics-paths.md` ("No copy" above), the port's
`docs/stage3-display-performance.md`, "Items 19 and 20: opaque windows without copies":
- **qtmir needed nothing.** It already has Qt draw a buffer without blending when Mir reports its format
  without alpha (`miral::GLBuffer::has_alpha_channel()`).
- **Mir, `mir1-0002`** (`c4dff45c...`): the surface keeps its opaque region, and a hardware buffer the
  region covers entirely reports `XRGB_8888` (so no blending) and samples alpha as 1 (a texture swizzle,
  OpenGL ES 3.0), so the undefined alpha does not reach Lomiri's framebuffer either (its layers,
  fades). Mir logs it once: "Opaque Wayland buffers: alpha sampled as 1 (OpenGL ES 3.2 ...)".
- **Xwayland, `xwayland-0004`** (`dd538515...`): rootless depth-24 windows get an opaque region of their
  size; Present flips their clients' `BGRA_8888` buffers again (0003's refusal gone). Window buffers stay
  `RGBX_8888` (the same cost, opaque even without the region), so a program drawing with the X server
  still costs one copy, as before.
- **Live test on the Ace 5** (phone mode, bind mounts, a Lomiri restart): a client buffer with alpha 0.2,
  of the window's size (1264x2652), presented 60 times: **60 flips** (0003's `check_flip` refused them), pure colours
  in the maintainer's screenshots, flipped and copied; the DRI3 probe unchanged; no GPU fault.
- **What a game gains:** an opaque X11 game whose swapchain is the window's size goes from two GPU
  copies per frame to none, so X11 now costs what Wayland costs after A (no copy). A buffer of another
  size is still copied twice (Present has to copy it).
- **In image `bada4daa...`**, installed on the Ace 5 the same day (boot clean).
- **Not yet:** windowed mode, and a real game: UTDeck's x86-64 `vkcube` on X11 first (the
  picture, and Present flipping), then Desk Job with the GPU's numbers. Wayland programs that set an
  opaque region now get the same; which do (Wine's driver, SDL, Mesa) is not checked.
- **For UTDeck's `graphics-paths.md`:** path #5's "2 GPU copies" becomes none for a swapchain of the
  window's size; C done in the port (live-tested); B is no longer needed for that case.

#### Checked in UTDeck: optimization C (2026-12-02)

Read on the Ace 5 (read only): image `bada4daa...` runs the image's Mir (`c4dff45c...`) and Xwayland
(`dd538515...`), no bind mounts, no GPU fault. Read in `mir1-0002` and Mir's Android platform: the
region check cannot overflow (one rectangle containing the buffer; Wine's region is `0, 0, INT32_MAX,
INT32_MAX`), and the swizzle reaches the right texture (the platform binds every client buffer,
"external" formats such as `RGBX_8888` included, as `GL_TEXTURE_2D`, and the wrapper swizzles right
after its bind).

- **A real X11 program flips:** UTDeck's x86-64 `vkcube` (X11) under FEX on `:0`, about 13 s, with a
  watcher of UTDeck's selecting Present's completion reports on every top-level window: **1607 of 1607
  presentations flipped**, none copied, about 123 per second. The maintainer: a solid background, a smooth
  cube, no tearing or half-drawn frames, "spinning much faster than our original 2-copy path". No GPU
  fault. (UTDeck's Mesa patch 0009 waits for each frame before it reaches Xwayland, which a flip needs:
  Lomiri reads the game's own buffer.)
- **It also reaches every Windows game on Wayland.** UTDeck's Wine patch 0011 has always marked each
  game's picture surface opaque (`0, 0, INT32_MAX, INT32_MAX`), which Lomiri ignored until now; UTDeck's
  Mesa patch 0005 kept opaque games from being see-through meanwhile. With `mir1-0002` those buffers
  (gralloc `RGBX_8888` or `RGBA_8888`) are drawn without blending, alpha read as 1: right, and a little
  cheaper for Lomiri. Mir's line appeared after the boot: "Opaque Wayland buffers: alpha sampled as 1
  (OpenGL ES 3.2 V@0762.41 ...)". Looked at the same day (the maintainer): Celeste on Wayland normal
  at 60 fps, with UTDeck's overlay and its semi-transparent touch controls as before; the on-screen
  keyboard and the app switcher as before. No GPU fault, no drawing error in Lomiri's log.
- **C works as UTDeck wanted.**

### Asked from UTDeck: a landscape X screen (2026-12-02)

The first real X11 game, Aperture Desk Job (x86-64 Linux, under FEX, through UTDeck's `utdeck-linux`),
draws on the GPU through the port's Xwayland and is flipped every frame. But the rootless X screen is
portrait, **1264x2780**, as Lomiri reports the panel, while the game's window is landscape (2780x1192,
Lomiri's top bar left out). What that did:
- The game's resolution list offers only **1264x2780** and **720x480**: the size of the output, and a
  RandR mode Xwayland adds because it fits inside it. No landscape size is offered.
- With its default settings the game took 1264x2780 and drew 2780 rows into 1192-row images: GPU write
  faults past the images' end (in the game's own context) and a mostly black picture.
- Set by hand to 2780x1192, it cut the width to 1264 at its next start (it checks against the screen),
  and drew in a 1264-wide corner of its window.
- It never asks for fullscreen (`_NET_WM_STATE` empty), so Lomiri's top bar stays.
- Touches beyond the screen's width are cut off (UTDeck's stage 3S, M11, seen on stone).

Asked: while the phone is sideways, an X screen whose size and modes are landscape, so a game's
resolution list, its fullscreen and touch all fit its window. Ways the port could judge:
1. **Mir tells clients the rotation**: the Wayland output's transform (90 or 270) while Lomiri shows
   landscape; Xwayland then makes the screen 2780x1264 by itself. Lomiri rotates in its own shell
   (stage 2.3: rotation is visible to clients only in the sizes it asks windows to take), so this
   needs the transform passed from Lomiri or qtmir to Mir's `wl_output`.
2. **Xwayland offers landscape sizes for a portrait output**: its RandR modes (and, if possible, the
   screen size) also in the rotated orientation (2780x1264 and the usual sizes that fit it). Xwayland
   only, but a game would still meet a portrait root window where it looks for the desktop's size.
3. Fullscreen for a borderless window that covers the whole screen (`setting.coop_fullscreen` style),
   so Lomiri hides its bar: possibly in Mir's X11 window manager.
UTDeck's fallback, if none fits: a rootful Xwayland of its own for X11 games (`-geometry 2780x1264
-fullscreen`, the port's binary), which would cost its own window and likely the zero-copy flips.

#### Done in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, "Items 19 and 20: a landscape X screen". Way 1,
following Lomiri's own orientation (the maintainer's choice), and way 3; Xwayland unchanged:
- **Lomiri** (`patches/lomiri/0002`, `Shell.qml`): hands `shell.orientationAngle` to qtmir's `Mir`
  object. Lomiri's shell angle was not published anywhere outside QML, and every ordinary app's
  surface angle stays 0, so nothing else could tell Mir.
- **qtmir** (`qtmir-0004`): `Mir.shellOrientationAngle` passes it on to Mir. While Lomiri is
  landscape, a fullscreen window's portrait area is turned (MirAL places fullscreen windows on the
  output, and Lomiri never resizes a window that is fullscreen from its start, which then kept
  1264x2780).
- **Mir** (`mir1-0003`): while Lomiri is landscape, Xwayland alone is told its outputs are turned
  (`wl_output` and xdg-output, sent again on every change); Xwayland then makes the X screen
  2780x1264 and its RandR mode 2780x1264 by itself. A managed X11 window covering the whole X screen
  is made fullscreen (requested right after its creation), and restored if it later asks for less.
- **Live on the Ace 5** (bind mounts, Lomiri restarts, the maintainer's OK):
  - the X screen 2780x1264 sideways and 1264x2780 upright, following each turn (six in 19 s);
  - a borderless screen-sized window fullscreen at 2780x1264 with no bar, every tap arriving
    (x up to 2749, y up to 1227);
  - a window asking for fullscreen as SDL does: 2780x1264 too.
- **Resolution list:** one mode, the screen's own (2780x1264 sideways). Xwayland offers its smaller
  emulated modes only with `wp_viewporter`, which Mir 1.8.3 lacks; on the image it was likewise one
  mode (1264x2780).
- **Found 1:** the first X11 window of a new Xwayland, when fullscreen at creation, made Lomiri's GPU
  read a client buffer it had freed (10 read faults, twice; no crash). The same window made
  fullscreen right after creation never did (five runs), so Mir's rule requests it that way. The
  cause is not found.
- **Found 2:** Mir 1.8.3 drops a fullscreen state set before mapping (SDL2's way for a window that
  starts fullscreen): the window comes up restored under the bar, `_NET_WM_STATE` cleared. A
  screen-sized one is caught by the rule above. Fixed the same day with P14 (`mir1-0004`).
- **In image `d06696b4...`**, installed on the Ace 5 the same day (boot clean, Lomiri on the image's
  files).
- **Not yet:** Desk Job itself. For UTDeck: the game should now offer 2780x1264,
  start at that size, go fullscreen and take touch on the whole screen, held sideways. Held upright,
  X11 programs see the portrait screen as before.

#### Checked in UTDeck: the landscape X screen (2026-12-02)

Read in the three patches and on the Ace 5 (read only): the phone runs the image's Mir
(`libmir1server.so.53` `6995bb94...`) and qtmir server library (`519190c4...`), the same files as the
port's overlay, and Lomiri's `Shell.qml` has the binding; booted 22:32, no bind mounts.
- **The design is what UTDeck asked for** (way 1 with way 3): only Xwayland is told the outputs are
  turned, so Wayland clients, UTDeck's Wine games among them, see the outputs as before.
- **One change reaches every client, not only X11:** qtmir-0004's `turnedForShell()` turns the
  placement of every window that becomes fullscreen while Lomiri is landscape, Wayland windows included
  (Wine's game windows ask for fullscreen after their creation, so through
  `confirm_placement_on_display()`). The end size should be the one Lomiri gave them before (it resized
  them to landscape itself), so nothing should change, but no Wayland game was run on it: UTDeck checks
  one (Celeste) with its overlay and the direct path (Mesa 0012) once.
- **Minor, for the port:** `turnedForShell()` runs on Mir's threads and calls `qtmir::Mir::instance()`,
  which creates the `Mir` QObject if it does not exist yet; Lomiri's `Shell.qml` binding creates it at
  start, so in practice it exists, but reading the angle's atomic directly (an accessor next to it in
  `mirsingleton.cpp`) would not depend on that.
- **Open in the port's own notes:** "Found 1" (Lomiri's GPU read a freed client buffer when the first
  window of a new Xwayland was fullscreen at creation; avoided, cause not found). Read faults in
  Lomiri's context: a wrong picture at worst, not a hardware risk; UTDeck watches the kernel log for
  them in its runs.
- **For UTDeck's resolution setting:** the X screen offers one mode (2780x1264 sideways); a lower
  resolution for an X11 game has to come from the game's own settings or render scale, not RandR.
- **Not yet:** Desk Job on it (UTDeck's next run).

## P8. Pads

Item 12 step 2, still open: `hidraw` and `/dev/input/*` permissions with a pad connected (Steam Input and
SDL read `hidraw`).

## P9. Smaller items, only if a measurement asks for them

- Proton's userfaultfd write watches need `UFFD_FEATURE_WP_ASYNC` (Linux 6.7); 6.1 lacks it, so Proton's
  Wine falls back to its older write watches. A kernel backport is not worth its risk unless a game
  shows the cost.
- A root path for `process_madvise(MADV_PAGEOUT)` (the replacement for `/proc/<pid>/reclaim`, which this
  kernel lacks): only if UTDeck's stage 6.2 (Steam in a cgroup of its own, `memory.reclaim`) does not
  work out.

## P10. Playback breaks up while something records

Found 2026-11-28 in UTDeck's stage 6.1 (Need for Speed Most Wanted, `docs/ut-deck/stage6.1-measuring.md`
and `docs/lessons-learned.md` in UTDeck). Any program that records from the built-in mic while it plays
sound gets broken-up sound; UTDeck will not hide the mic from games, so the fix is the port's.

What was seen:
- The game plays one stream (Wine, `float32le 2ch 48000Hz`, to `sink.primary_output`) and records one
  the whole time (`s16le 1ch 11025Hz` from `source.primary_input`, its voice chat). The source then
  runs at `s16le 2ch 44100Hz`, while the sink runs at `s16le 2ch 48000Hz`, 21 ms latency.
- The game's playback buffer (`pactl list sink-inputs`, Buffer Latency, sampled 4 times a second for
  10 s): with the source running, mean 18.9 ms, lowest 0.2 ms, 10 of 40 samples under 2 ms (it runs
  dry about once a second); with `pactl suspend-source source.primary_input 1` while the game ran,
  mean 24.4 ms, lowest 9.2 ms, none under 2 ms. The maintainer heard the sound break up with the source
  running and play clean with it suspended.
- Not the CPU: Wine's DirectSound mixer used 0.6 % of a core and no game thread waited more than
  0.09 ms for one. PulseAudio's own main threads did wait as long for a core as they ran (8-14 %), on
  an A520 at 364 MHz during the game, and `droid-source-primary` used about 20 % of a core while
  recording (P2's placement may help; it did not cause this, since suspending the source alone fixed
  it).

Setup read from the phone: PulseAudio 16.1, `module-droid-card-30` (`pulseaudio-modules-droid-30`
14.2.109) with `voice_virtual_stream=true output_deep_buffer=false usb_devices=true`, loaded by
`module-droid-discover` from `%t/giuliac-touch.pa`; HAL `android.hardware.audio@7.1`,
`audio.primary.pineapple.so`; the vendor's `primary input` mixPort offers 8000 to 48000 Hz,
16-bit, mono or stereo.

To find out (in this order, each checked by the buffer test below):
1. The rates: the input opens at 44.1 kHz while the output is at 48 kHz. Whether opening the input at
   48 kHz (a droid card or PulseAudio rate setting, so the input resamples to what a program asks for
   in PulseAudio instead of in the HAL) keeps the output steady. 44.1 and 48 kHz are different clock
   families, and a codec that has to serve both at once may reconfigure or resample.
2. The HAL's input and output paths: what the HAL does when the input starts (its log, `logcat` over
   the HAL's own log if it has one, the mixer controls it changes, the use case it picks), and whether
   the output's period or buffer changes at that moment.
3. The droid module: how `module-droid-card` schedules the sink while its source runs (both are driven
   by the same HAL; a shared lock or a blocking read on the source would delay the sink's writes).

A test without a game (no account, no game needed):
- play: `paplay` of a 48 kHz stereo file, or `pacat` from `/dev/urandom` at a low volume through
  `--volume`;
- record at the same time: `parec --rate=11025 --channels=1 > /dev/null`;
- read the playing stream's Buffer Latency 40 times, 4 a second, with and without the `parec`, and
  with `pactl suspend-source source.primary_input 1`; the fix is right when the buffer stays above a
  few ms with the recording running, as it does with the source suspended.

Hardware safety: the fix is in timing and rates only. Volumes, gains, mixer paths and the speaker's
protection stay the vendor's; the test plays at a low volume.

Done in the port (2026-11-28, giuliac-ut commit `4f49be0`, its `docs/stage4-hardware.md` item 17): not
the rates or the HAL but the droid source, whose IO thread waited in the HAL's reads, so each record
latency query held PulseAudio's main thread for up to 20 ms. The patched `libdroid-source-30.so` reads
in a thread of its own (`droid-source-rd`). Checked from UTDeck on that image with NFSMW running: the
buffer test above gave mean 29.7 ms, lowest 13.0 ms, none under 2 ms, and the recording kept its full
rate.

## P11. Let a user's cgroups carry a CPU floor

Found 2026-11-29 in UTDeck's stage 6.2 (the boost as a floor on the game's own systemd scope, instead
of a `uclamp_min` per thread through `Boost1`). A cgroup's `cpu.uclamp.min` is capped by its parent's,
up to the root, and three groups above the user's own systemd have it at 0 and belong to root:

| Group | `cpu.uclamp.min` | owner |
| --- | --- | --- |
| `user.slice` | 0.00 | root |
| `user.slice/user-32011.slice` | 0.00 | root |
| `user.slice/user-32011.slice/user@32011.service` | 0.00 | root |

So a floor written in the game's scope (phablet may write it: `100` is taken and reads back `max`)
is never applied: a process started in it afterwards still has `effective uclamp.min 0` in
`/proc/<pid>/sched`. Asked: `max` in those three files (and in `user-<uid>.slice` and `user@<uid>.service`
as each user's are made: a boot service or a systemd drop-in, whichever the port prefers). That
only allows a floor below; it boosts nothing by itself, since a new group's own floor starts at 0, and
`cpu.uclamp.max` stays `max` as it is. Hardware safety: a floor only asks the governor for a higher
clock within the vendor's table and limits, as `Boost1` does today; the thermal service still lowers
the allowed maximum. Until then UTDeck keeps the per-thread boost through `Boost1`.

Done in the port (2026-11-29, giuliac-ut `5b4005f`, `user@.service.d/zz-giuliac-uclamp.conf`): the three
groups read `max` after boot, and a floor on a running game's scope reached all 168 threads in it
(UTDeck's `docs/ut-deck/stage6.2-game-cgroup.md`).

## P12. Mir logs a warning on every frame of every game

Found 2026-12-02 in UTDeck's stage 8.2, while reading the session's journal for another reason. During
every game since at least 2026-11-30, Lomiri's journal gets this line once per frame:

```
lomiri[...]: [...] < -warning- > mirserver: TODO: wl_subsurface.visiblity not implemented
```

3600 lines a minute at 60 fps (counted per minute: 3596-3601), for the whole game; the journal was
530 MB. Each line is formatted by Lomiri's compositor, written to its log pipe, then read, indexed,
compressed and written to flash by journald: work on every frame for nothing.

**Where it comes from.** Mir 1.8.3, the display server inside Lomiri (`libmir1server53`, version
`1.8.3-0ubports1+0~20260922183534.3+ubports24.04.2~1.gbp5e637d`, source package `mir1`). In
`src/server/frontend_wayland/wl_surface.cpp`, `WlSurface::attach()` calls `role->visiblity(!!buffer)` on
every buffer a client attaches, and the subsurface role's version (`wl_subcompositor.cpp`,
`WlSubsurface::visiblity`) does nothing but `log_warning("TODO: wl_subsurface.visiblity not implemented")`.
A subsurface is a surface placed inside a window; Wine's Wayland driver draws a game's picture (Vulkan or
GL) into one, so every presented frame is one attach on a subsurface, so one line. Any other client that
draws into a subsurface does the same.

**What does not help:**
- Mir's logger in 1.8.3 (`DumbConsoleLogger`) prints every severity; there is no level option.
- systemd's `LogFilterPatterns=` (systemd 255 here) on Lomiri's unit, `lomiri-full-greeter.service`:
  tried on the phone with a transient user unit; systemd attaches the pattern to the unit's cgroup
  (`user.journald_log_filter_patterns` is set) but journald does not apply it to user units, and all lines
  were stored.
- Nothing in UTDeck: the attach per frame is what any Wayland client does to show a frame.

**Asked: drop the warning in Mir.** Upstream Mir removed the function in 2.0 (commit `ee9c4bb`, "Remove
misspelled and now unused WlSurfaceRole::visiblity()"). In 1.8.3 the function is still used for normal
windows (`WindowWlSurfaceRole::visiblity` shows or hides the window), so only the subsurface's body
changes: remove its `log_warning` line (leaving `(void)visible;`). No behaviour changes: the subsurface's
version did nothing besides logging.

How it could be built, the same way as `tools/qtmir/`: UBports' packaging repo
`https://gitlab.com/ubports/development/core/packaging/mir1` at `5e637dbb3b8c55e2040e75d4743a2e6172be4d68`
(the installed package's `gbp5e637d`) holds only `debian/`; the source is upstream's `v1.8.3` tarball
(`debian/watch`: `https://github.com/MirServer/mir/tags`, repacked `+dfsg`) with `debian/patches/series`
applied (UBports' own `ubports/0001-0022`, `1001-1006`, `0042-0050` and Debian's). Cross-build the
`mir1server` target (UBports' name for it) in Docker against the UBports 24.04-2.x libraries with Debian's build flags, and
ship `libmir1server.so.53` in the rootfs overlay, with `build-rootfs.sh` checking that the packaged file
is the build the patch was made for (as it does for qtmir). Before shipping: build it once unpatched and
compare its exported symbols with the packaged library (`nm -D --defined-only`), since a mismatch here
stops Lomiri from starting (adb still works).

**Shared with P7:** Mir's XWayland code (`src/server/frontend_xwayland/`) is in the same library. If P7
needs Mir changes, both go into one build of `libmir1server.so.53`.

**Also worth sending upstream** to UBports' `packaging/mir1`: a one-line patch that every Ubuntu Touch
device running Wine games (or any subsurface client) would profit from, including ARMDeck's other ports.

Built in the port (2026-12-02, giuliac-ut `tools/mir1/`, its `docs/stage3-display-performance.md`
item 11): an unpatched build has the packaged library's 481 exported symbols, needed libraries and soname,
and a code section of the same size; the patched one (`5a26e728…`) differs from it only in
`WlSubsurface::visiblity`. It is in the overlay at the packaged path, `build-rootfs.sh` checks that the
tarball's packaged library is `86fec110…`, and `tools/phone-debug/mir1-warning-test.sh` tests it live
(a bind mount until the next boot, then a Lomiri restart).

Live-tested the same day: the first try failed because `/run` is `noexec` (see the lessons file; the
session ended and came back by itself), the second ran Lomiri on the patched library, and with Celeste
on its title screen Lomiri logged no subsurface warning and 0 lines in 20 s (1200 before).

In an image (2026-12-02): `a88f1c8f...`, with the live-tested library (`5a26e728…`); the build found
the packaged library `86fec110…` in the tarball and the patched one in `ubuntu.img`. It booted clean the
same day, with Lomiri running on the image's library and no bind mount.

## P13. Lomiri aborts when a minimized X11 window is activated

Found 2026-12-02 in UTDeck's stage 7.5 (L8), with Aperture Desk Job (a Steam Linux game, X11 through the
port's Xwayland, fullscreen). Opening the app switcher takes focus from the game, and the game then
minimizes its own window (SDL's "minimize on focus loss", an X11 iconify request: `WM_STATE` became
iconic and `_NET_WM_STATE_HIDDEN` was set). About 3 s later Lomiri aborted:

```
ASSERT: "extraInfo->previousState != Mir::MinimizedState" in file ./src/platforms/mirserver/wrappedwindowmanagementpolicy.cpp, line 661
lomiri-full-greeter.service: Main process exited, code=killed, status=6/ABRT
```

The whole session restarted, and every app ended with it. Once before, in the same game, the switcher
showed no card at all while the game ran, probably the same minimized window (not proven).

**Where it comes from.** qtmir, `WrappedWindowManagementPolicy::activate()`: a minimized window is
restored to `extraInfo->previousState`, and the assert says that state can never be "minimized". A
window the client minimizes itself (rather than Lomiri minimizing it) apparently reaches that point with
"minimized" stored as its previous state as well. The port builds qtmir with
`-DCMAKE_BUILD_TYPE=None` (`tools/qtmir/build.sh`), and Qt only drops `Q_ASSERT` for its release
configurations (`QT_NO_DEBUG`), so the assert aborts instead of being skipped.

**What UTDeck does on its side:** sets `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` for Linux games, so SDL games
stop minimizing themselves. Other X11 programs can still iconify their windows, so the crash stays
possible.

**Asked from the port:**
1. In `activate()`, when `previousState` is minimized (or unset), restore to the restored state (or
   fullscreen when the surface asked for it) instead of asserting; or find where a client-side minimize
   records "minimized" as the previous state and keep the real one there.
2. Consider building qtmir with `QT_NO_DEBUG` (or a release build type), so a broken assumption in the
   window policy logs a line instead of ending the session (check first how UBports' own package is
   built, so the port does not differ from it without reason).
3. To reproduce without a game: an X11 program that calls `XIconifyWindow` on its fullscreen window,
   then activate it from the switcher or the launcher.

### Done in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, item 11, "P13: Lomiri aborts when a window that
minimized itself is activated":
- **The cause.** qtmir keeps a window's state and the state to restore it to in its own records.
  `requestState()` (the shell's changes) saved the current state as the previous one even when the
  current one was "minimized", so restoring a minimized window made "minimized" the state to restore to
  next time. `advise_state_change()` (changes the shell did not ask for, such as a client minimizing
  itself) updated the state but never the previous one. So after the first return, the game's next
  self-minimize left both "minimized", and the next activation hit the assert. A window that minimized
  itself before the shell ever set a state would have been restored to "unknown". Upstream qtmir's main
  branch still has the same code.
- **The fix, ask 1** (`qtmir-0003`, in qtmir's server library `libqt5mir1server.so.1`, where the window
  policy lives; the port now builds and ships it beside the QML plugin): neither path records
  "minimized", "hidden" or "unknown" as the state to restore to; a client's own change records the state
  it leaves; and `activate()` restores to the restored state, with a warning line, if there is still
  nothing else, instead of the assert. The build has the packaged library's 1182 exported symbols,
  needed libraries and soname; the QML plugin rebuilt with it is the same file as before.
- **Ask 2, not done, on purpose:** UBports' package is built the same way (dh's build type `None`, and
  qtmir defines `QT_NO_DEBUG` only for RelWithDebInfo): the packaged library holds the same assert's
  text. So the port keeps qtmir's asserts as UBports does, and fixes the broken assumption instead.
- **Ask 3:** `tools/phone-debug/x11-iconify-test.py`, an X11 window that iconifies itself
  (`WM_CHANGE_STATE`, as `XIconifyWindow`) at every focus loss, as SDL does. Mir's X11 window manager
  turns that into a minimized window.
- **Live on the Ace 5** (`qtmir-minimize-test.sh`: the library bind-mounted, a Lomiri restart; the
  maintainer's OK): the window minimized itself each time the maintainer opened the switcher and came
  back from its card each time, three times; Lomiri kept running (no assert, the same process), and
  qtmir never needed its fallback. Before the fix, the same boot's journal had the assert and abort at
  20:40 (UTDeck's run), which also left `:0`'s socket behind, so this test ran on `:1` (Mir 1.8.3's
  known behaviour after an abort; gone at the next boot).
- **In image `67923212...`**, installed on the Ace 5 the same day (boot clean, Lomiri on the image's
  library, X11 back on `:0`).
- **Not yet:** Desk Job itself.

#### Checked in UTDeck: P13's fix (2026-12-02)

Read in `qtmir-0003`: the cause the port found matches what UTDeck saw (Desk Job's self-minimize came
back once, then the next activation aborted). Traced through: a game fullscreen, minimizing itself
(`advise_state_change()`: previous = fullscreen), then activated (`requestState(fullscreen)`: the
previous state is not overwritten with "minimized"), then minimizing itself again: previous is still
fullscreen, so it comes back fullscreen each time, and the fallback (restored, with a warning) is
reached only for a window that never had another state. Keeping UBports' asserts and fixing the
assumption is the better answer to ask 2. The phone runs the library (`519190c4...`, the image's).
The port's live test used a 600x400 window; a fullscreen one is UTDeck's Desk Job run.

## P14. Lomiri undoes an X11 game's fullscreen right after it starts

Found 2026-12-02 in UTDeck's stage 7.5 (L10), on image `d06696b4...` (the landscape X screen), with Aperture
Desk Job in its borderless fullscreen (`coop_fullscreen` 1). Started held sideways, the game came up
fullscreen in one start out of five; in the others Lomiri's top bar stayed, the window was 2780x1192,
and the game, still drawing 2780x1264, made GPU write faults past its images' end (110 in one run, plus
a few in `lomiri-system-compositor`). Two starts traced from the X side (UTDeck's read-only
`xevents.py`, root substructure events and client messages), 23:03:15 and 23:09:03, the same each time:

```
.806 create 0x600036 2780x1264+0+0            (the game's own size, the whole X screen)
.813 map
.815 client message _NET_WM_STATE add _NET_WM_STATE_FULLSCREEN   (2 ms after the map)
.817 _NET_WM_STATE ['_NET_WM_STATE_FULLSCREEN']                   (Mir applies it)
.848 configure 2780x1264+-758+506                                (placed by the portrait output first)
.853 _NET_WM_STATE []                                             (35 ms later: cleared)
.853 configure 2780x1264+0+0, then 2780x1192+0+0                  (restored, under the bar)
```

**Where it comes from (read, and confirmed by Lomiri's own log lines):** Lomiri's `Stage/Stage.qml`, the app
delegate's `onWindowReadyChanged` (line 1430 on the image). When a new window's surface is first drawn,
Lomiri loads the app's saved window state (`WindowStateStorage`) and calls
`window.requestState(policy.applyPolicy(state, ...))`. It keeps the window's own state only if
`window.state` is already `Mir.FullscreenState` at that moment ("Initial window state is fullscreen, not
using saved state"), or if the saved state is fullscreen (then it uses `window.state` as it is). The game
asks for fullscreen 2 ms after mapping; when qtmir has not yet passed that state to the QML window by the
time the surface is ready, `window.state` still reads "restored", and Lomiri requests the restored state
over the fullscreen Mir had just applied. A race, which explains one success in five. The game's window
counts as UTDeck's app (its `DESKTOP_FILE_HINT`), so the saved state is UTDeck's: its library window
closes restored. The port's screen-sized rule (`mir1-0003`) does not catch it afterwards: it acts on the
window's creation and on the client's configure requests, not on the shell's later change.

Confirmed in Lomiri's journal: the one start that stayed fullscreen (22:55:23) logged "Initial window
state is fullscreen, not using saved state."; the two traced failing starts (23:03:15, 23:09:03) logged
neither line, so Lomiri applied the saved, non-fullscreen state over the game's request.

**Asked from the port** (the port's choice):
1. Lomiri: do not apply a saved state over a client's own fullscreen request. For example, qtmir records
   that a window's client asked for fullscreen (in `advise_state_change()` or the X11 request) and
   Lomiri's `onWindowReadyChanged` keeps the window's state when it did; or Lomiri re-reads the state
   once the pending state changes are delivered.
2. Or Mir's screen-sized rule also restores fullscreen when the shell restores a window that asked for
   it while it still covers the X screen's width (narrower; a game that leaves fullscreen itself must
   still be able to).
3. To reproduce without a game: `x11-iconify-test.py`'s window made to ask for fullscreen right after
   mapping (its "fullscreen" option), a few starts in a row held sideways.

UTDeck could work around it by asking for fullscreen again on the game's behalf (a client message to the
game's window once it is mapped), but that hides the race rather than fixing it, and only for games
UTDeck starts.

### Done in the port (2026-12-02)

giuliac-ut's `docs/stage3-display-performance.md`, items 19 and 20, "P14: an X11 game's fullscreen undone
at its start":
- **Ask 3 first.** A test window doing what Desk Job does (`x11-screen-probe.py`, `game`) stayed
  fullscreen 10 times in 10 on image `d06696b4...`, alone and inside UTDeck's app: Mir's screen-sized
  rule made it fullscreen first. So the maintainer started Desk Job itself while a read-only watcher
  (`tools/phone-debug/x11-window-watch.py`, after UTDeck's `xevents.py`) recorded. Its first start
  failed as UTDeck saw, and showed **the cause, in Mir, not in Lomiri's QML:** FULLSCREEN set at .580
  (3 ms after the map), the window's surface created restored at .606, `_NET_WM_STATE` cleared at .608,
  before Lomiri's first frame of the window. Mir's `XWaylandSurface::attach_wl_surface()` copied the
  window's state at its start, then waited about 25 ms for X replies; the game's request came in that
  wait, was cached but found no surface to apply to, and the old copy was then written back over it.
  Lomiri never had a fullscreen to keep, hence no "Initial window state is fullscreen" line. The one
  start in five that worked is the request arriving before the copy.
- **`mir1-0004`** (Mir): the state applied once the surface exists is the latest the client asked for,
  and nothing older is written back. `map()` also reads the `_NET_WM_STATE` a client set before mapping
  (EWMH; SDL2 starts fullscreen windows that way), which "Found 2" of the landscape work had: such a
  window came up restored. Fullscreen is always applied right after the surface's creation, never at
  it (see "Found 1").
- **`qtmir-0005`** (qtmir, ask 1, for the race UTDeck read): with Mir fixed, the window turns
  fullscreen right after its creation, and Lomiri's saved "restored" state then did come at its first
  frame (qtmir logged it each time). qtmir's policy sees both in order, so the shell's first state
  request for a window no longer undoes a fullscreen the client set itself; Lomiri's window is told the
  state it keeps. Lomiri, still taking the window for restored, also sized it to its restored stage size
  (2780x1192) for 36-50 ms, and a game making its swapchain then drew its full screen into 1192-row
  images: in one start Desk Job wrote past them about five times a second while playing (79 GPU write
  faults in its own context, one in Lomiri's). So for a second after that request, the shell's resizes
  of the window to another size are not applied either. Later requests of the shell (minimizing,
  restoring, rotation) are applied as before. The records live in qtmir's `.cpp`, since Lomiri's own
  binaries share `ExtraWindowInfo`'s layout.
- **Live on the Ace 5** (both libraries bind-mounted over image `d06696b4...`'s, Lomiri restarted, the
  maintainer starting Desk Job from UTDeck held sideways): with both fixes, 6 of 6 starts fullscreen at
  2780x1264 (`_NET_WM_STATE` kept), the last 3 played into the level with no dip, no GPU fault in the
  game or in Lomiri, and the picture right (the maintainer). Before them on the same image: 1 in 5
  (UTDeck), and the watched start failed.
- **Ask 2** (Mir's screen-sized rule restoring fullscreen after the shell): not needed.
- **In image `5006d032...`**, installed on the Ace 5 on 2026-12-03 (boot clean, Lomiri on the image's
  files). For UTDeck: `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` and a fullscreen request on the
  game's behalf are not needed for these; a game whose fullscreen window is smaller than the screen now
  goes fullscreen too.

#### Checked in UTDeck: P14's fix (2026-12-03)

Read in `mir1-0004` and `qtmir-0005`, and on the Ace 5 (read only): the phone runs the commit's Mir
(`libmir1server.so.53` `7768ed43...`) and qtmir server library (`735ab781...`), from the image (booted
2026-12-02 23:59), with no GPU fault in the kernel log since.
- **UTDeck's diagnosis was half right.** Its trace showed `_NET_WM_STATE` cleared 35 ms after the request
  and blamed Lomiri's saved state; the port's finer trace showed Mir writing its old copy back first.
  The missing "Initial window state is fullscreen" line, read by UTDeck as Lomiri overriding the
  request, in fact meant Lomiri never saw a fullscreen at all. The Lomiri race was real too, but only
  visible once Mir was fixed.
- **`mir1-0004` is right:** the state applied after the surface exists is the latest cached one (taken
  under the lock after the X replies), the old copy is no longer written back before that, and a
  client's pre-map `_NET_WM_STATE` (EWMH; SDL2) is read in `map()`. Fullscreen is still requested after
  the surface's creation, never at it, so "Found 1" stays avoided.
- **`qtmir-0005` is right for its case**, with two things to know:
  - It reaches Wayland windows too: any window whose client asks for fullscreen before the shell's first
    state keeps it, so Wine's game windows (Wayland, fullscreen asked right after creation) can only
    become more reliably fullscreen. Still unchecked with a Wayland game since qtmir-0004 (pending in
    UTDeck: one Celeste run).
  - For one second after the kept fullscreen, the shell's resizes of that window are dropped. A turn of
    the phone in that second (Lomiri resizes on rotation) would leave the game at the old orientation's
    size until its next resize. Narrow, since a game is started held the way it is played; if it is
    seen, keeping only resizes to Lomiri's restored stage size would be narrower.
- **For UTDeck:** `utdeck-linux` keeps `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` although P13 made it
  unnecessary for Lomiri's sake: a game that minimizes itself whenever the app switcher opens is still
  not wanted on a phone (it also left the switcher without a card once, never explained).
- **Image `cddddcbf...`** (2026-12-03, the port's `8396f8d`, Morph's fix: `--display=none` added to
  `QTWEBENGINE_CHROMIUM_FLAGS` so Qt WebEngine's Chromium stays off Xwayland). Checked on the Ace 5 (read
  only): Lomiri runs Mir `7768ed43...`, qtmir's server library `735ab781...` and QML plugin
  `2ac27622...`, `Shell.qml` `5fe42c34...`, Xwayland `dd538515...`, all as in `5006d032...`, so the
  landscape X screen, P13 and P14 are kept. The flag is read by Qt WebEngine only: UTDeck's app, Wine,
  the X11 games and Steam's own browser (CEF, Chromium Embedded Framework, which does not read this
  variable) are not touched, and `DISPLAY` stays `:0`.

## P15. Lower resolutions for X11 games (asked 2026-12-03)

Found in UTDeck's stage 7.5 (L12) with Aperture Desk Job (x86-64 Linux, Vulkan, X11, fullscreen on the
landscape X screen, image `cddddcbf...`). At the screen's full 2780x1264 the game is held by the GPU:
the GPU at its top clock (903 MHz), 97-99 % busy, 30 fps, falling to 22 in heavier scenes, 8-10 W. A
Windows game can run at a smaller size of the screen's own shape (Wine patch 0008's modes, scaled to the
screen by Wine); an X11 game cannot: its resolution list has one entry, the screen's own size.

**Why, read in the port's Xwayland source (23.2.6 with Ubuntu's patches, `out/xwayland-build/src`):**
- A game changes resolution by asking for a smaller RandR mode (or XF86VidMode). Xwayland fakes it for
  that game alone (`xwl_output_add_emulated_mode_for_client`): the game sees a smaller screen and makes
  its window that size, and Xwayland shows the window stretched to the output with a viewport
  (`xwl_window_enable_viewport`: `wp_viewport_set_source` the mode, `set_destination` the output). Pointer
  positions are scaled back (`scale_x`, `scale_y`, `xwayland-input.c` around line 641).
- That needs `wp_viewporter` (a Wayland extension: a surface shown at another size than its buffer's).
  Mir 1.8.3 does not offer it, so `xwl_screen_has_resolution_change_emulation()` is false and
  `output_get_rr_modes()` (`xwayland-output.c`) lists only the output's own mode.
- `-force-xrandr-emulation` lists the fake modes anyway, but nothing would then scale the window: it
  would show at its small size.
- The fake modes (`xwl_output_fake_modes`) are a fixed list of 4:3, 16:10 and 16:9 sizes, and the
  viewport stretches each to the whole output: on a 2.2:1 panel every one is stretched out of shape.

**Asked: Xwayland emulates a smaller mode by itself when the compositor has no `wp_viewporter`** (one
component, which the port already builds and patches; Mir and qtmir stay as they are):
1. **Modes of the screen's shape.** Next to the fake list, the output's own shape at the heights
   Wine patch 0008 uses for Windows games (540, 720, 864, 900), each as wide as the shape makes it,
   rounded down to a multiple of 8, smaller than the output: on 2780x1264 that is **1184x540,
   1576x720, 1896x864, 1976x900**. For a portrait output the same sizes turned.
2. **Xwayland scales.** `xwl_screen_has_resolution_change_emulation()` true without a viewporter on
   this backend, and where `xwl_window_should_enable_viewport()` would enable a viewport, the window is
   instead marked as scaled (its emulated mode and the output's size, `scale_x`/`scale_y` set as
   `xwl_window_enable_viewport()` sets them). For such a window, `xwl_window_attach_buffer()` attaches
   an **output-sized buffer** that Xwayland draws with the GPU: the window's picture scaled into it
   (glamor, for example RENDER's Composite with a scale transform and a bilinear filter), not the
   window's own buffer. The surface then stays the output's size, so Lomiri sees no change. A few such
   buffers in turn, reused only after the compositor releases them, as the window buffers are now.
3. **Shape kept.** A mode of another shape (a game's 1920x1080 on 2.2:1) scaled to fit and centred,
   black bars at the sides, rather than stretched (UTDeck's default for Windows games is the same, its
   "Fit"); a mode of the screen's shape fills it exactly.
4. **No flip while scaled.** `xwl_present_check_flip()` refuses a scaled window, so Present copies into
   the window's pixmap and step 2 draws from it. Back at the output's own size the flips (and the
   port's opaque-buffer path) work as now. The output-sized buffer is opaque for a depth-24 window, as
   patch 0003 makes the window's own.
5. **Touch scaled too.** `xwl_touch_send_event()` today maps a touch's surface position to the screen
   without `scale_x`/`scale_y`, so with any emulated mode a tap would land off target. With step 3's
   bars the offset as well; a touch on a bar goes to the nearest edge or is dropped.
6. **Damage**: the whole output-sized buffer, in surface coordinates.

The cost: one GPU pass per frame, writing the output's 3.5 million pixels, and no flip of the game's
own buffer while scaled. At 1576x720 the game draws about a third of the pixels it draws now, so it
should still be a large gain for a GPU-bound game; UTDeck measures it.

**For UTDeck:** nothing to set in UTDeck: the game offers the new sizes in its own resolution list, and
switching back to the screen's size is the old path. UTDeck checks, with Desk Job:
- its resolution list offers the four screen-shaped sizes, and the old fake ones;
- at 1576x720: the picture fills the screen, in shape; the frame rate, GPU load and clock and the power
  against 2780x1264, each at the same spot for 30 s, with the overlay;
- taps on the menu's corners land (and UTDeck's `inputtest-x11` taught to set a mode, for exact
  positions);
- a 16:9 mode shows with bars, its taps right;
- back at 2780x1264: flipped again (no copy), as before;
- no GPU faults in the kernel log, in the game's context or Lomiri's.
No hardware limit is touched: only less drawing.

Not asked: `wp_viewporter` in Mir (route B in UTDeck's notes). It would scale in Lomiri instead of in
Xwayland and suit Wayland clients too, but needs Mir, qtmir's drawing and Lomiri's direct path changed
together, and the mode list would still need step 1.

### Done in the port (2026-12-03)

giuliac-ut's `docs/stage3-display-performance.md`, items 19 and 20, "P15, lower resolutions for X11
games":
- **One part more than asked: Mir.** The game's window has to take the mode's size, and Mir gave a
  fullscreen window the output's size (`mir1-0003`'s rule even restored a window made fullscreen for
  covering the screen once it asked for less). Desktop window managers read
  `_XWAYLAND_RANDR_EMU_MONITOR_RECTS`, which Xwayland puts on a game's top-level windows while it uses
  an emulated mode. **`mir1-0005`** does the same: a fullscreen X11 window's X size is its game's mode,
  while Lomiri's surface keeps the output's size; a window asking for the whole mode counts as covering
  the screen; back at the output's mode, the window gets the output's size again. qtmir and Lomiri are
  unchanged.
- **`xwayland-0005`**, steps 1 to 6 as asked:
  1. The list: 2780x1264, then 1184x540, 1576x720, 1896x864, 1976x900, then the fake modes that fit
     (36 in all); upright, the same sizes turned.
  2. A window in its game's mode is scaled into buffers of the output's size (RENDER's Composite with
     glamor, bilinear, edges padded: one GPU pass per frame). Lomiri sees an output-sized surface.
  3. Fit and centred with black bars; within 1 % of the screen's shape it fills (the four shaped modes
     do).
  4. Present does not flip a scaled window: the frame is copied into the window, then scaled. At the
     output's mode, flips as before.
  5. Pointer and touch mapped to the window; a touch on a bar goes to the nearest edge.
  6. The whole buffer damaged.

  A scaled window also follows a turn of the phone. A window made after the mode change gets the
  property at once (Mir does not reparent windows, so upstream's way of setting it did not reach it).
- **Live on the Ace 5** (both files bind-mounted over image `70992933...`'s, a Lomiri restart, held
  sideways). `tools/phone-debug/x11-mode-test.py` does what SDL2 does (RandR `SetCrtcConfig`, the window
  sized to the mode, fullscreen asked):
  - 1576x720: the window stayed 1576x720 at 0,0 and fullscreen, scaled to the whole 2780x1264, "filled,
    sharp" (the maintainer); taps on the corners and edges landed at the window's corners and edges
    (45,41; 1548,50; 1549,691; 22,381; 1552,299).
  - 1920x1080: scaled to 2247x1264 at 266,0, bars left and right; corner taps right, a tap on a bar at
    the window's edge (0,618).
  - Turned upright and back during 1576x720: 1264x577 with bars above and below, then the full screen.
  - Back at 2780x1264 each time; no GPU fault.
- **For UTDeck, with Desk Job:**
  - First, whether its resolution setting sets a RandR mode at all: its borderless "fullscreen"
    (`coop_fullscreen`) may only render smaller into a screen-sized window, which this does not touch.
    Xwayland logs "XWAYLAND: scaling window ..." in Lomiri's journal when it scales.
  - While scaled, each frame costs two GPU passes: Present's copy of the game's frame (1.1 million
    pixels at 1576x720) and the scale (3.5 million). The measurement against 2780x1264, which is
    flipped with no pass, says whether the trade pays.
  - A Vulkan or GL client while scaled was not tested in the port (Xwayland's ordinary copy path).

#### Checked in UTDeck: P15 (2026-12-03)

Read in giuliac-ut `16a020d` (`xwayland-0005`, `mir1-0005`) and on the Ace 5 (read only): the phone runs the
commit's Xwayland (`e8593637...`) and Mir (`libmir1server.so.53` `f83c989f...`), from a boot at 17:49, with no
bind mount; no window has been scaled in this boot yet (no "XWAYLAND: scaling window" in the journal).
- **Every step asked is there.** 1: `output_get_shaped_mode()` (the four heights, the width rounded down to a
  multiple of 8, smaller than the output and not already a fake mode, turned when upright), ahead of the fake
  list. 2: `xwl_window_enable_scaling()` and `xwl_window_buffers_get_scaled_pixmap()`: output-sized gralloc
  buffers (the hybris backend's, opaque for depth 24), filled black once, the window's pixmap composited in
  with a bilinear filter and padded edges, reused only after the compositor releases them. 3: fit and
  centre, a mode within 1 % of the output's shape fills it. 4: `xwl_present_check_flip()` refuses a scaled
  window. 5: pointer and touch through `xwl_window_surface_to_window()`; a touch on a bar goes to the nearest
  edge. 6: the whole buffer damaged at each attach, the opaque region the buffer's size.
- **`mir1-0005` is needed and right:** without it Mir would size the fullscreen window to the output, and the
  game's picture would no longer be its mode.
- **For UTDeck's touch controls (P16, added there):** a scaled window's lookup must be in the window's
  coordinates, since MangoHud draws the controls into the game's picture.
- **What it needs from a game:** a RandR mode change (SDL2's exclusive fullscreen does it). Desk Job runs in
  borderless fullscreen (`video.txt`: `setting.fullscreen` 0, `setting.coop_fullscreen` 1), which keeps the
  desktop's size, so it must be switched to exclusive fullscreen at a smaller mode (stage 7.5, L12).

## P16. Touch controls for X11 games (asked 2026-12-03)

UTDeck's stage 8.3 puts an on-screen gamepad over a game: a finger on one of its controls works UTDeck's virtual
pad (a uinput Xbox 360 controller the game reads like a real one), every other finger stays the game's mouse. For
Windows games this works on the Ace 5 since 2026-12-03 (Celeste played by touch). Which finger is on which control
can only be decided where the touches arrive, before the program sees them, since a finger on a control must not
also be a click: for Windows games that is UTDeck's Wine (its Wayland driver, UTDeck's Wine patch 0035). An X11
game (an x86-64 Linux game under FEX, such as Desk Job) gets its touches from the port's Xwayland
(`touch_handle_down`, `_up`, `_motion`, `_cancel` in `hw/xwayland/xwayland-input.c`, which turn each `wl_touch`
point into an XI2 touch and, for the first finger, the emulated pointer), so the same sorting is asked there.

**Asked: Xwayland sorts the fingers as UTDeck's Wine does** (the same files, rules and messages, so one helper
serves both). Xwayland is started once for the session, not per game, so it finds UTDeck's files by fixed names
in `$XDG_RUNTIME_DIR/utdeck-input/`, which UTDeck's input helper keeps while a game runs:
- `touch`: the helper's datagram socket (`AF_UNIX`, `SOCK_DGRAM`);
- `touch.on`: present while the controls are on;
- `touch.layout`: the layout (UTDeck writes it there for this; the format and the rule for where a finger counts
  as on a control are in UTDeck's `tools/ut-probe/touch-default.layout`: `NAME SHAPE CX CY SIZE [LABEL]` a line,
  the centre in fractions of the picture, the size in picture heights; round within 0.6 SIZE, pill within 1.1
  SIZE sideways and 0.6 SIZE up or down, dpad within 0.55 SIZE both ways, stick within 0.75 SIZE, first line
  wins); read again when it changes;
- `menu.hold`: present while UTDeck's in-game menu holds the input.

In `touch_handle_down`, for a surface of an `xwl_window`, with the socket present:
1. **The menu holds the input** (`menu.hold`): the finger goes to the helper as control `*`.
2. **The controls are on** (`touch.on`): the point (surface coordinates, against the window's size) is looked up
   in the layout; on a control, the finger goes to the helper under that control's name.
3. **The controls are off** (no `touch.on`): the finger stays the client's, and Xwayland sends `s` (show the menu
   button for 3 s); a finger that lands on the layout's `menu` control within those 3 s goes to the helper as
   `menu`.
A finger that goes to the helper gets no `XI_TouchBegin` (so no emulated pointer either); its moves and up go to
the helper too, and none of its events to the client, until it lifts. Messages, one datagram each, no answer
awaited (`MSG_DONTWAIT`): `d ID NAME X Y W H` (down at X,Y of a W x H window), `m ID X Y`, `u ID`, `c` (the
compositor cancelled every touch), `s`. Without the socket nothing changes. UTDeck's Wine patch 0035
(`dlls/winewayland.drv/wayland_pointer.c`, `utdeck_touch_*`) is the same logic for Wine, to copy from.

**For UTDeck (stage 7.5, L16):** the helper writes `touch.layout`; the x86 system's MangoHud gets UTDeck's
patches 0007-0009 (the menu, the settings reread, the controls' drawing) and Steam's container gets the
variables they read; the in-game menu is turned on for Steam Linux games. UTDeck then checks with Desk Job: the
controls drawn, each control works the virtual pad, a finger elsewhere is the mouse, the menu opens from "=" and
works by touch, and the controls step aside for a real controller (and, there, whether the game follows the real
pad when the virtual one goes: SDL numbers its controllers its own way). No hardware is touched: only where
touches go.

**Added after P15 (2026-12-03):** a window that Xwayland scales (P15's `xwl_window->scaled`) has a surface of the
output's size but a picture of its game's mode, possibly with bars. UTDeck's MangoHud draws the controls into the
game's own picture, so the lookup must be in the window's coordinates, not the surface's: the point taken through
`xwl_window_surface_to_window()` (as P15 does for touch and pointer), `W H` the window's size, and a finger on a bar
is on no control (the clamping to the nearest edge is for the client, not for the lookup). The `d` message then
carries window coordinates and the window's size, as for an unscaled window.

### Done in the port (2026-12-06)

giuliac-ut's `docs/stage3-display-performance.md`, items 19 and 20, "P16, UTDeck's touch controls for X11
games":
- **`xwayland-0007`** (`hw/xwayland/xwayland-input.c` only), as asked: the four fixed names in
  `$XDG_RUNTIME_DIR/utdeck-input/`; the menu's hold first (`*`), then a control with the controls on, then
  `s` and the menu button for 3 s with them off; no `XI_TouchBegin` (so no emulated pointer) for a finger
  that goes to the helper, its moves and up to the helper too; `d`, `m`, `u`, `c`, `s` as Wine's; the layout
  read again when it changes. Beyond the ask: without the socket nothing changes, and a down the helper
  does not take (a socket left behind, nobody listening) leaves the finger the client's; names up to 31
  characters (`key:NAME`), a name given twice taken from its first line as the helper does, "@" lines
  skipped. Xwayland logs "XWAYLAND: UTDeck touch controls: N from ..." when it reads the layout.
- **Changed from the ask: the whole screen.** Built first as asked (a scaled window's lookup in the game's
  picture, a finger on a bar on no control) and live-tested so. Seeing a 16:9 picture's controls pulled
  19 % toward the middle, the maintainer chose controls that keep their places on the whole screen
  whatever the game's resolution. So fingers are looked up on the window's surface, as Wine's patch 0035
  does: for a window Xwayland scales (P15, P17) that is the output's size, bars included, and `d`'s `W H`
  is the output's size (2780 1264 sideways). Nothing differs for a screen-shaped picture (P15's four
  sizes, Desk Job's 1576x720). For a picture with bars, MangoHud's drawing (inside the picture) and the
  lookup (the whole screen) now disagree, as they do in Wine today. For UTDeck: draw the controls outside
  the game's picture for such games (for Wine and X11 alike), and leave Wine's lookup on the whole surface
  rather than moving it into the picture as stage 8's note of 2026-12-03 planned.
- **Live on the Ace 5** (a stand-in helper, `tools/phone-debug/utdeck-touch-recorder.py`, and the X11 test
  clients with their new `controls` option, which draws the controls' areas): with the controls on, A, the
  menu and the left stick went to the helper with no press for the window, the middle stayed a press; off,
  taps stayed presses with `s`, and the menu within 3 s went to the helper; the menu's hold sent every tap
  as `*`; with no helper, every tap a press. In a 16:9 mode (P15), first as asked (A at 0.858, 0.718 of a
  1920x1080 picture; the bar a press), then whole-screen (A at 2425, 911 of 2780x1264; a tap on the bar
  itself `dpad`). No GPU fault.
- **Not yet:** a P17 window live (its test window stayed under Lomiri's bar that evening, so it was not
  scaled; found for later, not this change), and a game: Desk Job by touch is UTDeck's stage 7.5, L16.
  Held upright, the landscape layout's controls are about 2.2 times bigger against the width and cover most
  of the screen, in Wine as here; games are played sideways.

## P17. Scale a picture smaller than its fullscreen window (asked 2026-12-03)

A follow-up to P15, found when UTDeck tried it with Aperture Desk Job (stage 7.5, L12). P15 works as asked, but this
game does not reach it: its resolution list offers P15's four screen-shaped sizes, and at 1576x720 it holds 30 fps
at 5.9-6.2 W (8-10 W at 2780x1264), but its picture shows 1:1 in the top-left corner with black around it, in every
display mode of the game (exclusive fullscreen, borderless, windowed), and a 16:9 size the same.

**Why, read on the Ace 5** (UTDeck's `tools/ut-probe/x11/xemu.py`, read only, the game running at 1576x720): its
window is `2780x1264+0+0`, `_NET_WM_STATE_FULLSCREEN`, with no `_XWAYLAND_RANDR_EMU_MONITOR_RECTS`, and Xwayland
never logged "XWAYLAND: scaling window". **Desk Job sets no RandR mode.** It keeps a screen-sized window and only
makes its Vulkan picture (the swapchain) smaller. That picture cannot be flipped (its size is not the window's), so
Present copies it into the window at 0,0 (`xwl_present_execute`, then `present_execute_copy`), 1:1. A game made for
the Steam Deck can do this: there its compositor (gamescope) scales a picture smaller than its window to the
screen. OpenGL through zink, or Mesa's own X11 path, would present the same way.

**Asked: Xwayland scales such a picture as P15 scales a window in an emulated mode.**
1. **Noticing it.** In `xwl_present_execute`'s copy branch (a Present that is not a flip), Xwayland notes on the
   window the presented pixmap's size and offset. A window is **content-scaled** when it is a client's top-level
   window covering its output (fullscreen, or at 0,0 with the output's size), and its last two Presents were
   pixmaps smaller than the window in width or height, copied at offset 0,0. Any other Present ends it: a pixmap of
   the window's size (which flips again, as before), another offset, or the window no longer covering the output.
   A Present of a partial update (an update region smaller than the pixmap) neither starts nor ends it.
2. **Scaling.** P15's path (`xwl_window_buffers_get_scaled_pixmap()`: output-sized buffers, filled black once, a
   Composite with a bilinear filter and padded edges, reused after the compositor releases them, the whole buffer
   damaged, opaque for depth 24), with the **source rectangle the presented size** at 0,0 of the window's pixmap
   instead of the whole window. Fitted and centred with black bars, a picture within 1 % of the output's shape
   filling it, as P15 does. The rest of the window's pixmap (old, never shown) is not drawn. Logged as P15 does,
   with the presented size ("XWAYLAND: scaling window 0x... presented 1576x720 to 2780x1264 ...").
3. **Input unchanged.** The window really is the output's size, so pointer and touch positions stay in its
   coordinates, as now; a game that draws a smaller picture into a screen-sized window maps them itself (SDL's
   logical size, or the game's own code, as under gamescope). Unlike P15, no `xwl_window_surface_to_window()`
   mapping.
4. **Leaving it** (a full-size Present, a mode change, the window no longer covering the output): new buffers at the
   window's size and the whole window damaged, as P15's `xwl_window_scaling_changed()`; then flips as before.
5. **P15 keeps priority**: a window in an emulated mode is scaled by P15's rule; the content rule applies to the
   others.

The cost is P15's: Present's copy of the game's picture (1.1 million pixels at 1576x720) and the scale into the
output (3.5 million), against a flip at 2780x1264. UTDeck measured the game at 1576x720 already: a third less power
at the same 30 fps before any scaling; the scaling's share is to measure.

**For UTDeck:** nothing to set. UTDeck checks with Desk Job (its `video.txt` back as it was before, borderless
fullscreen):
- at 1576x720: the journal's "scaling window ... presented 1576x720", the picture fills the screen in shape; the frame
  rate, GPU load and clock and the power against 2780x1264, at the same spot for 30 s, with the overlay (UTDeck's
  MangoHud draws into the game's picture, so it is scaled with it);
- a 16:9 size with bars; back at 2780x1264: flipped again (no copy), as before;
- no GPU faults in the kernel log, in the game's context or Lomiri's.
For P16 (the touch controls): MangoHud draws the controls into the game's picture, so for a content-scaled window
the lookup takes the point into the picture's rectangle (the scaled rectangle, then the presented size), and a
finger on a bar is on no control.

### Done in the port (2026-12-03)

giuliac-ut's `docs/stage3-display-performance.md`, items 19 and 20, "P17, a picture smaller than its
fullscreen window":
- **`xwayland-0006`**, Xwayland only, steps 1 to 5 as asked:
  1. Noticed at each copied Present (`xwl_present_execute`, before `present_execute_copy`): a client's
     top-level window covering its output whose last two copied Presents were pixmaps smaller than it,
     at 0,0, is content-scaled. Once scaling, another smaller size is taken at once; a Present of the
     window's size, another offset, or the window no longer covering its output (also checked when the
     window or the output changes) ends it; a partial update neither starts nor ends it.
  2. P15's path with the presented size as the source rectangle; fit, bars and the 1 % rule as P15
     (the fitting code is now shared). Logged as "XWAYLAND: scaling window 0x... presented WxH to WxH at
     X,Y of WxH", and "no longer scaling window 0x..." at the end.
  3. Input unchanged: no mapping for a content-scaled window.
  4. Leaving it: new buffers and the whole window damaged; `check_flip()` still refuses every scaled
     window, so the first full-size Present is copied (and ends it), the next one flips.
  5. P15 first: a window in an emulated mode is never content-scaled.
- **Live on the Ace 5** (Xwayland `91156847...` bind-mounted over image `c64c9b22...`'s, one Lomiri
  restart, held sideways). `tools/phone-debug/x11-present-scale-test.py` does what Desk Job's swapchain
  does: a fullscreen screen-sized window, frames from `/dev/dma_heap/system` given with DRI3
  `PixmapFromBuffers`, presented at 30 a second, 2 s at the window's size, then the asked size, then 3 s
  at the window's size:
  - 1576x720 for 30 s: 60 flips, then 895 copies scaled "to 2780x1264 at 0,0", then 1 copy and 89
    flips; filled the screen (the maintainer).
  - 1920x1080 for 20 s: "to 2247x1264 at 266,0", bars left and right (the maintainer), flips before and
    after; taps on the picture's corners at 302,39 and 2537,36 (top), 339,1197 and 2461,1228 (bottom),
    on the bars at 159,659 and 2607,654: the screen-sized window's coordinates, not mapped.
  - P15's RandR path checked again on the same build: "from 1576x720", taps mapped to the mode's window.
  - No GPU fault.
- **For UTDeck, with Desk Job** (its `video.txt` back to borderless fullscreen): the journal line
  "presented 1576x720", the picture filling the screen, the numbers against 2780x1264; a 16:9 size with
  bars; back at 2780x1264 flipped again. The test client presents from Python, so Desk Job is the first
  Vulkan client on this path.
- **For P16:** as asked here, the lookup for a content-scaled window takes the point into the picture's
  rectangle: `scaled_x`, `scaled_y`, `scaled_dst_width`, `scaled_dst_height` on the surface, then
  `scaled_src_width`, `scaled_src_height` (the presented size), with `scaled_content` set.

### Found with Desk Job: its swapchain is the window's size (2026-12-03)

Read on the Ace 5 the same evening (read only, the game running at 1576x720 on the port's test Xwayland,
borderless fullscreen: `game/steampal/cfg/video.txt` has `setting.defaultres` 1576, `defaultresheight` 720,
`coop_fullscreen` 1, `fullscreen` 0). The picture was still 1:1 in the top left corner, and Xwayland logged no
scaling line. A watcher selecting Present's completion and idle reports on the game's window (the idle report
names each presented pixmap; `GetGeometry` gives its size) showed:
- **six swapchain images of 2780x1264**, the window's size, not 1576x720;
- every frame flipped (90 of 90 in 3 s), so Lomiri gets the game's own image with its picture in the corner.

So the game draws its 1576x720 picture into the top left of window-sized images, and P17's rule (pixmaps
smaller than the window) never sees one. The swapchain's size comes from **UTDeck's Mesa 26.3**
(`src/vulkan/wsi/wsi_common_x11.c`; with `UTDECK_FEX_THUNKS=vk` the game's Vulkan calls reach UTDeck's ARM64
Mesa):
- `x11_surface_get_capabilities()` reports `currentExtent`, `minImageExtent` and `maxImageExtent` all equal to
  the window's size (from `GetGeometry`), so the only swapchain a game may make is the window's size;
- Mesa makes its images at the size asked (`x11_surface_create_swapchain()`: `chain->extent =
  pCreateInfo->imageExtent`), so the 2780x1264 is what the game asked for: it apparently clamps its size to
  that range and then keeps drawing at its own resolution (P14's write faults were the same habit: 2780x1264
  drawn into 1192-row images).
- Mesa's Wayland surface (`wsi_common_wayland.c`) instead reports `currentExtent` undefined (`UINT32_MAX`) and
  `minImageExtent` 1x1: the program picks the size. Gamescope on the Steam Deck likewise lets a game's swapchain
  be smaller than its window and scales it, which is what this game (its "steampal" settings) expects.
- The game's SDL (2.x, `game/bin/linuxsteamrt64/libSDL2-2.0.so.0`) has no Xwayland case and sets no RandR mode
  in borderless fullscreen, so P15 does not apply either.

**Asked from UTDeck: a Mesa patch for X11 on Xwayland** (`tools/mesa-build/patches-26.3/`, the next number,
`wsi_conn->is_xwayland` only; a real X server keeps upstream's rules):
1. **The caps.** In `x11_surface_get_capabilities()`: `minImageExtent` 1x1 and `maxImageExtent` the window's
   size; `currentExtent` the window's size, as now. A game that takes `currentExtent` still gets the window's
   size (and its flips); one that clamps its own size, as Desk Job seems to, can now make a smaller swapchain.
   Not larger than the window: Xwayland would clip it, and P17 scales only smaller pictures.
2. **No "suboptimal" for a smaller swapchain.** Mesa reports `VK_SUBOPTIMAL_KHR` whenever the swapchain's
   size differs from the window's: at creation (`x11_surface_create_swapchain()`: `chain->status =
   VK_SUBOPTIMAL_KHR` when `chain->extent` is not `cur_width` x `cur_height`, so on every present) and at each
   `XCB_PRESENT_CONFIGURE_NOTIFY` (`x11_handle_dri3_present_event()`). A game that rebuilds its swapchain on
   `VK_SUBOPTIMAL_KHR` would rebuild it at every frame. On Xwayland, a swapchain no larger than the window in
   either direction should not count as suboptimal in those two places (a window that shrinks below it still
   does). Mesa's own switch, `vk_x11_ignore_suboptimal` (driconf, also readable from the environment), turns
   off every such report, resizes included, so it can serve for a first try, but not as the fix.
   The software path's check (`x11_present_to_x11_sw()`, `VK_ERROR_OUT_OF_DATE_KHR` on any size difference) is
   not used on this phone (DRI3), so it can stay.
3. **If Desk Job still makes 2780x1264 images** with 1 and 2 (it takes `currentExtent` when it is defined):
   `currentExtent` undefined (`UINT32_MAX`, `UINT32_MAX`) on Xwayland as well, as Mesa's Wayland surface does.
   The game then picks the size itself. Other games then take their own size too (usually the window's,
   from SDL), so check one other X11 Vulkan program (`vkcube`) still makes a window-sized swapchain and flips.
   A layer or log line printing `vkCreateSwapchainKHR`'s `imageExtent` would tell which case it is before
   trying.

**Then, with Desk Job** (its `video.txt` as now): the swapchain images 1576x720 (the watcher, or the log
line), Lomiri's journal "XWAYLAND: scaling window 0x... presented 1576x720 to 2780x1264 at 0,0 of
2780x1264", the picture filling the screen, and the checks under "Done in the port" above (16:9 with bars;
2780x1264 flipped again; no GPU fault). The port's Xwayland needs nothing more for this: the test client
presenting 1576x720 DRI3 frames into a 2780x1264 fullscreen window is exactly that case. The port's test
Xwayland stays bind-mounted until the phone's next reboot; after it, the next image will have it.

#### Checked in UTDeck: P17 with Desk Job (2026-12-03)

UTDeck's side done as asked: Mesa patch 0013 (`tools/mesa-build/patches-26.3/`, Xwayland only: minImageExtent 1x1;
no `VK_SUBOPTIMAL_KHR` for a swapchain made smaller than an unchanged window, while a change of the window's size
still counts; `UTDECK_X11_ANY_EXTENT=1` for currentExtent undefined; one log line per swapchain). Desk Job takes
currentExtent (the first try made "X11 swapchain 2780x1264 for a 2780x1264 window"), so it needs the switch, case 3.
With it: "X11 swapchain 1576x720 for a 2780x1264 window", Xwayland's "scaling window 0x40001a presented 1576x720 to
2780x1264 at 0,0 of 2780x1264", the picture filling the screen (the maintainer), no GPU fault, the GPU about 70 %
at 500-580 MHz and 6.2 W against 97-99 % at 903 MHz and 8-10 W at 2780x1264, both at 30 fps. **P17 works with a
Vulkan game.** Still to try in UTDeck: a 16:9 size with bars and the way back to 2780x1264 with this game.

## P18. A rootful Xwayland window that is an app's and fullscreen (asked 2026-12-06)

**What UTDeck needs it for.** Stage 8.8 shows Steam's own interface (its desktop window and Big Picture) on the
phone, on the GPU. Measured on the Ace 5 (UTDeck's `stage8-roadmap.md`, "8.8", step 1): on Lomiri's own Xwayland
(`:0`) Steam's large windows kept positions from when the X screen was portrait (x -758, y 530 on the
landscape 2780x1264 screen), so touches on the left third and in the lower part fell outside the X screen, and
each of Steam's windows (main, chat, ads) became a full-screen window of its own. On a rootful Xwayland
(`Xwayland :51 -geometry 2780x1264 -fullscreen`, the port's binary, which has DRI3 there too) everything was right:
Steam's windows at 0,0, touch and the pad's trackpad over the whole window, Steam smooth on the GPU, Big
Picture working. Two things of that window are not right yet, and both are in Xwayland:

1. **Its app id.** Xwayland 23.2.6 names its rootful window `org.freedesktop.Xwayland` (`xdg_toplevel_set_app_id`
   in `hw/xwayland/xwayland-window.c`), so Lomiri makes it an app of its own ("Received a surface count changed
   event from an app that's not in the Launcher model, creating icon..."), with its own icon and card. UTDeck
   needs it to be UTDeck's, as games' windows are (qtmir ties a window to the app whose id equals the window's
   `xdg_toplevel` app id; UTDeck's Wine sets it from `UTDECK_APP_ID`, its patch 0016). **Asked:** when started
   rootful, Xwayland takes its window's app id from an environment variable (`XWAYLAND_APP_ID`, or UTDeck's
   `UTDECK_APP_ID`: the port's choice), its own name otherwise.
2. **Fullscreen.** With `-fullscreen` it logs "missing viewport support in the compositor, ignoring fullscreen":
   Xwayland's rootful fullscreen scales its screen to the output through `wp_viewporter`, which Mir 1.8 lacks
   (as P15 found). So the window is a normal one, under Lomiri's top bar. **Asked:** when the rootful screen's
   size equals the output's (no scaling needed), Xwayland asks for fullscreen all the same (`xdg_toplevel_set_fullscreen`)
   without a viewport; or, if the port prefers, P15's own scaling for the general case.

**How UTDeck would use it:** UTDeck starts `Xwayland :N -geometry <the screen in landscape> -fullscreen` with
UTDeck's app id, Steam on it; the window then sits in UTDeck's card next to the library and the games' windows.
Not asked: anything about hiding the window (UTDeck brings its own windows over it; replaced by the addition
below). To check after: Lomiri's landscape-only rule from UTDeck's desktop file applying to it, and whether
Lomiri pauses it with the app.

### Addition: the window starts hidden, and is shown and hidden on request (asked 2026-12-07)

**Why the first ask is not enough.** The maintainer chose way A for stage 8.8: Steam lives on that rootful
Xwayland all the time, as hidden Steam lives on Xvfb today (a user service, `utdeck-steam`, started before the
first game and running while UTDeck's app is closed or paused), not only while Steam's interface is on screen.
UTDeck's `steam-service.sh` can already do it (`UTDECK_STEAM_SCREEN=gpu`; Xvfb stays the default until this is
done), and the Ace 5 showed what happens then:
- the Xwayland's window appears on Lomiri as soon as it starts, black, before Steam has shown anything, and takes
  the screen from whatever was in front;
- closing its card from the app switcher ends the X server, and Steam with it two seconds later (seen
  2026-12-07 00:16:50: Xwayland `:51` exited, then Steam);
- with P18's app id it would be a window of UTDeck's even while UTDeck's app is not running, and closing UTDeck's
  card would end Steam in the middle of a download or a cloud upload.

Inside the X screen UTDeck already hides Steam's own windows (a window manager's minimize, measured to free
their GPU memory and to restore cleanly); what UTDeck cannot do from outside is make the Xwayland's own Wayland
window go away and come back. **Asked, in the port's Xwayland, for a rootful screen only:**

3. **Start hidden** when asked at start (an environment variable or an option, the port's choice, e.g.
   `XWAYLAND_HIDDEN=1`): the X server runs and X clients connect and draw, but there is no Wayland window, so
   Lomiri shows nothing (no card, no icon, nothing taken from the app in front).
4. **Shown and hidden on request** while it runs, by a means an X client of the same user can use, e.g. a
   property on the X root window that Xwayland watches (`_XWAYLAND_SHOWN`, CARDINAL, 1 shown, 0 hidden; the port's
   choice of name and type). Shown: the toplevel created with P18's app id and fullscreen, as at a normal start,
   the screen's current picture in it. Hidden: the toplevel destroyed (Lomiri drops the window and its card). X
   clients go on while hidden: a client waiting for a frame (Present, frame callbacks) must not stall for good, as
   with any Xwayland window nobody sees, and nothing is drawn for the hidden screen.
5. **A close from Lomiri hides instead of ending** (`xdg_toplevel.close`, sent when the card is swiped away or
   its app closed): the window hidden as in 4, the X server and its clients left running, and the root property
   set to 0, so UTDeck can tell that the person closed it. Ending the X server stays a matter of a signal, as
   today.

**How UTDeck would use it:** `steam-service.sh` starts the GPU screen hidden, with UTDeck's app id; the library's
Steam button sets the property to 1 (and restores Steam's window inside the screen), going back to the library
sets it to 0; a game started from Steam's interface gets the screen hidden first; if UTDeck's app ends, UTDeck
sets 0. With that, the GPU screen can become UTDeck's default and Xvfb is no longer needed for Steam.

**Not asked:** anything in Lomiri or Mir (the window simply comes and goes), or scaling (the screen is the
panel's size).

### Done in the port (2026-12-07)

giuliac-ut commit `db407a2` (its `docs/stage3-display-performance.md`, items 19 and 20), `xwayland-0008`, rootful
only (Lomiri's `:0` unchanged):
- **The app id:** `XWAYLAND_APP_ID`, Xwayland's own name without it.
- **Fullscreen:** with no `wp_viewporter`, `-fullscreen` is kept and the screen shown unscaled; the caller picks
  the size (`-geometry`). A size Lomiri gives other than the screen's is logged ("XWAYLAND: the compositor gives
  the fullscreen window WxH ...").
- **Shown and hidden:** with `XWAYLAND_HIDDEN` set (1 starts hidden, 0 shown; unset: as upstream). Xwayland keeps
  `_XWAYLAND_SHOWN` (CARDINAL, 1 or 0) on the root window; a client writing it shows or hides the window. Hidden:
  no `xdg_toplevel` and no buffer, so Lomiri shows nothing; shown: a new toplevel as at a start. A close from
  Lomiri hides it and sets 0. The state outlives a server reset. Not with `-decorate`.
- **Found:** a rootful Xwayland has only the X server's generic Present, which completes every frame on its own
  60 Hz clock, shown or hidden. So no client ever waits on the hidden window, but a client that keeps drawing
  keeps drawing (up to 60 frames a second, into the X screen only): Steam's windows must be minimized inside the
  screen when it is hidden.
- **Live on the Ace 5:** a test Xwayland `:51` with UTDeck's app id beside Lomiri's `:0` and hidden Steam: started
  hidden with nothing on Lomiri; shown, hidden and shown again by the property, fullscreen with no top bar, in
  UTDeck's card; the card swiped away hid it, set 0, and the X server and its client went on; no GPU fault.
- **Not checked in the port:** Steam on it, Lomiri's landscape rule from UTDeck's desktop file for this window,
  and whether Lomiri pauses it with UTDeck's app.

### Read in UTDeck (2026-12-07)

What was asked, done as asked; the patch read: the property is acted on only on the root window of a rootful
screen started with `XWAYLAND_HIDDEN`, Xwayland's own write of it does not loop, and a hidden window drops its
pending frame callback. UTDeck's side: `steam-service.sh` starts the GPU screen with `XWAYLAND_HIDDEN=1`,
`XWAYLAND_APP_ID` (the running app's `package_app`, else `utdeck.alphaliu01_utdeck`) and `-noreset` (a reset
would drop the root window's `Xft.dpi`, Chromium's zoom; Steam restarting after an update is its last client
leaving); `xwin.py --shown 1|0` sets the property. The Ace 5 already has Xwayland `590527b3...` from the image.
Still to try with Steam: the window shown and hidden around Steam's interface, touch on it, the landscape rule,
and pausing with the app.

## P19. Give a background process's GPU memory back (asked 2026-12-07)

**What UTDeck needs it for.** Stage 8.8 (UTDeck's `stage8-roadmap.md`, "8.8") puts Steam's interface on the GPU,
always running on a rootful Xwayland of UTDeck's (way A, the maintainer's choice), instead of hidden Steam on Xvfb
drawing on the CPU. During a game, UTDeck frees Steam's memory as stage 5.3 does: `game-run.sh` writes Steam's
cgroup's `memory.reclaim`, and on the Ace 5 that takes Steam's group from 206-3158 MB down to 1-40 MB in RAM within
2 s (game logs, 2026-12-01 to 12-06). That reaches ordinary memory only. GPU memory (KGSL's allocations, which on
this phone come out of the same RAM) stays where it is. Measured on the Ace 5 with UTDeck's Mesa in Steam's web
helper (the embedded Chromium that draws Steam's interface), summed over its processes from
`/sys/class/kgsl/kgsl/proc/PID/gpumem_mapped` and `gpumem_unmapped`:

| Steam's interface | Its GPU memory |
| --- | --- |
| never shown (Steam with no window) | 42 MB |
| the store open | 173 MB |
| right after scrolling Big Picture | 688 MB |

plus 8-25 MB for the Xwayland itself. With Xvfb that memory did not exist (llvmpipe draws in ordinary memory,
which reclaim reaches). UTDeck closes Steam's windows when a game starts, which should bring most of it back (not
measured yet); what Chromium keeps after that, and the 42 MB, stay in RAM for the whole game.

**What the kernel already has (read on the Ace 5, 2026-12-07, kernel `6.1.175-halium`).** KGSL's per-process reclaim:
each process with GPU memory has `/sys/class/kgsl/kgsl/proc/PID/state` ("foreground" by default) and
`gpumem_reclaimed`; `/sys/class/kgsl/kgsl/` has `max_reclaim_limit` (51200) and `page_reclaim_per_call` (38400).
In Qualcomm's driver (`kgsl_reclaim.c`; UTDeck has not read this kernel's copy, so to be confirmed in the port), a
process written "background" has its GPU memory pushed out (to swap) when the driver reclaims, and "foreground"
brings it back in before the process uses the GPU again. `state` is
`-rw-r--r-- root`: UTDeck runs as phablet and cannot write it.

**Asked:** a way for UTDeck to set `state` of its own user's processes:
1. **"background" for given processes while a game runs, "foreground" afterwards.** For example a call next to
   P1's `Hold` on `io.github.alphaliu01.utdeck.Performance1` (the port's root service that UTDeck already calls),
   or a mechanism the port prefers. Only processes of the calling user (phablet); never Lomiri or the game.
2. **The memory actually given back.** If "background" only marks the process and the memory moves out only when
   the system is short, then also a way to make the driver reclaim those processes at once (as `memory.reclaim`
   does for ordinary memory), within the driver's limits.
3. **What the port finds in the driver:** which memory "background" can push out (a process's own allocations;
   presumably not buffers shared with another process, such as a window's buffers shared with Xwayland), and
   where it goes (zram, as ordinary memory, or elsewhere).

**How UTDeck would use it:** `game-run.sh`, where it already writes Steam's `memory.reclaim` once the game is in
front, would also put the web helper's processes and Steam's Xwayland in "background" and log the GPU memory before
and after (`gpumem_mapped`, `gpumem_reclaimed`); when the game ends, "foreground" again before Steam's window can be
shown. If Steam's window is opened during a game, the process is set to "foreground" first.

**Not asked:** anything for games themselves (the game is the foreground process), or a change to the driver's
limits.

### Done in the port (2026-12-07)

giuliac-ut commits `696b37f` and `8d615f9` (its `docs/stage3-display-performance.md`, item 12, "GPU memory in the
background"; the same section in its copy of this file):
- **Ask 1:** `Performance1` version 3. `GpuBackground(au pids, u pid) -> (u id, au set)` puts each of `pids` in
  "background" while process `pid` (the game) runs, or until `GpuForeground(u id)`; it returns the processes set.
  Refused, each with a line in the service's journal: another user's process, one with no GPU memory, Lomiri's unit
  (its Xwayland `:0` included), the on-screen keyboard, and the game, any `Hold`'s process and their children.
  "foreground" comes back at the game's end, when the caller leaves the bus, at the service's idle end, and after a
  crash of the service. Pids are as seen outside any container.
- **Ask 2:** not possible with the vendor's driver alone (it reclaims only when kswapd, the kernel's background
  reclaimer, calls it, and kswapd reaches it only when memory is nearly gone: about 1.9 GB available in the port's
  test). So the port's kernel adds `/proc/sys/vm/shrink_module` (kernel patch 0010, `mm/vmscan.c` only, root only):
  writing a module's name runs that module's memory-giving callbacks once, as kswapd would. The service writes
  `msm_kgsl` there after `GpuBackground`, and again every second while more memory moves (at most 8 times). The
  kernel's symbol lists are the released kernel's, so the vendor's modules load as before.
- **Ask 3, from the driver's sources:** only what a process allocated through KGSL itself can go (not secure
  memory; not CPU-cached buffers on a device that is not IO-coherent, which this one is, so Turnip's cached buffers
  qualify too: `kgsl.c`, the rule after `kgsl_allocate_user`). Imported buffers (dma-bufs shared with another
  process, `imported_mem`) never go. At most 200 MB a process (the vendor's `max_reclaim_limit`), 150 MB a request
  (`page_reclaim_per_call`). The pages go to swap, which here is zram (compressed in RAM). A process that submits
  GPU work gets all its memory back before the work runs, so only a process that has stopped drawing stays out.

### Checked in UTDeck (2026-12-07)

On the Ace 5 with the installed kernel and image. Steam on UTDeck's rootful Xwayland `:51` with UTDeck's Mesa (stage
8.8's test setup); the maintainer opened Big Picture, scrolled and closed it; Steam's desktop window minimized as a
window manager does; then one `GpuBackground` (as phablet) of the web helper's browser and GPU processes and
Xwayland `:51`, held by a `sleep` standing in for the game, for 60 s (`gb88.sh` in the session's scratch folder):

| Moment | Steam's GPU memory | Pushed out | Free RAM |
| --- | --- | --- | --- |
| minimized, before the call | 312 MB (browser 217, GPU process 63, Xwayland 32) | 0 | 7068 MB |
| 2 s after | 312 MB | 246 MB | 7207 MB |
| 4-60 s after | 312 MB | 288 MB (browser 192, GPU process 63, Xwayland 32) | 7170-7239 MB |
| 2 s after the `sleep` ended | 312 MB | 0 | 7094 MB |

- All three processes were accepted. The service answered `uau 1 3 ...` (id 1, three processes set).
- 92 % went out within 4 s and stayed out for the whole minute: minimized Chromium does not draw. The browser
  process kept 25 MB, as the service's last request moved no more.
- Free RAM rose about 165 MB, not 288: swap is zram, so the gain is what compression saves (swap used 155 MB).
- Everything came back within 2 s of the game's end; swap back to 1 MB. The window, restored afterwards, looked
  normal and scrolled (the maintainer).
- Not reached, as the port said: imported buffers, 103 MB (browser), 107 MB (GPU process) and 330 MB (Xwayland)
  in each process's count, mostly window images shared among them (so partly the same buffers counted twice);
  unchanged by minimizing.

**UTDeck's side:** `game-run.sh` calls `GpuBackground` with Steam's web helper and Xwayland pids and its own pid as
the game, right where it writes Steam's `memory.reclaim`, and logs `gpumem_reclaimed`; before Steam's window is
shown during a game, `GpuForeground`. Stage 8.8, with `steam-service.sh` on the rootful Xwayland.

## A correction to the port's notes

Item 17's last paragraph names `steam-in-container.sh` as Steam's own launch path, not changed yet. That
script is ARMDeck's (the OnePlus 8 project, whose documents share UTDeck's repository), not UTDeck's.
Steam games on this phone start through UTDeck's `utdeck-compat` and `game-run.sh`, which already calls
`RequestCap`.
