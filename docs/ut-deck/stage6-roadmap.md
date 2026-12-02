# Stage 6: a stronger phone, the plan

Written 2026-11-28, after the OnePlus Ace 5 port (giuliac-ut, its own repository) reached daily use
and ran UTDeck. Goal (from [feasibility-and-roadmap.md](feasibility-and-roadmap.md)): UTDeck on a phone
fast enough for the GPU-bound games, built with UTDeck's needs in mind. This file is UTDeck's side:
what UTDeck does on this phone that it did not need on stone and the Nothing Phone (1), and what it
leaves undone today. What belongs to the port is listed in
[stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), to be copied there.

Read for this plan: the port's stage 3 notes
([giuliac_stage3-display-performance_to_UTDeck.md](giuliac_stage3-display-performance_to_UTDeck.md),
the same file as giuliac-ut's `docs/stage3-display-performance.md` on 2026-11-28), UTDeck's own code, and
the phone itself (read-only over adb, 2026-11-28).

## Terms used here

- *cluster* = a group of CPU cores of one kind. This phone: 2 Cortex-A520 (cpu 0-1, small and slow),
  5 Cortex-A720 (cpu 2-4 and 5-6), 1 Cortex-X4 (cpu 7, the fastest). *cpu_capacity* = the kernel's
  size of a core, 1024 for the biggest: 379, 923 (cpu 2-4), 867 (cpu 5-6), 1024 here.
- *uclamp_min* = a floor a thread (or a group of threads) asks the scheduler for: "I need at least
  this share of the biggest core". The scheduler then picks a core that big and a clock that high,
  from the vendor's own table. UTDeck's boost (stage 3.5) sets it.
- *cgroup* = the kernel's group of processes with its own limits; systemd makes one per service or
  *scope* (a group around processes that something else started). On this phone phablet's services
  get the `cpu` and `memory` controllers.
- *affinity* = the set of cores a thread may run on (`taskset`); a thread may change its own and its
  user's threads' without root.
- *WALT* = Qualcomm's scheduler load tracking; *core_ctl* = its core parking (switching whole cores
  off when idle).
- *fsync* = Wine waiting on Windows objects through the kernel's `futex_waitv` instead of asking
  wineserver; *NTSync* = the kernel driver that does the same with Windows' own semantics.
