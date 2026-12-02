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
| **P7** X11 with the GPU | **done in the port** (2026-12-02, giuliac-ut `c761e81`, `tools/xwayland/`: Xwayland with a libhybris glamor backend and DRI3, `XwaylandShm: false`); in image `612d5204...`, installed on the Ace 5 and read there the same day (the image's Xwayland on `:0` without `-shm`, on the GPU). One correction from UTDeck: MAILBOX is not safe either (see "Checked in UTDeck" under P7) | x86-64 Linux games that present only through X11 (UTDeck's stage 7.3: Aperture Desk Job), OpenGL (GLX) games, and possibly Steam's own interface; UTDeck's side is [x11-with-the-gpu.md](x11-with-the-gpu.md). **Asked 2026-12-02:** opaque (depth-24) windows reach Lomiri as `BGRA_8888` and are blended with what is behind them (see P7, "Asked from UTDeck's step 3"); **fixed in the port the same day** (`xwayland-0003`, Xwayland `9c7cc4f5...`, in image `3f6be1ed...`, installed on the Ace 5 the same day); checked by UTDeck: the right fix for now, at two GPU copies per frame for a fullscreen opaque game (see P7, "Checked in UTDeck: the opaque fix") |
| P9 smaller items | open | only if a measurement asks |
| **P12** Mir's warning on every game frame | **done** (2026-12-02, `tools/mir1/`; Lomiri logged 0 lines in 20 s of Celeste, 1200 before); installed on the Ace 5 by the maintainer the same day (the packaged path holds `5a26e728…`, no bind mount, after a boot at 10:50) | every game: Lomiri logs one line per frame (3600 a minute at 60 fps); see P12 |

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

## A correction to the port's notes

Item 17's last paragraph names `steam-in-container.sh` as Steam's own launch path, not changed yet. That
script is ARMDeck's (the OnePlus 8 project, whose documents share UTDeck's repository), not UTDeck's.
Steam games on this phone start through UTDeck's `utdeck-compat` and `game-run.sh`, which already calls
`RequestCap`.
