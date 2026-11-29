# Stage 6.2: the game in its own cgroup

The plan is the roadmap's row 6.2 ([stage6-roadmap.md](stage6-roadmap.md)): a Steam game no longer runs
inside Steam's cgroup; then (a) the boost as a floor on the game's group and (b) Steam's memory given back
through its own group's `memory.reclaim`.

## Terms used here

- *cgroup* = the kernel's group of processes, one per systemd unit, with its own memory counters and
  limits; a new process starts in its parent's group.
- *scope* = a systemd unit for processes that were started elsewhere (here by Steam) and moved into a
  group of their own; `systemd-run --scope` makes one and runs its command in it.
- *uclamp floor* = `uclamp_min`: the share of a core's performance a thread is said to need at least, so
  the governor picks a higher clock and the scheduler a bigger core (UTDeck's boost).

## What the phone has (the OnePlus Ace 5, 2026-11-29, read-only)

- cgroup v2; the user's systemd (`user@32011.service`) has the `cpu` and `memory` controllers;
  `app.slice` passes on `memory` only.
- The kernel: `CONFIG_UCLAMP_TASK_GROUP=y`, so each group has `cpu.uclamp.min`; `memory.reclaim` exists
  (and this kernel has no `/proc/<pid>/reclaim`, so stage 5.3's way never worked here: "Steam left as it
  is" in every run's log).
- Steam runs in `app.slice/utdeck-steam.service`, and its games inside it: the group held 2.76 GB with no
  game running (571 MB anon, 2.18 GB file cache, much of it games' files read while they ran there).
- `systemd-run --user --scope` works as phablet, also from adb with `XDG_RUNTIME_DIR` and
  `DBUS_SESSION_BUS_ADDRESS` set.

## (a) The floor: not possible without the port (P11)

A test scope took `cpu.uclamp.min` only once the `cpu` controller was on for it (systemd 255 turns it on
for a CPU weight, not for `CPUAccounting=yes`), and then took `100` (read back as `max`), but a process
started in it afterwards still had `effective uclamp.min 0`. A group's floor is capped by its parent's up
to the root, and `user.slice`, `user-32011.slice` and `user@32011.service` have 0 and belong to root.
Handed to the port as P11 ([stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md)):
`max` in those, which allows a floor below and boosts nothing by itself. Until then the per-thread boost
stays (through `Boost1` on this phone).

Also to decide when the floor comes: a floor on the scope boosts every process in it, Wine's services too
(`winedevice.exe`, `services.exe`, `plugplay.exe`), which the per-thread boost leaves out (Wine starts them
detached, so they are not the game's children). Stray's busy `winedevice.exe` (stage 6.1: 30 % of an
A720) would then run on the X4 next to the game. To be measured then, not guessed.

A scope with a CPU weight also turns the `cpu` controller on for all of `app.slice` while it exists, so
Steam and every app service would share the CPU as separate groups. The game's scope sets none.

## (b) The game's scope and Steam's memory

- `utdeck-compat`: for `run` and `waitforexitandrun`, it starts itself again in a scope,
  `app.slice/utdeck-game-<appid>-<pid>.scope`, before anything else, so the prefix's preparation is in it
  too (the wineserver it starts can stay up and serve the game; in Steam's group its memory would count
  as Steam's). The pid and the process tree stay the same (`systemd-run --scope` runs the command
  itself), so Steam's reaper follows the game and gets its exit code. A scope that runs `true` is tried
  first; where the user manager does not answer, the run goes on as before. `UTDECK_GAME_SCOPE=0` in a
  game's `utdeck-env` turns it off. No CPU weight. Only Steam's games: the app's own games stay in the
  app's unit, which Lomiri follows (its pause, its "the app is running").
- `game-run.sh`: 20 s after the game's window is in front, as before, if the game is not in Steam's group
  and that group has `memory.reclaim`, the group is asked to give back all it holds; otherwise the
  per-process `/proc/<pid>/reclaim`, as before (stone, the Nothing Phone (1)).

## Checked with Stray (2026-11-29, 00:22-00:28, the maintainer's OK to push both scripts)

- Stray, its wineserver and `winedevice.exe` in `utdeck-game-1332010-204513.scope` (4.9 GB); `steam`
  alone in `utdeck-steam.service`. `app.slice` kept `memory` only.
- "steam memory: Steam's group (utdeck-steam.service) 2677 MB -> 11 MB in RAM, swap 383 -> 1034 MB, in
  2 s": about 650 MB of anon to zram, about 2 GB of file cache dropped. Steam read back what it uses: 162 MB
  during the game, 205 MB after it.
- The reclaim fell in Stray's opening load (its window is in front from the first second, and it draws
  nothing for 24.5 s from about 20 s on); right after, 25-35 s, the frames were even (worst 27-34 ms). So no
  stutter from it; but it did drop file cache during that load, among it probably Stray's own files from
  its run before this change, which were still Steam's. That is only so until those pages are read again
  under the game's scope.
- The boost as before: all 102 of Stray's threads and the wineserver at `uclamp_min` 1024, effective 1024
  (a group floor of 0 does not lower a thread's own).
- The controller: Steam's virtual one, as before; the maintainer: everything fine.
- The exit: `exit 0`, the scope gone, no wineserver left; Steam's cloud sync on exit ran ("Running AutoCloud
  on exit", "Upload complete"; the save file was unchanged, so nothing new to upload).
- Frame times (played, not standing still, so not comparable with 6.1's baseline): 27.7 fps, the 1 %
  longest from 76.3 ms, 53 hitches in 5 minutes.

## P11 in place (2026-11-29, the port's `zz-giuliac-uclamp.conf`, giuliac-ut `5b4005f`)

After the next boot `user.slice`, `user-32011.slice` and `user@32011.service` read `max`; `app.slice`, the
user's own systemd's, stays at 0 (phablet may set it). Tested on a running Stray, then undone: `app.slice`
to `max`, the game's scope given `CPUWeight=100` at runtime (so it has the `cpu` controller) and a floor
of `100`. One of `winedevice.exe`'s threads, at 0 from the per-thread boost (its own `uclamp.min` 0), went
to `effective uclamp.min 1024`, and so did every thread of every `.exe` in the scope (168 of 168): the floor
works, and it does take in Wine's services, as expected. Undone right after: the scope's floor 0, its CPU
weight reset, `app.slice` 0 and back to the `memory` controller only, `winedevice.exe` at 0 again.

## The floor in UTDeck (2026-11-29)

`game-run.sh`'s `boost_floor`, run where the boost is due: inside the game's scope, with every group
above `app.slice` at `max` (the port's P11), it sets `app.slice` to `max`, gives the scope
`CPUWeight=100` at runtime (`systemctl --user set-property --runtime`), writes the floor
(`UTDECK_BOOST`, 1024 = `max`) to the scope's `cpu.uclamp.min`, and checks the effective value on a
process started right after. Only then is `utdeck-boost.py` left out ("boost: uclamp.min max on the
game's scope ..., no per-thread pass"); otherwise the per-thread way as before (stone, the Nothing Phone
(1), a phone without P11). `UTDECK_BOOST_FLOOR=0` in a game's `utdeck-env` keeps the per-thread way.
Checked alone first in a throwaway scope (effective 1024; outside a scope it falls back).
`threads.py` now shows each thread's effective floor (its own or its group's), from `/proc/<tid>/sched`:
under the floor a thread's own request stays 0.

### Stray, the floor against the per-thread boost

Three runs, each from skin 39-41 °C, 1280x720, standing in one spot, overlay Full, on the charger;
runtime `11.16-20261128.7`. A and A2 with the floor, B with the per-thread boost (`UTDECK_BOOST_FLOOR=0`).
A2 is a repeat of A, for the spread between two runs of the same setting.

| Run | Frame rate per 30 s | 1 % longest from | Hitches after the second minute | At 5 min: X4 / GPU, skin |
| --- | --- | --- | --- | --- |
| A, floor | 45 (loading), 28, 27, 18, 18, 16, 16, 14, 14, 13 | 77.5 ms | 0 | 74 % at 3278 MHz / 92 % at 231, 55 °C |
| A2, floor | 59, 37, 29, 27, 19, 19, 17, 17, 15, 15, 15 | 77.0 ms | 0 | 68 % at 3235 MHz / 93 % at 231, 55 °C |
| B, per thread | 48, 50, 29, 28, 19, 17, 16, 14, 14, 13, 13, 13 | 79.0 ms | 0 | 79 % at 3222 MHz / 92 % at 231, 55 °C |

What it says:
- No difference beyond the spread between A and A2 (1-3 fps at the same moment, more in the first
  minutes): all three end held by the GPU at its lowest step, at 13-15 fps, with the same longest
  frames. So the floor is at least as fast as the per-thread boost (the exit's "at least as fast as
  Boost1's"), with one write and no 2 s polling or root service.
- Wine's services: `winedevice.exe` used 3.1-3.2 % of a core in A and in B, at effective floor 1024 in
  both. In B it was boosted too: when the prefix starts with the game (its wineserver not left up from
  the preparation), Wine's services are started by a boosted process and inherit the boost. So the
  floor changes little there; Stray's 30 % busy loop of 6.1 did not come back in these runs, and is
  stage 6.8's to look at.
- While the game runs, the `cpu` controller is on in `app.slice` (Steam, the app's services and the
  game share the CPU as groups); Steam and the services used little CPU here, so no effect showed. The
  controller goes off again when the scope ends.

## The Nothing Phone (1) (2026-11-29, a port UTDeck does not maintain)

Its state, read first: kernel 5.4, systemd 255, cgroup v2 laid out as on the OnePlus Ace 5 (`cpu` and
`memory` for the user's systemd, `memory` only in `app.slice`), `CONFIG_UCLAMP_TASK_GROUP=y`, the groups
above the user's at floor 0 (no P11), no `memory.reclaim`, `/proc/<pid>/reclaim` there. Installed with
the maintainer's OK: app 0.3.67 (0.3.65's code, with this stage's scripts in its click: 0.3.66's still had
the old `utdeck-compat`) and runtime `11.16-20261128.8`, `utdeck-compat` pushed as well; the port's system
untouched, the old runtime kept.

Ys IX (2026-11-29, 02:08-02:11):
- The scope: "into its own scope, utdeck-game-1351630-33797"; the game, its wineserver and
  `winedevice.exe` in it, `steam` alone in `utdeck-steam.service`.
- The boost: no floor (the groups above at 0), and `boost_floor` stopped before writing anything
  (`app.slice` left at 0, `memory` only); `utdeck-boost.py` per thread as before: 79 of 79 of the game's
  threads at `uclamp_min` 1024 (read with `sched_getattr`).
- Steam's memory the per-process way: "10 of Steam's processes pushed out of RAM, 189 MB -> 34 MB".
- The game played (24.6-29 fps at 1280x720, the GPU 95 % busy), quit from its menu with `exit 0`, the
  scope gone, no wineserver left; Steam's cloud sync on exit ran ("AutoCloud complete", "Upload
  complete"; the saves unchanged).

Found on the way: this 5.4 kernel's `/proc/<pid>/sched` has no `uclamp` lines at all. `threads.py` then
falls back to the thread's own request (`sched_getattr`), which is right here; `boost_floor` reads the
same line to check the floor, so on such a kernel it always falls back to the per-thread boost, even
with P11: the safe side.

## Still to do (parked by the maintainer, 2026-11-29: stage 6.3 first)

- stone: every game starts, plays and quits as before (it has app 0.3.66, whose click still carries the
  old `utdeck-compat`: 0.3.67 or a push first).
- A heavier CPU-bound game with the floor (Tales of Arise or NFSMW), where Steam's and the services'
  share of the CPU as groups could show.

## Status

- 2026-11-29: what the phone has read; the floor blocked by the groups above the user's (P11); the game's
  scope and Steam's memory through `memory.reclaim` done and checked with Stray on the OnePlus Ace 5.
- 2026-11-29: the port's P11 checked in game: a floor on the scope reaches every thread in it.
- 2026-11-29: the floor in UTDeck, measured with Stray against the per-thread boost (three runs): the same.
- 2026-11-29: the Nothing Phone (1) checked with Ys IX: the scope, the per-thread boost and the per-process
  reclaim as their fallbacks, the exit and the cloud save as before.
- 2026-11-29: the two items left (stone, a CPU-bound game with the floor) parked by the maintainer; stage 6.3
  next. The Nothing Phone (1)'s run stands for the other phones' compatibility.