- *device profile* = a small table of what one phone or GPU needs (stage 10's item 1, brought forward).
- *hitch* = one frame that takes much longer than those around it (here: more than twice the mean of
  its second); a few per minute are what a player feels as microstutters, even at a good average.
- *thermal balance* = which parts (GPU, A720s, A520s, X4) keep their clock longest once the phone is hot
  and which give way first; the heat budget stays the same, only its share changes.

## Where it stands (2026-11-28)

**The port already did**, measured (details in the port's notes):
- Turnip on the Adreno 750 with UTDeck's patches: Vulkan 1.4, DXVK 2.7.1's features 41 of 41, the
  16- and 8-bit storage DXVK 3 needs, `descriptorBuffer` (VKD3D-Proton), presenting through
  `android_wlegl` at the panel's 120 Hz with 0.6 ms of CPU per frame; zink with OpenGL 4.6 and ES 3.2.
- The display for games (its items 17 and 18): `io.github.alphaliu01.utdeck.DisplayTiming1` (a cap
  request picks the lowest panel rate the cap divides, with the exact cap, a timing file and a phase
  search per game), MangoHud patch 0004 (the limiter on the panel's refresh grid), `game-run.sh`
  asking for the cap; 30, 40, 45 and 60 fps even within 0 to 2 %. Q-Sync measured: this panel only
  skips refreshes on its 120 Hz grid, so no rate off the grid.
- The boost: this kernel refuses `uclamp_min` without `CAP_SYS_NICE`, so the port offers
  `io.github.alphaliu01.utdeck.Boost1` (root, only on the caller's own threads) and `utdeck-boost.py`
  hands refused threads to it (app 0.3.59): Stray 30 to 41 fps with the boost against 30 without.
- Thermal throttling on the skin sensor (55 and 62 °C, the X4 last and never below 2.5 GHz) and
  OnePlus's horae for the surface temperature.
- UTDeck's runtime `11.16-20261128` (MangoHud patch 0004, Wine patches 0021-0027) and app 0.3.59
  installed; Stray, Tales of Arise and others started from Steam.

**What still holds this phone back** (Stray at 24 to 30 fps at any resolution, no thread saturated, the
X4 often idle; the port's item 12):
- the vendor caps the clocks until Android's performance service lifts them for a game
  (`sched_fmax_cap`: A520 1.8 of 2.27 GHz, A720 2.7 of 3.15 and 2.96 GHz), and `core_ctl` parks the
  three fastest cores at idle; nothing on Ubuntu Touch sends the hints: **the port's** (its list);
- every stage between a game's frame and the panel runs partly on the A520s (Lomiri, Mir, the
  composer, PulseAudio, 59 % of all interrupts), and Lomiri commits about 19.5 ms after a frame is
  handed over: **the port's**;
- the GPU governor keeps 310 to 578 MHz at 70 to 83 % busy: **the port's**;
- and UTDeck's own items below.

## What UTDeck does not do on this phone (found 2026-11-28)

| # | UTDeck feature | On this phone | Seen in |
| --- | --- | --- | --- |
| F1 | Sampler temperatures | **none**: it matches only `cpu-*-usr`, `gpuss-*-usr`, `*-skin-therm-usr` (older Qualcomm kernels); here they are `cpu-1-2-0`, `cpuss-0`, `gpuss-0`, `skin-msm-therm`, `shell_*`, `xo-therm` | every `.sensors` file: "0 CPU zones, 0 GPU zones, skin none" |
| F2 | Freeing Steam's memory during a game (stage 5.3) | **does nothing**: no `/proc/<pid>/reclaim` on this kernel | the game logs: "this kernel has no /proc/<pid>/reclaim, Steam left as it is" |
| F3 | Boost | works only through the port's root service, by polling every 2 s; every thread gets 1024, the X4's size, so all of them are told only the X4 is big enough | port item 12; `boost:` lines |
| F4 | Fast synchronization | **off on both bases**: Proton's Wine has fsync and this kernel has `futex_waitv`, but fsync starts only with `WINEFSYNC=1` (`server/fsync.c`), which UTDeck never sets; Hangover's Wine has no fsync; neither runtime is built with `linux/ntsync.h` (the build container's headers predate it) | `defaults.env`, Wine sources |
| F5 | DXVK | **2.7.1**, pinned for Adreno 6xx (no 16-bit storage there); the Adreno 750 has what DXVK 3 needs, and DXVK 3.2 came out on 2026-11-26 | `build-runtime.sh` |
| F6 | Mesa | 26.2.5 with patches made for the Adreno 619: 0002 (one KGSL submission per command buffer, stone's frozen Lomiri and GPU timeouts) costs a submission per command buffer on a GPU with a hardware scheduler; 0006 (VKD3D-Proton's fifth descriptor set) is for the A6xx's five sets | `tools/mesa-build/patches/` |
| F7 | Core placement | none: the game's threads run where WALT puts them (DXVK's command thread on an A520 in Stray), while UTDeck's own helpers and Steam compete for the big cores | port item 12 |
| F8 | 32-bit translator | Box64 by default, chosen on stone's A78 cores (stage 3.4); this CPU has LSE2 and RCPC2, which make FEX's x86 memory ordering cheaper | `game-run.sh`, port item 9 |
| F9 | Frame cap choices in the app | off, 28, 30, 40, 45, 48, 60 (the Nothing Phone (1)'s); 90 and 120 are even caps here, 28 and 48 are not, and the service says which are | `GameSettings.cpp` |
| F10 | Resolution choices in the app | 1200x540 to 2000x900, for 2400x1080; this panel is 2780x1264 | `GameSettingsPage.qml` |
| F11 | The overlay's temperatures | to check: MangoHud's sensor lookup was taught KGSL and the battery (patches 0001 and 0002), not this phone's zones | |
| F12 | OpenGL games with vsync on | zink waits for Lomiri's frame callback before it sends a frame (stage 1.4): 74 fps where the vendor driver gives 117 | port item 10 |
| F13 | Thermal balance per game | **one order for every game** (the port's rules: the GPU and the A720s give way at 55 °C, the X4 last), while the baseline's games want three: Stray ends held by the GPU, Tales of Arise by the X4 alone, Ys IX by the GPU and its work spread over the A720s at 499 MHz | [stage6.1-measuring.md](stage6.1-measuring.md) |
| F14 | Hitches | **not counted**: the frame log keeps each second's mean and longest frame only, and nothing reports how often a frame is late; a rough count from it (2026-11-28): Tales of Arise 17 % of seconds with a frame over twice the mean (3-10 a minute after the first, 90-130 ms), Ys IX 7 % (0-6 a minute), most in the first minute, no clear rise once the A720s are cut | the `.frames` files |

Not UTDeck's, although the port's notes name it: `steam-in-container.sh` is ARMDeck's (the OnePlus 8),
not UTDeck's; Steam games here start through `utdeck-compat` and `game-run.sh`, which already asks for
the cap.

## Substages

| Substage | Goal | Exit |
| --- | --- | --- |
| **6.1 Measuring on this phone** | F1 and F11: thermal zones found by what they are on any Qualcomm kernel (with or without `-usr`, `cpu-*`, `cpuss-*`, `gpuss-*`, `*skin*`, `shell_*`), in the sampler and the overlay. A per-thread view for a run (which thread on which cluster, how busy: the port's item 12 did it by hand) as a tool. The baseline: Stray, Tales of Arise, Ys IX, Need for Speed, Celeste at the port's state, cool phone, overlay Full. F14: hitches counted for every run, first roughly from the `.frames` file (seconds whose longest frame is over twice their mean, per minute), then the frame logger keeping every frame's time for the run (the 1 % longest frames, the hitches per minute) so later stages are judged on stutters and not only on the average | The `.sensors` file and the overlay show CPU, GPU and skin temperatures on this phone and on stone; one table of the five games with frame rate, hitches, clusters' clocks and loads, temperatures |
| **6.2 The game in its own cgroup** | `game-run.sh` (or `utdeck-compat`) starts the game in a systemd user scope of its own, so it no longer shares Steam's cgroup. Then: (a) the boost as a group floor, `cpu.uclamp.min` on the game's scope (every thread, new ones too, no polling, no root; the `cpu` controller switched on for the scope); (b) Steam's memory pushed out with `memory.reclaim` on Steam's own unit, which phablet may write (stage 5.3's way (b), ruled out on stone because the game was inside Steam's group). On every phone (the maintainer); where a kernel lacks a piece, the old way stays as its fallback: the per-thread boost (with Boost1 where the kernel needs it), `/proc/<pid>/reclaim` (stone's and the Nothing Phone (1)'s 5.4 kernels have no `memory.reclaim`). Behaviour as today (the same floor for every thread), so it does not move 6.1's baseline | On this phone: the boost from the scope at least as fast as Boost1's (Stray), Steam's memory given back and its cloud save at the exit as before; on stone and the Nothing Phone (1) every game starts, plays and quits as before (no crash), the boost as before |
| **6.3 Per-GPU driver choices** | F5 and F6, through a device profile (the GPU family read at start): DXVK 3.2 the default on Adreno 7xx (the maintainer), with 2.7.1 an optional download there (a per-game fallback, through `get-runtime.sh`'s checked downloads); Adreno 6xx keeps 2.7.1 (no 16-bit storage for DXVK 3); a newer Mesa base (Turnip's changes on Mesa's main branch since 26.2.5) measured against 26.2.5 on the a7xx; patch 0002 limited to the GPUs that need it; F12, zink's frame callback wait, a patch (stage 1.4's finding) | Stray, Tales of Arise and a Direct3D 12 game before and after each change; stone's games still run (its profile unchanged) |
| **6.4 Synchronization** | F4: fsync on Proton's base when `futex_waitv` works (`WINEFSYNC=1`, with its `/dev/shm` files cleaned at the end); both runtimes built with `linux/ntsync.h`, so they use `/dev/ntsync` by themselves when the port's module exists; `syncbench` and `wineserver-cost.sh` on two games per base; which base is the default on this phone decided from the numbers | Round-trip and wineserver numbers with and without fsync; a game measured on both bases; NTSync ready (a runtime that finds `/dev/ntsync`) |
| **6.5 The translators** | F8: Box64 against FEX for 32-bit code on this CPU (Need for Speed, Goat Simulator, Celeste), and FEX's and Box64's newest releases; the default per CPU features, not per phone | A table per game and translator; the default chosen |
| **6.6 Placement and the size of the boost** | F3 and F7, by `cpu_capacity`, never by phone name, in three steps first planned from the smallest change to the largest: (1) UTDeck's helpers (sampler, pause, keep-awake) and hidden Steam onto the smallest cores while a game runs (the maintainer: Steam's downloads and cloud save slower then is fine); (2) the game and its wineserver off them (affinity); (3) the floor sized to the clusters. Reviewed 2026-12-01 against 6.9 (below, "6.6 and 6.8 reviewed"): step 3 settled by 6.9 (no floor under a clock profile, and the floor's size did not change the power or the throttled frame rate), step 2 dropped (the maintainer, 2026-12-01; the scheduler already keeps the game's threads off the A520s: 2-5 % of a core in play), step 1 done 2026-12-01 (the app's setup check under the game and the sampler's `ps` cut, hidden Steam on the smallest cores while a game runs): **6.6 done** | One 10-minute Stray run: the CPU time of the game's scope against Steam's and the app's groups and `game-run.sh`'s helpers; step 1 tried only if the others take more than a few percent of a core, and kept only if the frame times and the sound measure better |
| **6.7 The display choices in the app** | F9 and F10: the frame cap list from `DisplayTiming1` when a phone offers it (its modes and the even caps, 90 and 120 included; uneven ones marked), the old list elsewhere; the resolution list from the panel's own size and shape | The app on this phone offers the service's even caps and this panel's resolutions; on stone the lists as before |
| **6.8 What was parked, on this phone** | 4.10's game round (each game's numbers with the overlay) with stage 3's leftovers for it, stage 5's 5.4 (other losses) and the rest of 5.5 (more than one finger, touch messages), stage 4's and stage 5's exit runs. Reviewed 2026-12-01 item by item (below): what stage 6 already did is marked there. Done: the old runtimes (two kept per base, about 8 GB freed); Steam's Linux runtimes kept for the general roadmap's new stage 7. Left: runtime updates from the app, the sampler's own cost (with 6.6's run), the round's remaining games and items, stage 4's exit run (touch: done, the maintainer) | Each left item done, or given a reason it stays, as in [stage4.10-game-round.md](stage4.10-game-round.md) and [stage5-roadmap.md](stage5-roadmap.md); stage 4's exit run by the maintainer on this phone |
| **6.9 Thermal balance per game** | F13, the maintainer's idea (2026-11-28): one "performance" choice per game in its settings page, with a default per game from its measurements. Replanned 2026-11-30 after Stray's and Tales of Arise's runs (below, and [stage6.9-thermal-levels.md](stage6.9-thermal-levels.md)): at a skin limit the phone can spend a fixed power, and the five levels only decide who loses it, landing by accident of step counts on mixes like the X4 at 3.3 GHz with the A720s at 499 MHz. So the mix is chosen instead: (1) a frame cap first, since a lower cap needs less of everything and lasts longer before throttling; (2) a clock profile per game, the ceilings of the X4, the A720s and the GPU set when the game starts (for example the X4 2.5 GHz, cpu2-4 2.0 GHz, the GPU 500 MHz), so the phone settles there instead of throttling into a worse mix, as the Steam Deck's power and GPU clock limits do; the thermal levels stay underneath as the safety net; (3) the boost sized with the cap, since a floor of 1024 keeps each core at its ceiling even when a cap leaves it idle half the time. UTDeck's part: `game-run.sh` asks for the cap, the level and the profile and logs them; a power reading (the phone's whole draw, on the charger too); the app's setting. The port's part (its P1): the clock profile in `Hold`, the skin stages at 62/66 °C with a guard on the battery's temperature | Stray and Tales of Arise, then Ys IX, over 10 minutes at their best level: with a frame cap, with the boost at 1024 and smaller, then with a clock profile; frame rate, hitches, temperatures (the battery's too) and the phone's power; each game's default the cap, level and profile that measure best; no ceiling, floor or set point outside the vendor's values |

Later, once the port has its parts: the port's `Performance1` interface (its list, item P1) called by
`game-run.sh` when a game is in front, as the cap is now; and the NPU upscaler's game side (OptiScaler,
an upscaler on the GPU first; the port's item 22) after 6.3.

## Order and why

Changed 2026-11-28 (the maintainer's question): the substages that change *what* runs come before the
one that tunes *how* it runs, because the placement and the size of the boost are judged against the
threads and clocks a game finally has. DXVK 3 and a newer Mesa change which threads are busy (in
Stray, DXVK's command thread was the one on an A520); fsync takes load off wineserver; the translator
sets how heavy a 32-bit game's threads are; and the port's P1 (the vendor's caps lifted, the fast
cores no longer parked) changes every clock. Placement tuned first would have to be done again after
each of them.

1. **6.1** first: every other substage is judged by numbers, and this phone's temperatures are
   invisible to UTDeck today.
2. **6.2** early: it changes the mechanism (a group floor instead of per-thread calls, Steam in its own
   group), not the behaviour (the same floor for every thread), so the baseline holds; it is also what
   6.6 builds on.
3. **6.3, 6.4, 6.5**, one at a time, each against the state before it: the GPU driver, then
   synchronization, then the translator (6.3 first because it moves the most CPU work between threads).
4. **The port's P1** (done 2026-11-30), then **6.9**: `game-run.sh` holding `Performance1` first (6.9
   needs it for its levels, 6.6 for the lifted caps), then each game's level measured. Changed
   2026-11-30 (the maintainer): in every run since 6.3 the thermal rules, not UTDeck's code, set the
   frame rate from minute 2 or 3 (at level 1 a GPU-bound game ends at 231 MHz), so which part gives way
   is the bigger lever, and 6.6's 10-minute runs would mostly measure level 1's throttling. fsync and
   NTSync (6.4) before it, because wineserver on a throttled core is one of the likely causes of hitches.
   Replanned the same day, after Stray's and Tales of Arise's levels, in this order:
   1. **A power reading** (UTDeck, read-only): the phone's whole draw from the USB input and the
      battery, each run's power beside its frame rate, so settings can be compared in minutes and
      without waiting for the heat.
   2. **Frame caps and the boost** (UTDeck, no port change): Stray at 30 fps (60 Hz) at level 4 and Tales
      of Arise at 45 fps (90 Hz) at level 2, each with the boost at 1024 and smaller (512, 0).
   3. **The port** (giuliac-ut, the maintainer): the skin stages at 62/66 °C with a guard on the
      battery's temperature, and a clock profile in `Hold` (the ceilings through the kernel's user
      limits, as the bridge already writes them).
   4. **Clock profiles** (UTDeck): `game-run.sh` asks for a game's profile; Stray and Tales of Arise
      measured with a profile and their cap; then Ys IX.
   5. **The app's setting**: the frame cap, the level and the profile shown as one choice per game,
      each game's measured default.
   The boost's size with a cap moves here from 6.6's step 3; 6.6 keeps the placement.
5. **6.6** last of the CPU work, at each game's level from 6.9, its three steps in order from the
   smallest change to the largest (the helpers move, the game moves, the floor changes, sized per
   level), each with a cool-phone run (the port's swap-to-commit latency) and a 10-minute run with
   throttling on (the floor changes the heat most).
6. **6.7** any time (app choices only, nothing changes in a running game); **6.8** last.
   Reviewed 2026-12-01 (below): of 6.6 only step 1 is left, and its measuring run also gives 6.8's
   sampler cost, so the two are done together.

## Rules for this stage

- **Measured before and after** (stage 5's rule): a change that does not measure better on this phone
  comes out again, and a change made for this phone must not change stone or the Nothing Phone (1)
  (each checked there, or gated by the device profile).
- **Never by phone name**: UTDeck reads capacities, GPU families, CPU features and the services a
  phone offers (`DisplayTiming1`, `Boost1`, later `Performance1`), as item 17's design does.
- **Hardware safety** (CLAUDE.md): `uclamp_min` and affinity only choose among the vendor's own clocks
  and cores; no clock, cap, voltage or thermal limit is set by UTDeck. Lifting the vendor's caps is the
  port's, with the maintainer's OK.
- Steam's rules from stage 3 apply to everything measured in Steam's processes.

## Answers from the maintainer (2026-11-28)

1. 6.2: on every phone, as long as nothing crashes.
2. 6.6: Steam and UTDeck's helpers on the smallest cores during a game: yes.
3. 6.3: on an Adreno 7xx phone DXVK 3.2 is the default and 2.7.1 an optional download (the fallback).
4. The order changed so that the placement comes after everything that changes what a game runs (above).
5. A thermal balance setting with 5 levels, per game (6.9); the X4 was kept last because of
   microstutters, so hitches are counted from 6.1 on (F14), and every level is judged on them as well
   as on the frame rate. The baseline's rough count does not show fewer hitches while the X4 holds its
   top clock than before throttling, so whether lowering the X4 brings them back is measured, not
   assumed.

## Answers from the maintainer (2026-11-30)

1. 6.9 before 6.6 (above).
2. The port's 55 and 62 °C stay: with them the phone already runs hotter than the same phone running any
   game on Android, so there is no room to raise them.
3. "Charging" in the measurements is the phone on a PC's USB 3 port (5 V, 0.9 A at most), no fast
   charging: a small extra heat, the same in every run.

## Answers from the maintainer (2026-11-30, after Stray's and Tales of Arise's levels)

1. Only the device's safety limits the temperatures, not the hand: the phone is held in a controller.
   So the port may raise its skin stages to 62/66 °C; `skin-msm-therm` reads hotter than the phone's
   surface (horae's surface estimate is about 11 °C below it). What stays: the vendor's values. Read
   from the device tree the same day: the battery's charging thresholds -10, 0, 5, 12, 16, 35, 45 and
   53 °C (above 53 °C the vendor's charger most likely stops charging; to be confirmed in the port),
   power off at 72 °C (77 °C emergency); the CPUs' own limits at 90 °C, the GPU's at 95 °C. In today's
   runs the battery reached 46-47 °C, so a higher skin stage needs a guard on the battery.
2. The CPU/GPU balance is understood well enough; the next lever is choosing the mix (a big core and
   three medium cores at reasonable clocks, the GPU at a reasonable clock) instead of letting the
   thermal rules throttle into one, and frame caps matter most (Stray locked at 30 fps would last much
   longer before throttling than at its first 42). The plan above.
3. Correction to answer 3 above (read on the phone the same day): the PC's port gives the phone 500 mA
   (`input_current_limit`), and during the games the battery was discharging about 850 mA: the phone
   runs mostly on its battery, and the charger adds little heat.

## Answers from the maintainer (2026-11-30, after Stray's profile run)

1. The recipe (the biggest core and three middle cores at a middle clock, the GPU at a middle clock) fits
   Stray at 30 fps; the plan changes accordingly (the list in
   [stage6.9-thermal-levels.md](stage6.9-thermal-levels.md), plan): the level leaves the game's choice
   (cap and profile remain, the level fixed underneath), a shipped profile is described by role and share
   of each device's table instead of one phone's kHz, the boost is off with a profile (6.6's step 3 mostly
   drops out), 6.6's step 2 may matter more (the A520s capped low), and the app gets per-game defaults.
2. Stray's profile stays in its settings on the phone but is not a default yet: first a run without it
   (the GPU's `AHB bus error`, seen only in the profile runs so far), then the GPU one step higher at the
   usual spot, then Tales of Arise and Ys IX with the recipe.

## 6.6 and 6.8 reviewed (2026-12-01)

Both read again after 6.9, against what 6.2-6.9 found on the OnePlus Ace 5. What stage 6 already did is
said with where; what is left is marked **to do**. The drop and the order agreed by the maintainer the same day.

### 6.6 Placement and the size of the boost

| Step | State | Why |
| --- | --- | --- |
| (3) the floor sized to the clusters | **settled by 6.9, nothing left** | Under a clock profile the boost is off (6.9's step 5). Without a profile it does not decide the power either: Stray at 30 fps ran at the same full clocks and 10 W with the boost at 1024 and off (the governor spends the power, not the floor), and once throttled 512 and 1024 gave the same frame rate (22.9 and 23.4 fps). Games without a recommendation keep `defaults.env`'s 1024 (the maintainer's choice, 2026-11-30) |
| (2) the game off the small cores | **dropped** (the maintainer, 2026-12-01) | It was raised because the recipe caps the A520s at 672 MHz. Measured with `thread-load.py` under the recipe: in play, the game's threads spent 2-5 % of one core on the A520s in Stray (out of about 282 %), 2 % in Tales of Arise and 4 % in Ys IX; only Stray's shader loading used them (28 % in its first 10 s). The scheduler already keeps the game off them, so pinning gains nothing measurable and would leave a loading game fewer cores. Reopened if `thread-load.py` shows a game's busy thread there |
| (1) Steam and UTDeck's helpers on the small cores | **done 2026-12-01** (below): the waste cut first (the app, the sampler), then hidden Steam on the smallest cores during a game, in `game-run.sh` | Not measured on this phone: what hidden Steam, the app and `game-run.sh`'s helpers (the sampler, the pause and keep-awake watchers, the memory step) take while a game runs. Since 6.2 they share the CPU with the game's scope as groups. Under the recipe the A520s run at most 672 MHz and already carry the display path (Lomiri, Mir, the composer, PulseAudio), so more work there can cost frames or sound instead of saving them. One run: each group's CPU time (`cpu.stat` of the game's scope, Steam's unit, the app) over 10 minutes of Stray; if the others take more than a few percent of a core, they are tried on the A520s with the frame times and `thread-load.py --audio` watched; if not, step 1 is dropped too |

Step 1's measuring run (2026-12-01, 09:48-10:00, `group-cpu.py 60`): Stray at the usual spot with its
recommendation (30 fps, `auto`, level 4), the Full overlay, 12.4 minutes: 29.9 fps on average, 1.2 hitches
a minute. The average of the 11 minutes after the first, in % of one core:

| Group | % of a core | Its threads' clusters |
| --- | --- | --- |
| Stray (Wine) | 259 | A720s about 55 %, the X4 about 33 %, cpu5-6 about 12 %, the A520s 1-2 % |
| PulseAudio | 21 | the A520s about 90 % |
| Lomiri | 15 | the A720s mostly |
| `lightdm.service` (the system compositor under Lomiri) | about 10 | |
| UTDeck's app | 8.0 | the A720s about 60 %, the rest cpu5-6 and the X4 |
| hidden Steam | 6.7 | the A720s about 70 %, cpu5-6 about 20 %, the X4 about 10 % |
| `game-run.sh`'s helpers | 2.8 | the sampler 2.0-2.2 (its `ps` reads every process every 2 s), `utdeck-pause.py` 0.7, the rest under 0.05 |
| Steam's X screen | 0.1 | |
| outside every group (kernel threads, interrupts) | 75 | |

So Steam, the app and the helpers take about 17.5 % of a core together, nearly all on the A720s and the
X4, about 7 % of what the game uses: more than "a few percent", so step 1 goes on. Two of them look like
waste rather than work: the app took 1.1 % with no game (20 s read right after) and 8 % during the game,
while its window is hidden (its controller poll is bound to an active window, so not that; which thread
it is needs a look during a game); and the sampler costs twice what it did in the test without a game.
Hidden Steam took 4.7 % with no game, mostly its main process and one `steamwebhelper`. Next, in this
order: (a) the app's 8 % found and cut; (b) the sampler without `ps` (only the game's own processes'
memory); (c) then hidden Steam and its screen kept on the A520s during a game, one run with the frame
times and `thread-load.py --audio` (PulseAudio already runs there).

Step 1's second run (2026-12-01, 10:28-10:37, app 0.3.71 and the sampler without `ps`): hidden Steam and
its X screen moved by hand onto the A520s (`taskset -a -p 03` on every process of `utdeck-steam.service`
and `utdeck-xvfb.service` but the game's launch chain, `sh`, `pw-audio-namespace` and `reaper`; their own
masks restored after: `ff`, and `7c` for Steam's web helpers, which Steam sets itself), Stray at the usual
spot, 8.2 minutes, `group-cpu.py` and `thread-load.py --audio`. Against the first run (minutes after the
first, in % of one core):

| | Steam on its own cores (09:48) | Steam on the A520s (10:28) |
| --- | --- | --- |
| UTDeck's app | 8.0 | 1.0 (0.3.71) |
| `game-run.sh`'s helpers | 2.8 (the sampler 2.0-2.2) | 1.2 (the sampler 0.3-0.4, `utdeck-pause.py` 0.7-0.8) |
| hidden Steam | 6.7, the A720s and the X4 | 17.5, 99 % on the A520s |
| PulseAudio | 21.0, 93 % on the A520s | 21.4, 84 % on the A520s |
| Lomiri | 15.0, no A520 | 14.6, no A520 |
| frame rate, hitches | 29.9 fps; 13 hitches in minute 1 (loading), 2 later | 29.9 fps; 16 in minute 1, none later |
| the phone's power after minute 1 | 6.46 W | 6.32 W (with the app's and the sampler's fixes) |

The sound: the game's main stream held 35 ms of buffer on average (as with `PULSE_LATENCY_MSEC=60`
before), two short low readings on a second stream, no gaps heard (the maintainer). So the big cores
lost about 15 % of a core of other work (17.5 to about 2.2: the app, the sampler and Steam) at no cost to
the frames or the sound; Steam's 6.7 % became 17.5 % of a slow core, as expected at the A520s' clocks.
The power change is too small to give to Steam alone.

### 6.8 What was parked

From 4.10 (the game round) and stage 4:
- Each game's numbers with the overlay: done on this phone for Stray, Tales of Arise, Ys IX, Need for
  Speed Most Wanted and Celeste (6.1's baseline, 6.9) and Goat Simulator (6.4, 6.5). Aperture Desk Job:
  installed here as its Linux build, kept for the new stage 7 (above, Steam's downloads), so its
  Windows build's Direct3D 11 lock-up from stage 3.9 is not checked in this round. Ys: Memories
  of Celceta, ATRI, Plants vs. Zombies: Replanted and Stardew Valley are not installed here (Celceta and
  ATRI ran on stone in 6.4); whether to add them is the maintainer's choice.
- A keyboard and a mouse in each game: done in 4.10 with UTDeck's test programs (its item 2).
- **Parked: stage 4's exit run** by the maintainer, on this phone: from a fresh install (4.9's uninstall
  first), add a game, start it, play with a gamepad, quit back to the library. Parked 2026-12-01 (the
  maintainer): it takes a long session, and the first alpha release comes first (end of Thursday,
  2026-12-03); stage 7 starts meanwhile.

From stage 3's leftovers for a game round ([stage3-roadmap.md](stage3-roadmap.md)):
- Box64 or FEX for 32-bit games: done (6.5, FEX the default).
- Measured again with the boost, battery drain and 30-minute runs: done by 6.9 (the power reading, runs
  of 21-33 minutes).
- Fill on Proton's base: done (4.10, (B)).
- Stray on Direct3D 12: parked in 6.3 (Turnip's UBWC spots).
- The Ys IX crash: parked 2026-12-01 ([lessons-learned.md](../lessons-learned.md): Galaxy's network
  thread after `GetQueuedCompletionStatus`; the next tests written there).
- Lomiri's crashes: the flashing fixed in the ports (S1); other crashes watched (a core dump armed on stone).
- **To do, in the round**: DirectShow's window renderer (K10, needs a game with movies), and
  `-force-d3d12` for Unity games (needs a second Unity game).
- **Shader stutter in new areas (K8, from stage 3.4 item 9): not an item on this phone (2026-12-01),
  watched instead.** Stage 3.4 saw stalls of 150-700 ms in Celceta's new areas on stone, with Mesa's
  shader cache at 32 MB and DXVK's own state cache. Since then (read from this phone, no new run):
  - DXVK uses the graphics pipeline library (`graphicsPipelineLibrary : 1` in the game's log): the
    shaders are built while a game loads, and a missing whole pipeline is linked from the parts at
    once, instead of stopping a frame to compile it.
  - Steam gives each game its own Mesa shader cache that persists across starts
    (`steamapps/shadercache/<appid>/mesa_shader_cache_sf`: Stray 38 MB, Tales of Arise 16 MB, Need
    for Speed 13 MB, 150 MB for all), far under Mesa's limit, so nothing is thrown out.
  - The frame logs of the runs since 11-30 show no pattern of shader stalls: the hitches (a frame over
    twice the median) run 1-7 a minute also in runs at the same, long-cached place (Stray's usual
    spot, warm cache: 0.9-6 a minute, its 0.1 % longest frames 55-200 ms), so most of them are not
    first-time shaders. The longest frames (650-1200 ms) fall in the first minute (loading, the first
    scene) or at the quit (checked in a Stray, a Tales of Arise and a Ys IX run); in play
    a few of 200-500 ms remain early on (Stray: three of about 230 ms at 81-85 s), which could still be
    first-time shaders and are what the test below would show.
  NTSync has no bearing on this (it changes Wine's waits, not shader building). Steam's own shader
  pre-caching (fossilize) stays off: there are no prebuilt caches for this GPU, and replaying them
  would cost CPU in the background. If the maintainer notices a stall in a new area, the test is then
  cheap: the same walk with that game's cache folder moved aside, then again with it warm, comparing
  the worst frames and the DXVK shader threads' CPU.
- **Lomiri's fullscreen state upright on Proton's base (2026-12-01): no longer a case for UTDeck's games.**
  Need for Speed: Most Wanted switched to Proton 11 in its settings, started from UTDeck with the phone
  upright: the menu came up landscape, fullscreen, no top bar, no wallpaper, the 16:9 picture fitted with
  black bars at the screen's short ends (fill, Proton's 0022), screenshot taken. The window never goes
  portrait: UTDeck's app is landscape-only (`X-Lomiri-Supported-Orientations=landscape` in its desktop
  file, so Lomiri turns everything to one landscape direction, the phone's top to the right) and Wine
  0020 keeps its windows landscape; and 0017/0018, ported to Proton's base in stage 4.1, ask for the
  fullscreen state again if Lomiri takes it away. Stage 3.3's dropped state only concerns programs
  started outside UTDeck, which follow the phone into portrait. Noted for later, not a fault: the app
  allows one landscape direction only (`landscape`); allowing the other one too
  (`invertedlandscape`) would let a player hold the phone either way round, to check with the
  rotation patch (0003) when it is taken up.
- **The long pause (2026-12-01): passed.** Tales of Arise (the default base, Wine 11.16, defaults, 45 fps limit), locked
  and unplugged at 11:20:36, unlocked at 12:46:04 (85 minutes). The maintainer: everything came back
  (picture, sound, controller). From the game's log, the sampler and Steam's logs (the extra watchers were
  lost at the unplug, see [lessons-learned.md](../lessons-learned.md)):
  - The pause helper froze the game at the lock and woke it at the unlock, nothing in between. The game's
    memory stayed in RAM the whole time (2287 MB, nothing pushed to swap).
  - The whole phone while locked and awake: 3-5 % of all CPUs (about a third of one core), the GPU idle.
    Power 0.3-0.45 W while awake; about 0.33 Wh in all for the awake part, so roughly 1.5 % of the
    6415 mAh battery for the 85 minutes (the asleep part is not measured, but small).
  - **The phone stayed awake for the first 10 minutes** and began to suspend only at 11:30:34, one second
    after the PS4 controller turned itself off (Steam: "Controller 0 disconnected" at 11:30:33). A
    Bluetooth controller that is on keeps sending reports, and each one keeps the phone up. After that it
    slept about half the time (1019 suspends: 2544 s asleep of 5128 s), woken mostly by the battery's fuel
    gauge (`gauge`, 935 wakeups; Wi-Fi 276, the modem's links `qrtr` and `IPA` about 300): the vendor
    kernel's, not ours.
  - Steam's view: nothing about the game. No exit, no timeout; the connection log has one routine line,
    and the controller came back at 12:46:01 with the game's own layout.
  - **After the unlock, 34 s stuck (known, clears by itself).** The maintainer: the picture was there but
    still; fill did not cover the screen (the wallpaper and blank areas at the bottom and on the right, as
    if the window were shown at its own size); MangoHud showed an unusually large frame time (the frame
    across the freeze, 2583 s long, so expected); the controller (turned on again by hand) and everything
    else got no answer; then everything became normal. The logs: the swapchain was recreated
    (`VK_SUBOPTIMAL_KHR`, the game's size 1576x720 unchanged); about 24 frames were presented right after
    the wake, then 2 in 33 s, then a steady 45 fps from 12:46:38; in between about 3 cores busy and the GPU
    idle; the keep-awake helper saw the focus flip four times in the first 8 s.
  - **Two short locks to compare (13:04-13:14, a new start of the game, on the cable so the phone stayed
    awake, a per-thread view running).** 3 minutes locked: about 0.5 s still after the unlock (18 frames in
    the first second, then 45 fps). 6.3 minutes locked: about 1.1 s (3 frames in 1.2 s, then 45 fps). The
    maintainer: both froze for about a second, then normal. The threads at the wake: the game's main thread
    and render thread start at once (33-80 % of a core in the first 2 s), nothing busy for long. So the
    still time grows with the time locked (about 0.3 % of it here); after 85 minutes, with the phone
    suspending about 1000 times in between, it reached 33 s, more than that share would give. The game
    recovers by itself every time, so it is noted as known behaviour, not fixed: a pocket hour costs up to
    half a minute of a still picture after the unlock. To look at again if a game does not recover.
  - While locked, the game's scope used about 3.4 % of one core in all: Wine's device service
    (`winedevice.exe`, the drivers' host, kept running by the pause helper as Wine's services are) 2.8 %,
    Wine's server 0.3 %, the sampler 0.2 %. Small; a lead for later (what the device service polls while
    the game is frozen).
  - The controller: Steam's log has "Controller device closed after hid_read failure", no power-off
    request of its own, so the PS4 controller turns itself off when idle (about 10 minutes). The cost is
    bounded (about 0.07 Wh of a fully awake phone), so no fix. The fuel gauge's wakeups are the vendor
    kernel's.
- Goat Simulator's level load: not an issue any more (the maintainer, 2026-12-01): it starts and plays, on
  stone too, with FEX for its 32-bit code (6.5's default).
- Movies (2026-12-01): Tales of Arise's opening movie plays fine (the maintainer), and the game uses no
  DirectShow: `Tales of Arise.exe` imports neither DirectShow (`quartz.dll`, named nowhere in it) nor
  Media Foundation; it carries CRI Mana (CRIWARE's Sofdec 2 player, with its own decoding thread,
  `CriManaDecodeThread`) for its 78 `.usm` movies, and Unreal's Media Foundation player (`WmfMedia`, which
  loads `mfplat.dll` only when used). Read during the opening movie (the game running, read-only): Wine's
  Media Foundation was loaded (`mf.dll`, `mfplat.dll`, `mfplay.dll`, `mfreadwrite.dll`) but no video decoder
  of Wine's (no GStreamer or FFmpeg backend, and the runtime is built without FFmpeg), so it decoded
  nothing; the busiest thread was an unnamed one at 39 % of a core (the main thread 28 %, the render thread
  23 %), while Unreal's media threads carry names (`FMediaTicker`, `FImgMediaScheduler`). Most likely CRI
  Mana decoding in the game's own code, in a thread whose name Wine does not pass on. So the movie needs
  nothing of Wine's media code. A game that plays its movies through DirectShow is still to be found for
  K10, and one through Media Foundation would need a decoder backend in the runtime (to check when one
  turns up).
- **Later, with wiliwili** (the maintainer): whether its video uses the phone's hardware decoders (H.264,
  H.265, AV1) or decodes on the CPU, in each of its builds (stage 7 of the general roadmap runs all four).
  Read from what it loads and from the CPU time of its decoding threads while a video plays.
- Smaller prefixes (K5) and Steam's install script at every start (K4): still parked (Wine changes first).

From 5.4 (other losses, [stage5-roadmap.md](stage5-roadmap.md)):
- Steam's `/dev/shm` leftovers: done (`steam-run.sh` clears them when Steam is not running).
- Old runtimes: done 2026-12-01. The Ace 5 held 11 runtime folders, about 13 GB (six of the default base
  at 1.3 GB, five of Proton's at 1.1 GB), since every install kept every older version. Now each install
  (`get-runtime.sh`, and `runtime-push.sh` for the default base) keeps two per base, the one in use and the
  one it replaced, and `get-runtime.sh prune` does the same on a phone that already has more; a version a
  running program still uses stays until the next time. Tested on the PC (a stand-in folder: the keep
  rule, a busy version, an install), then pushed and run on the Ace 5 (the maintainer's OK): 7 removed,
  about 8 GB freed (82 to 90 GB free); kept the default base's 20261129.8 (in use) and .7, Proton's
  20261129.2 (in use) and 20261129. The app's setup gets the new script with its next build
  (`home-files.sh` carries it).
- **Runtime updates from the app: done (2026-12-01, app 0.3.72).** The maintainer's choice: new runtimes
  reach phones with app updates (a new click carries a new `runtimes.list`), so a runtime always comes
  with the scripts it was tested with; the app does not look on GitHub by itself. Settings has a **Wine**
  section: each base on the phone with its version (where `wine/runtime` or `wine/runtime-proton`
  points), and **Update** when the list names a newer one (`GameSettings::runtimes()`: the versions'
  numbers compared in order, so a hand-built runtime newer than the list's, as on the Ace 5, is not
  offered an older one). The button runs `get-runtime.sh KIND`, as the Proton download already did
  (one download at a time, shared with it): download, checksum, install, then the keep-one-older prune.
  The game settings page shows a download's result only when it is Proton's.
  Tested on the Ace 5 (the maintainer's OK, no game running): runtime `11.16-20261201` (20261129.8 with
  MangoHud patch 0006 built in, only the overlay part rebuilt, `PARTS=overlay`, 232 MB, SHA-256
  `487e762e...403371ff`) served from the phone itself (`python3 -m http.server` on 127.0.0.1, under the
  user's systemd) and named by a test line in the phone's copy of the list, added after the app's
  start-up file refresh. The page offered "update available: 11.16-20261201"; one tap: downloaded at
  14:23:17, installed by 14:23:30; "The default Wine base is now 11.16-20261201." (screenshot);
  `wine/runtime` points at it, 20261129.8 kept for going back, 20261129.7 removed, the download folder
  emptied, Proton's base untouched and offered nothing. Test file, server and test line removed
  afterwards (the list back as the click's). Games use it from their next start (`utdeck-compat`
  updates a prefix to a new runtime then). Released the same day (the maintainer's OK) as the
  pre-release [`runtime-11.16-20261201`](https://github.com/alpha-liu-01/UTDeck/releases/tag/runtime-11.16-20261201),
  tagged on commit 548441c; `runtimes.list`'s `default` line points at it, so the next click offers it
  to phones with an older default runtime. Its notes list everything new against the last release,
  `11.16-20261128` (the 20261129 builds were never published): Wine 0028-0032, Mesa 26.3.1 with its
  patches 0000 and 0007, DXVK 3.2 beside 2.7.1, Box64's patch 0002, MangoHud 0005 and 0006. Proton's
  base followed (the maintainer: "release the latest runtime"): `proton11.0-20261201` is the Ace 5's
  `proton11.0-20261129.2` with Box64 rebuilt for its patch 0002 (`PARTS=box64`; that patch had come
  after the build), released as the pre-release
  [`runtime-proton11.0-20261201`](https://github.com/alpha-liu-01/UTDeck/releases/tag/runtime-proton11.0-20261201)
  on the same commit, and `runtimes.list`'s `proton` line points at it. New against the last published
  `proton11.0-20261124`: Wine 0022-0028 (the screen fill, opaque pictures, the controller patches,
  frame times), DXVK 3.2, Box64's 0002. Its Wine was configured before the build image had NTSync's
  header, but Proton's Wine carries its own: its runs log "ntsync: up and running." Not yet run on
  stone or the Nothing Phone (1).
- Steam's downloads UTDeck does not use: looked at 2026-12-01 and **kept** (the maintainer). Steam Linux
  Runtime 1.0 (223 MB), 2.0 (677 MB) and Steam's FEX tool (25 MB) came on 2026-11-28 for Aperture Desk
  Job, which Steam installed as its Linux build (`linuxsteamrt64`; Steam's compatibility log: "AppID
  1902490 depends on AppID 1070560 - installing", the other two at its first start). That build ended
  within 2 s at each of its three starts, and the game is not mapped to UTDeck's tool (Goat Simulator
  and Celeste are). The maintainer: no change, Linux x86-64, Windows ARM64 and Linux ARM64 games come
  next as stage 7 of [feasibility-and-roadmap.md](feasibility-and-roadmap.md), and Aperture Desk Job's
  Linux build is its first test. The Steamworks Common Redistributables (371 MB, DirectX and Visual
  C++ installers for Windows games) stay in any case.
- **To do: the sampler's own cost**: since 5.1 one awk process that starts three small processes every
  2 s (`sleep`, `date`, and `ps`, which reads every process). Measured in 6.6's run (2026-12-01): 2.0-2.2 %
  of a core during Stray, on the A720s and the X4; the fix is in 6.6's list above, (b).
- Debug leftovers: the game's Wine log level stays `err+all,fixme-all` (stage 3: no measurable cost).
  **Our patches' own log lines: checked 2026-12-01, nothing to remove.** Every print our patches add
  (Wine on both bases, Mesa, MangoHud, Box64, DXVK) was listed from the patch files: Mesa's, Box64's and
  DXVK's add none; Wine's are `ERR`s on a failure only (a viewport or fill buffer not created, the
  scaler not set up), `WARN`s (hidden at this log level), and three one-time lines ("ntsync: up and
  running." or the server's choice, MangoHud's battery and grid lines); the frame statistics (0007,
  one line a second) and every frame's time (0031: one number kept in memory per frame, one write a
  second) go to their own files, which the run's summary and the app's last-run view read. In the logs:
  Tales of Arise's 13-minute run is 762 lines (37 KB), Need for Speed's 3,387 (152 KB), the largest on
  the phone 258 KB; what fills them is DXVK's description of the GPU at each Direct3D device the game
  creates (Need for Speed creates 13) and upstream Wine's notes on optional Wayland features Lomiri
  lacks (five per Wine process), all at the start; nothing grows with playing time.
  Found on the way: nothing ever clears old runs. The phone's `wine/games` holds 1,099 files, 27 MB
  after two weeks of testing (324 logs and as many sensor files, frames and frame-time files, and three
  small leftovers of each run: its overlay settings `.overlay.conf`, the focus file `.focus` and Wine's
  `.focus.closed`). A run's name has the time of day but not the date (`<game>-HHMMSS`), so a game
  started at the same second on another day would write into the old run's files. **Fixed the same day** (the maintainer's OK, `game-run.sh`
  pushed to the Ace 5 with no game running): each game keeps its newest 20 runs, this one included
  (`UTDECK_KEEP_RUNS`), the older ones' files removed as a game starts; only names of the run shape
  count (`LABEL-HHMMSS` or `LABEL-YYYYMMDD-HHMMSS`), so a game whose label begins the same (`own-foo` and
  `own-foo-bar`) is left alone; new runs carry the date (`steam-740130-20261201-130153`); and the focus
  file, its `.closed` note and the overlay's settings go when the game ends. Tested on the phone's
  `mawk` in a stand-in folder (34 runs of one game, 5 of a game with a longer label beginning the same,
  one unrelated file): 19 newest kept, 9 removed with all their files, the rest untouched. The app's
  last-run view (newest `<label>-*.log` by time), `frametimes.py`, `measure.sh` and
  `lifecycle-watch.sh` read runs by time or by path, so the new names need nothing more. The click
  carries the new script with its next build.
- Defaults checked game by game: 6.9's recommendations do it for three games; the rest with the round.
- **FEX's Linux-side library and its statistics: done (2026-12-01).** FEX's small helper
  (`libarm64ecfex.so`, `libwow64fex.so`, 207 lines in FEX's `Source/Windows/UnixLib`) gives FEX's DLLs
  the Linux calls Windows has no word for: the statistics file for the overlay (`/dev/shm/fex-<pid>-stats`,
  with `FEX_PROFILESTATS=1`), huge-page advice (asked for on its code buffers and allocator, refused on
  its sparse lookup cache and call-return stacks), names for its memory areas, file mapping (the code
  cache, off), the Linux pid, and two switches our kernels lack (hardware x86 memory ordering, unaligned
  atomics). Both bases load it (ours by name, Proton 11 through the DLL's own unix library). Built in
  the cross container for both kinds (67 KB each, needs only the C and C++ libraries); our MangoHud
  already had FEX support (`-Dwith_fex=true`, the statistics format 2 as this FEX writes).
  Measured on the Ace 5, Stray at the usual spot, 30 fps cap, minutes 2.5-5, the maintainer's OK for
  each step:

  | run | library | statistics | fps | 1 % from | hitches a minute | power | CPU | skin | huge pages |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | A | no | no | 29.8 | 36.9 ms | 3.0 | 6.19 W | 53.2 % | 46.2 °C | 0 MB |
  | B | yes | no | 29.7 | 37.0 ms | 4.9 | 6.27 W | 52.2 % | 49.1 °C | 4-14 MB |
  | C | yes | yes | 29.6 | 38.1 ms | 3.9 | 6.38 W | 53.8 % | 50.8 °C | 22 MB |

  No measurable cost: the power climbs with the skin temperature (three runs in a row), the rest is
  within Stray's run-to-run spread. The huge-page advice barely acts here: the kernel has huge pages
  `always` but its `defrag` `never` (it never makes room for one; since boot 30,786 requests fell back
  to normal pages against 23,720 served), so Stray had none without the library and 14-22 MB with it.
  With the library, the game's memory map names FEX's areas (`FEXAllocator`, `FEXMem_Lookup`,
  `FEXMem_CallRetStacks` ...). Run D showed the statistics on the overlay (screenshot): FEX's version
  (`FEX-4f9c1f1e-utdeck`), the code type (`arm64ec`), unaligned accesses fixed up (SIGBUS, 0-4 a
  second), self-modifying code and software x87 (0), the JIT's load and its busiest threads (flat at a
  known spot), in MangoHud's small font: a diagnostic. Two faults found on the way and fixed:
  - MangoHud's bare `fex_stats` line shows nothing: a line without a value gets "1", which MangoHud
    reads as the list of FEX lines to show, knows none, and turns them all off; the lines are named
    (`fex_stats=status+apptype+hotthreads+jitload+sigbus+smc+softfloat`).
  - The statistics files stayed in `/dev/shm` (RAM) after the game: FEX removes its file when a process
    exits normally, and `game-run.sh` ends Wine with `wineserver -k`; six were left after runs C and D.
    `game-run.sh` now removes the files of processes that are gone, at a run's start and end.
  The maintainer's decision: the library goes into both runtimes from the next build
  (`build-runtime.sh`, next to FEX's DLLs; on the Ace 5 already in `11.16-20261201`); the statistics
  stay off and a game's advanced lines turn them on with `UTDECK_FEX_STATS=1` (`game-run.sh` sets
  `FEX_PROFILESTATS=1` and the overlay's lines, and logs it); `UTDECK_OVERLAY_EXTRA` adds any other
  MangoHud option for one game. `game-run.sh` pushed to the Ace 5; Stray's settings back as they were.

From 5.5 (touch in games):
- Done: the maintainer (2026-12-01) found touch working since the keyboard and mouse work (4.10's item 2,
  Wine patches 0025-0027); nothing left here.

From stage 5's exit run: met on this phone by stage 6's runs (Steam's memory given back in 6.2, the
frame limit and the overlay from the app); its stone part goes with the stone checks.

Not 6.8's, but left by stage 6 on stone, for one session with that phone: 6.2's check and a CPU-bound
game with the floor, 6.7's lists, the sound with `PULSE_LATENCY_MSEC=60` (after its runtime push), the
overlay's patch 0006 (stone's battery current is in mA too), hidden Steam on stone's small cores (its six
A55s; `game-run.sh`'s log line "steam cores"), and stage 5's exit run.

The order (agreed by the maintainer, 2026-12-01; touch dropped out, done): (1) the old runtimes and
Steam's unused downloads (space, no risk to the games); (2) 6.6's measuring run with the sampler's cost;
(3) the round's items; (4) stage 4's exit run last, since it starts
from a fresh install.

## Status

- 2026-11-28: planned (this file), from the port's stage 3 notes, UTDeck's code and the phone
  (read-only). The port's items in [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md).
- 2026-11-28: the maintainer's answers (above); substages reordered: the driver, synchronization and
  translator before the placement, which is now 6.6.
- 2026-11-28: F13 and F14 from 6.1's first three games; 6.9 (a thermal balance setting per game) added,
  after 6.6 and the port's P1; hitches counted from 6.1 on.
- 2026-11-28: 6.1's baseline done (five games, Tales of Arise also from a cool start, one table), and
  F14's second part: every frame's time kept (Wine patch 0031, Proton's base 0027, `frametimes.py`).
  Left in 6.1: the sensors on stone.
- 2026-11-29: 6.1 done: the sensors checked on stone (MangoHud patch 0005, the sampler's `-step` zones
  skipped, stone's battery unit handed to its port).
- 2026-11-29: 6.2 started ([stage6.2-game-cgroup.md](stage6.2-game-cgroup.md)): a Steam game in its own scope
  and Steam's memory given back through its group's `memory.reclaim`, checked with Stray; the floor waits for
  the port's P11.
- 2026-11-29: 6.2's floor done (the port's P11) and measured with Stray (the same as the per-thread
  boost); checked on the Nothing Phone (1). Parked by the maintainer: stone's check and a CPU-bound
  game with the floor. 6.3 started.
- 2026-11-29: 6.3: DXVK 3.2 the default on Adreno 7xx (Stray and Tales of Arise at least as good as 2.7.1);
  F6's patch 0002 measured on the Adreno 750 (no measurable cost in Stray) and kept on for every GPU,
  `UTDECK_KGSL_SPLIT=0` only for tests.
- 2026-11-29: 6.3: Mesa 26.3.1 the new base (patches-26.3, Droidian's presenting patch carried over), checked on
  all three phones (Stray about 5-10 % more frames per GPU clock on the Adreno 750); Mesa patch 0007 (the
  KGSL clock) makes Direct3D 12 games start on the Adreno 7xx; Stray's DX12 spots (Turnip's UBWC) parked.
  Left in 6.3: F12.
- 2026-11-29: 6.3: F12 closed in `game-run.sh` (no OpenGL vsync wait under a frame limit: 90 and 120 reached
  exactly in the test, 85 with vsync); its use in the app comes with 6.7's 90 and 120. 6.3's items done.
- 2026-11-29: 6.4 ([stage6.4-synchronization.md](stage6.4-synchronization.md)): fsync on Proton's base took
  NFSMW from 38-39 to 60 fps on a cool phone (wineserver 21-26 % of a core to 1 %); the maintainer chose
  NTSync next. The port's module (P5, upstream v6.18, loaded by hand for now) and runtime `.7` (Hangover's
  base built with `linux/ntsync.h`, Wine patch 0032: `PROTON_NO_NTSYNC`, `UTDECK_NTSYNC=0` per game): the
  same gain as fsync on both bases (NFSMW 60 fps, Tales of Arise from 55 to its 60 cap, Ys IX unchanged,
  held by the GPU), no hang. NTSync on wherever the module is loaded; fsync a proof of concept and
  Proton's fallback; games stay on Hangover's base. Left: the module loaded at every boot (the port,
  once games have run on it for a while).
- 2026-11-29: 6.4: the Ace 5's port loads the NTSync module at every boot; stone's port added it too
  (kernel 5.4): runtime `.7` and the new scripts on stone, requests 25-60 times cheaper, ATRI and Ys:
  Memories of Celceta as before, Goat Simulator from 15.9 to 30.6 fps at 640x480 (the maintainer's
  find: held by wineserver before), no hang. 6.4's items done; NTSync measured, the Nothing Phone (1) only
  if its port adds the module.
- 2026-11-30: 6.5 ([stage6.5-translators.md](stage6.5-translators.md)): both translators on their newest
  releases (FEX-2611.1, Box64 v0.4.4 with upstream's FlagM fix, Box64 patch 0002, runtime `.8`); on the
  Ace 5 FEX as fast or faster in Goat Simulator, NFSMW and Celeste, Box64 hanging two of them (memory
  order); FEX the default for 32-bit code on every phone (the maintainer's choice), Box64 per game.
- 2026-11-30: 6.7 ([stage6.7-display-choices.md](stage6.7-display-choices.md)): the app's frame rate limits
  from the display service's modes (90 and 120 offered on the Ace 5, uneven ones marked; the old list
  without the service) and its resolutions from the panel, as Wine patch 0008 makes them (the old list's
  sizes were no Wine mode on the Ace 5); app 0.3.69, checked on the Ace 5. Left: stone's check.
- 2026-11-30: the port's P1 done (`Performance1`: the vendor's caps lifted while a game holds it, five
  thermal levels), checked from UTDeck (stage6-port-items-for-giuliac-ut.md); one follow-up for the port
  (a level switch on a hot phone resets the throttling for up to a minute). UTDeck's side, `game-run.sh`
  holding it, comes first in 6.6 (in 6.9 since the reorder the same day).
- 2026-11-30: the port's P3 (the GPU governor) done with no change: `mod_percent` works and at the
  vendor's 100 a GPU-bound load already reaches 903 MHz; in Stray the clock was set by the 55 °C rule
  (903 to 231 MHz within a minute at level 1), not by the governor. UTDeck's own 6.3 to 6.5 logs agree
  (where the GPU sat at 231 to 366 MHz, its allowed maximum was the same). So for a GPU-bound game the
  lever is P1's level (4 or 5), which is 6.9's.
- 2026-11-30: 6.9 moved before 6.6 (the maintainer; the order above), the boost's size per level left in
  6.6's step 3. 6.9 started ([stage6.9-thermal-levels.md](stage6.9-thermal-levels.md)): `game-run.sh`
  holds `Performance1` with `UTDECK_THERMAL_LEVEL` (0 or unset the port's default, 1-5 a level, off no
  hold) for as long as the game runs, and logs the level in force.
- 2026-11-30: 6.9's hold checked in Stray at level 4: the level worked, the caps did not stay lifted (the
  port's perf lock dropped after 6-10 s: the perf HAL checks its client's pid inside Android's container,
  where the service's pid does not exist). A second P1 follow-up for the port; 6.9's measurements wait
  for it.
- 2026-11-30: the port fixed the perf lock's client (a keeper process inside the container) and a hot
  level switch (a bridge through the kernel's user limits), image `7c8a38d7...`. 6.9's step 1 done: in
  Stray at level 4 the caps stayed lifted for the whole run (562 samples, once a second;
  `tools/ut-probe/caps-watch.sh`). Step 2's first run, Stray at level 4: the GPU's rule never acted (the
  skin never reached 62 °C), and Stray turned CPU-bound, the X4 at its 2112 MHz floor and the A720s down
  to about 500 MHz: 42 fps in minute 1, 22 by minute 9, with more long frames as the A720s fell.
- 2026-11-30: Stray's levels changed to 1, 4 and 3 (the maintainer). Level 3: every device steps once per
  5 s, but the GPU has 12 steps and the CPUs about 30, so the GPU fell to about 300 MHz in 2 minutes and
  held the game at 18 fps (minutes 5-9; level 4: 23.4), while cpu2-4 stayed at 2.2-2.5 GHz. The game's
  threads (`tools/ut-probe/thread-load.py`): about 2-2.5 cores in all, no thread above two thirds of one.
- 2026-11-30: Stray at level 4 with `UTDECK_BOOST=512`: 22.9 fps (minutes 5-9; the full boost 23.4). Once
  throttled, every CPU cluster sat at its lowest clock or its floor, so the boost had nothing to change,
  and the 55 °C rules had nothing left to cut: the skin settled at 58-59 °C on a phone already warm from
  two runs (battery 41-45 °C). Level 4's steady state is about all the power 55 °C allows.
- 2026-11-30: Stray at level 1 with the hold: 13.8 fps (minutes 5-9), the GPU at its lowest step (231 MHz)
  while the X4 ran at 3.3 GHz, 65-72 % busy. Stray's set done: level 4 23.4 fps, level 3 17.9, level 1
  13.8; level 4 is Stray's level.
- 2026-11-30: Tales of Arise at level 1 with the hold: 47.5 fps (minutes 5-9), held by the CPU: the X4 96 %
  busy at 3.24 GHz, the main thread and RenderThread each about half a core and half of it on A720s at
  499 MHz, the GPU 67-70 % busy at its lowest step. The skin reached 62 °C (the X4's rule) at minute 9.
- 2026-11-30: Tales of Arise at level 2: at its own 60 fps cap the whole run (59.8, minutes 5-9; level 1
  47.5) with almost no long frames, the GPU at its lowest step still enough. But the skin sat at 62 °C
  from minute 5, the A720s and the X4 being stepped toward their floors there.
- 2026-11-30: 6.9 replanned (the maintainer's answers above): a power reading, frame caps with smaller
  boosts, then the port's 62/66 °C stages with a battery guard and a clock profile in `Hold` (asked in
  [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P1), then profiles per game
  and the app's setting. Ys IX's and Tales of Arise's remaining levels dropped for now.
- 2026-11-30: 6.9's power reading: `game-run.sh`'s sampler logs `in_mW`, `bat_mW` and `power_mW` (the phone's
  whole draw from the charger input and the battery); idle with the screen off, 239-329 mW. Pushed.
- 2026-11-30: the port's image `23d2818b...`: the skin stages at 62/66 °C with the battery guard at 50 °C on
  every level, and `Performance1` version 2 with clock ceilings (`HoldProfile`, `Tables`, `Ceilings`);
  checked from UTDeck (read-only). 6.9's earlier runs were at 55/62 °C and are not compared with later ones.
  Stray set to 30 fps at level 4 for step 4.
- 2026-11-30: Stray at 30 fps, level 4, boost 1024 (new stages): 30 fps with no long frames for 9 minutes,
  then down as the 62 °C rule stepped cpu2-4 below 1.3 GHz. The same 30 fps cost 9.9 W at full clocks and
  7.5 W throttled: the boost spends about a quarter of the power for nothing under a cap. The battery
  warmed about 1 °C a minute. The power reading's battery sign fixed (`b20257b1...`).
- 2026-11-30: Stray at 30 fps, level 4, boost off, 33 minutes: the same full clocks and 10 W as with the
  boost, so the governor (not the boost) spends the extra power; only clock ceilings take it away. 30 fps
  for 12 minutes, then a steady state from minute 18: 27.3 fps with a long frame in most seconds, 6.4 W,
  skin 62-64 °C (stage 2 never acted), battery level at 47 °C (under the guard). 30 fps needed 6.8 W, so a
  profile has to save about 0.4 W; the first one to measure is in the 6.9 doc. The default boost stays.
- 2026-11-30: 6.9's step 6 in `game-run.sh`: `UTDECK_CLOCKS` (device:kHz pairs) in a game's `utdeck-env`
  turns the hold into a `HoldProfile` with those ceilings; tested on the PC and live on the phone, pushed
  (`7e6e729a...`). Stray set to the maintainer's profile for the next run: the X4 1939200, cpu2-4
  1920000, cpu5-6 1075200, the A520s 672000, the GPU 578000 kHz, at 30 fps and level 4.
- 2026-11-30: 6.9's clock profile measured on Stray (28 minutes of play at 30 fps: 4.5 W, skin 48-52 °C,
  the 62 °C rules never acting). Then the screen flashing to Lomiri's wallpaper, found in the first
  profile run, hunted down (lessons-learned.md): after about 20 minutes of a Wine game, Lomiri draws
  with GPU textures it has already freed (the kernel's `premature free`, GPU page faults in Lomiri's
  context), so client pictures vanish, then the shell's icons break and Lomiri dies; plain clients do not
  trigger it, Wine's games do. Not UTDeck's code: written up for the port as S1 in
  [stage6-port-items-for-stone-ut.md](stage6-port-items-for-stone-ut.md) (stone reproduces it in 20
  minutes; the Ace 5 shows it too).
- 2026-11-30: the flashing fixed in the ports (qtmir rebuilt with two patches; stone-ut
  `26564e65d4a93c1509016b2d4e31344fb1854b92`, giuliac-ut the same), S1 closed. 6.9 replanned after the
  profile run (the answers above): cap and profile as the game's choice, profiles by role and share of
  each table, the boost off with a profile, per-game defaults in the app. Next: Stray without the profile
  for the `AHB bus error` question (its `UTDECK_CLOCKS` line removed on the Ace 5).
- 2026-11-30: 6.9's order, run 1: Stray without the profile, 16 minutes at the usual spot. The GPU's
  `AHB bus error` came at the same rate as with the profile (about 125 a minute), so it is not the
  profile's. Without the profile: 9.6-9.8 W at full clocks, the skin at 62 °C from minute 7, 30 fps until
  the rule took cpu2-4 below 1.3 GHz at minute 15. The GPU needed about 530 MHz of work there, so run 2
  is the profile with the GPU at 629 MHz.
- 2026-11-30: 6.9's order, run 2: Stray with the profile and the GPU at 629 MHz, 27 minutes at the usual
  spot. 30 fps with almost no long frames for 21 minutes (0.9 hitches a minute, as at full clocks: the X4
  at 1.94 GHz brings no microstutters), 6.4-7.1 W; the skin reached 62 °C at minute 19 and the rule then
  cut cpu2-4 to about 800 MHz (27 fps). The profile delays throttling at the heaviest spot (minute 22
  against 15 without it) but does not avoid it: that spot needs more than the 6.3-6.4 W the phone sheds
  at 62 °C. 629 MHz kept as the GPU's ceiling.
- 2026-11-30: 6.9's order, step 3: `UTDECK_CLOCKS=auto` in `game-run.sh`, the profile worked out by role
  from the port's clock tables and the cores' sizes (the biggest core at 60 % of its top, the next cluster
  at the same clock, the smallest at 30 %, any between at 37 %, the GPU at 70 %); on the Ace 5 it gives
  the measured profile exactly. Tested on the PC, pushed (`41a4b1d4...`) and checked live on the phone
  (the port set the five values; all released after).
- 2026-11-30: 6.9's order, step 4: Tales of Arise at 45 fps, level 2, boost off, `UTDECK_CLOCKS=auto` (it
  worked end to end), 21 minutes at the usual spot: a steady 45 fps with almost no long frames at 4.2 W,
  skin at most 49.9 °C, the main thread on the X4 and RenderThread on cpu2-4 at 1.92 GHz, the A520s
  almost unused by the game (2 % of a core), the GPU at its lowest step. The recipe fits both games
  measured; Ys IX next, then the app's setting.
- 2026-12-01: short silences in Unreal Engine games' sound (Stray, Tales of Arise), in every setup:
  PulseAudio held only 17 ms of their streams on average (Wine's XAudio2 asks for little).
  `thread-load.py --audio` showed it, ruling out the mixer thread's priority. `PULSE_LATENCY_MSEC=60` made
  Stray clean (34 ms on average) and is now in `defaults.env` for every game. To check: Tales of Arise,
  and a game on stone.
- 2026-12-01: Ys IX with the recipe: `auto` gave 34-40 fps at 45 fps (its MainThread holds the X4 at
  1.94 GHz); with the X4 at 2.55 GHz 44 fps with dips at 7.3-7.8 W, the skin rising toward the 62 °C rules.
  The dips are the game's own (one heavy thread, no rule acted). Its cap and X4 ceiling still to choose.
- 2026-12-01: 6.9's step 5 (the app's setting) designed with the maintainer
  ([stage6.9-thermal-levels.md](stage6.9-thermal-levels.md), the order's step 5): measured
  recommendations per game shipped in `game-defaults.env` (read after the game's own file, before the
  Settings page's choices), clock overrides by role (`auto,big:70`), applied only where the port offers
  `Performance1` version 2; on the game's page "Recommended" for the frame cap and a Performance choice
  (Recommended, Balanced, Full speed, Custom), the boost kept as its number and off under a profile.
- 2026-12-01: 6.9's step 5, `game-run.sh`'s part: `game-defaults.env` (Stray, Tales of Arise, Ys IX),
  clock overrides by role (`big`, `mid`, `other`, `little`, `gpu`), the boost off under a profile.
  Tested on the PC, pushed (`6b78adb5...`), checked with Stray on the phone.
- 2026-12-01: 6.9's step 5, the app's part (0.3.70, built): the game's page shows its recommendation
  (frame cap and a Performance choice: Recommended, Balanced, Full speed, Custom), the boost kept as its
  number and hidden under a profile; `game-run.sh` takes `UTDECK_FPS_LIMIT=settings` and
  `UTDECK_CLOCKS=off` for the page's explicit choices.
- 2026-12-01: app 0.3.70 and `game-run.sh` `cd805e3e...` on the Ace 5; the game pages checked by the
  maintainer, all as designed. The three games' hand-made lines then removed, so they follow their
  recommendations: 6.9's step 5 done.
- 2026-12-01: Ys IX's crash parked by the maintainer (a Galaxy SDK thread jumps to a freed operation after
  `GetQueuedCompletionStatus`; the memory ordering ruled out; the next tests in the lesson).
- 2026-12-01: the overlay's battery line (F11's battery part): MangoHud patch 0006, the phone's own
  percentage (it showed 0 % on the Ace 5) and the phone's whole power, the sampler's `power_mW`, on a
  charger too. Checked with Stray: 100 %, 6.1-6.7 W against the sampler's 6.0-6.7 W. On the Ace 5 as a
  test layer in runtime 11.16-20261129.8; it ships with the next runtime build. Built into runtime
  `11.16-20261201` the same day (the same library, checksum for checksum), installed on the Ace 5
  through the app's new update button (6.8, runtime updates from the app).
- 2026-12-01: 6.6 and 6.8 reviewed (above): 6.6's step 3 settled by 6.9, step 2 proposed dropped (the
  game's threads already stay off the A520s), step 1 left with one measuring run; 6.8's items sorted into
  done, parked and to do, with a proposed order.
- 2026-12-01 (the maintainer): 6.6's step 2 dropped and 6.8's order agreed; touch in games (5.5) done
  already (it works since the keyboard and mouse work). 6.8 starts with the old runtimes.
- 2026-12-01: 6.8's first item done: old runtimes pruned (two kept per base; `get-runtime.sh` `0846a0b0...`
  on the Ace 5, about 8 GB freed). Next: Steam's downloads UTDeck does not use.
- 2026-12-01: 6.8's second item: Steam's Linux runtimes kept (the maintainer): they serve Aperture Desk
  Job's Linux build, and Linux x86-64, Windows ARM64 and Linux ARM64 games are now the general roadmap's
  stage 7, right after stage 6 (later stages renumbered 8-11). Next: 6.6's measuring run with the
  sampler's cost.
- 2026-12-01: the maintainer's answers for the general roadmap's stage 7 (the order of builds: Linux ARM64,
  Windows ARM64, Linux x86-64, Windows x86-64; Android left to Waydroid; wiliwili in all four builds and
  Aperture Desk Job's Linux build as the test programs). 6.6's measuring run prepared:
  `tools/ut-probe/group-cpu.py` (each group's CPU time, the helpers apart from Wine, each group's
  clusters), checked on the Ace 5 with a stand-in game in a scope of the same name (two runs; the first
  found the user's services one level deeper than searched). Idle hidden Steam already took 2.7 % of a
  core there, on the A720s and the X4, none on the A520s.
- 2026-12-01: 6.6's step 1 measured (`group-cpu.py`, Stray 12.4 minutes at 30 fps): Steam 6.7 %, UTDeck's app
  8.0 % (1.1 % with no game) and the helpers 2.8 % of a core (the sampler 2.0-2.2), nearly all on the A720s
  and the X4. Next: the app's 8 % and the sampler's `ps` cut, then Steam on the A520s.
- 2026-12-01: 6.6's (a): the app's 8 % was its "starting" page re-running the setup check (`utdeck-setup.sh`,
  two Python runs) every 5 s under the game; its threads took 0.4 %. App 0.3.71 stops that timer once the
  game runs; installed on the Ace 5 the same day.
- 2026-12-01: 6.6's (b) prepared: `game-run.sh`'s sampler takes the game's memory from the game's scope
  (`cgroup.procs`, each process's `/proc/<pid>/status`) instead of `ps` over every process, which leaves two
  small processes a sample (`sleep`, `date`); `ps` stays where a game has no scope. Tested on the PC with
  `mawk` and stand-in processes named as in a game's scope (the game's counted, Wine's services,
  wineserver and the shells not). Not pushed yet; the last Stray run's figure with `ps`, about 1945 MB,
  is the one to compare.
- 2026-12-01: `game-run.sh` `ae8e2816...` on the Ace 5 (the sampler's memory from the scope). Stray, 6.1
  minutes at 29.8 fps: the game's memory read 1834-1955 MB from the scope (about 1945 with `ps` before), the
  sensor log's header says where it came from; the app's group used 7.5 s of CPU in its first 7.9 minutes,
  start and game included (at most 1.6 % of a core, 8 % before 0.3.71). The sampler's own CPU was not
  measured: `group-cpu.py` ended with Steam's short scope of its own before the game; it now follows one
  scope after another (checked with two test scopes).
- 2026-12-01: 6.6's (c) measured: hidden Steam on the A520s during Stray (by hand), no cost to the frames or
  the sound; with (a) and (b) the big cores carry about 2 % of a core of other work instead of 17.5 %.
- 2026-12-01: 6.6's (c) built into `game-run.sh` (not pushed yet): hidden Steam's group and its X screen
  on the smallest cores (the policy with the lowest `cpu_capacity`) while the game runs, every thread
  (`taskset -a`), but this script's own ancestors (the launch chain); each process's own CPU list kept in
  `$B.steam-cores` and given back when the game's process ends (and in the signal trap), processes Steam
  started meanwhile back on every core; only where the game has its own scope and the cores differ in
  size; `UTDECK_STEAM_CORES=0` per game. Tested on the Ace 5 with its hidden Steam and no game: 13
  processes and all 79 of the client's threads on cpu 0,1, then each back on its own list (0-7, the web
  helpers 2-6).
- 2026-12-01: `game-run.sh` with Steam's move pushed and checked with Stray. The first version left out this
  script's ancestors (meant for the launch chain), and Steam's client is one of them, so only 11 processes
  moved and the log named the wrong cores; Stray was closed after a minute, fixed (every process of
  Steam's group moves: a process's CPU list reaches only what it starts later) and pushed as `028d0f02...`.
  Stray then, 5 minutes: 16 processes on cpu 0,1 for the game and back on their own lists at its end; Steam
  17.0 %, the app 1.1 %, the helpers 1.1 % of a core; no hitch after loading but one 662 ms frame as the game
  closed. **6.6 done.** 6.8 goes on with the game round's items.
- 2026-12-01: 6.8's remaining items done (the long pause, Lomiri's fullscreen state upright, shader
  stutter settled as watched, runtime updates from the app, both runtimes released, our patches' log
  lines with the run clean-up, FEX's Linux-side library and statistics); stage 4's exit run parked by
  the maintainer for the first alpha release. Stage 7 begins ([stage7-roadmap.md](stage7-roadmap.md)).
