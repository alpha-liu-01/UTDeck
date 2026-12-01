# For giuliac-ut: what UTDeck's stage 6 leaves to the port

Written 2026-11-28 in UTDeck's repository, to be copied into giuliac-ut. UTDeck's side of the same
work is UTDeck's `docs/ut-deck/stage6-roadmap.md`; the numbers here come from the port's own stage 3
notes (`docs/stage3-display-performance.md`) and from the phone (read-only, 2026-11-28).

Each item is something only the port can do: vendor services, the kernel, Mir and Lomiri, the vendor's
values. UTDeck asks for them through interfaces in its own namespace and never names a phone, as with
`DisplayTiming1` and `Boost1`.

## Status and order (2026-11-30)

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
| P7 X11 with the GPU | open | later: only hidden Steam's interface would use it |
| P9 smaller items | open | only if a measurement asks |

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

## A correction to the port's notes

Item 17's last paragraph names `steam-in-container.sh` as Steam's own launch path, not changed yet. That
script is ARMDeck's (the OnePlus 8 project, whose documents share UTDeck's repository), not UTDeck's.
Steam games on this phone start through UTDeck's `utdeck-compat` and `game-run.sh`, which already calls
`RequestCap`.
