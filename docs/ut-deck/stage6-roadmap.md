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
| **6.6 Placement and the size of the boost** | F3 and F7, by `cpu_capacity`, never by phone name, in three steps from the smallest change to the largest, each measured on its own: (1) UTDeck's helpers (sampler, boost, pause, keep-awake) and hidden Steam onto the smallest cores while a game runs (the maintainer: Steam's downloads and cloud save slower then is fine); (2) the game and its wineserver off them (affinity), only where the cores left are enough (stone keeps all: its two big cores alone are too few); (3) the floor sized to the clusters (the A720s' size for the game's threads, the biggest core for its busiest one or two), since 1024 for all keeps the X4 for every thread and heats the phone sooner. Each measured with the port's commit latency (cool phone) and with the frame rate over 10 minutes (throttling on) | Before and after on Stray and one CPU-bound game (Need for Speed): frame rate, its spread, temperatures over 10 minutes; kept only what measures better |
| **6.7 The display choices in the app** | F9 and F10: the frame cap list from `DisplayTiming1` when a phone offers it (its modes and the even caps, 90 and 120 included; uneven ones marked), the old list elsewhere; the resolution list from the panel's own size and shape | The app on this phone offers the service's even caps and this panel's resolutions; on stone the lists as before |
| **6.8 What was parked, on this phone** | 4.10's game round (each game's numbers with the overlay), stage 5's 5.4 (other losses: the sampler's own cost first, a shell loop starting processes every 2 s on the cores the game needs), the rest of 5.5 (more than one finger, touch messages), stage 5's and stage 4's exit runs | As in [stage4.10-game-round.md](stage4.10-game-round.md) and [stage5-roadmap.md](stage5-roadmap.md), on this phone |
| **6.9 Thermal balance per game** | F13, the maintainer's idea (2026-11-28): a "CPU / GPU balance" setting with 5 levels in the game's settings page, as the frame cap is, and a default per game from its measured limit. The levels are the port's (its P1 profiles: the thermal engine's rules need root, and each level is checked there against the vendor's values); UTDeck only stores the level and asks for it while the game is in front. A first shape, to be measured: 1 CPU max (today's rules: the GPU and the A720s first, the X4 last); 2 CPU (the X4 and the A720s at a middle step, the GPU first); 3 balanced (all step together); 4 GPU (the A520s and A720s first, the X4 held at a middle step); 5 GPU max (the GPU last, the X4 first). Each level sets the boost's size too (6.6's step 3), since a floor of 1024 on every thread keeps the X4 for all of them whatever the level. The skin set point and the vendor's own limits are the same at every level: a level shares the heat out, it never adds to it. With it, the frame cap shown as the other half of the same choice (a steady 40 fps may hold for a whole session where 60 falls to 34) | Stray, Tales of Arise and Ys IX over 10 minutes at each level: frame rate after throttling, hitches (F14), temperatures; each game's default the level that measures best; no level above the vendor's values (checked on the port's side) |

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
4. **The port's P1** before 6.6 if it comes in time; if not, 6.6 is done with the caps as they are and
   checked again once P1 lands.
5. **6.6** last of the CPU work, its three steps in order from the smallest change to the largest (the
   helpers move, the game moves, the floor changes), each with a cool-phone run (the port's swap-to-commit
   latency) and a 10-minute run with throttling on (the floor changes the heat most).
6. **6.9** after 6.6 and the port's P1: its levels are the P1 profiles, and each one sets the boost's
   size that 6.6 measures; fsync (6.4) before it, because wineserver on a throttled core is one of the
   likely causes of hitches, and the levels should be judged without it.
7. **6.7** any time (app choices only, nothing changes in a running game); **6.8** last.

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
