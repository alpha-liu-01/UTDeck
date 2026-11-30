# Stage 6.5: the translators (Box64, FEX)

Roadmap item F8 ([stage6-roadmap.md](stage6-roadmap.md)): which translator runs a game's 32-bit x86
code on this CPU, and the default chosen by the CPU's features, not by the phone. Started 2026-11-29,
on the OnePlus Ace 5 (the maintainer's choice: its CPU has the features stone's lacks).

## Terms used here

- *Translator* = the program that turns a game's x86 code into ARM64 code while it runs. UTDeck's Wine
  runs 64-bit x86 code with FEX (its ARM64EC build, `libarm64ecfex.dll`) and 32-bit x86 code with
  Box64 (`wowbox64.dll`) or FEX (`libwow64fex.dll`), chosen per game by `HODLL`.
- *Memory ordering* = the order in which one core's writes become visible to the others. x86 promises a
  strict order (*TSO*, total store order), ARM64 a loose one, so a translator must add ordering where a
  game relies on it: FEX does it for every memory access by default, Box64 only where its heuristics
  (or `BOX64_DYNAREC_STRONGMEM`) say.
- *CPU features* that matter here (Linux lists them in `/proc/cpuinfo`, Windows programs read the same
  ID registers from `HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0`, values `CP 40xx`):
  - *LSE* (`atomics`): single instructions for atomic operations;
  - *LSE2* (`uscat`): atomic accesses that are not aligned;
  - *RCPC*, *RCPC2* (`lrcpc`, `ilrcpc`): cheaper loads and stores with ordering, which make TSO cheap;
  - *FlagM*, *FlagM2* (`flagm`, `flagm2`): instructions that set and convert the flags x86 keeps after
    every arithmetic operation.

## Step 1: what each phone and each translator has (2026-11-29)

(The Ace 5 read from `/proc/cpuinfo` today; stone from stage 0's list; the Nothing Phone (1) has the
same A78 and A55 cores, its list not read yet.)

| | the Ace 5 (Cortex-X4, A720, A520) | stone and the Nothing Phone (1) (A78, A55) |
|---|---|---|
| LSE (`atomics`) | yes | yes |
| LSE2 (`uscat`) | yes | no |
| RCPC, RCPC2 (`lrcpc`, `ilrcpc`) | yes, yes | RCPC only |
| FlagM, FlagM2 | yes, yes | no |
| AFP, FRINTTS | yes, yes | no |

The pinned versions are the newest releases of both: FEX-2611.1 (2026-11-11, the latest) and Box64
v0.4.4 (2026-08-02, the latest; Hangover's fork, our patch 0001). Box64's main branch is 739 commits
past v0.4.4, unreleased.

What Box64 sees under Wine: WowBox64 reads the CPU's features from the registry values above
(`src/os/hostext_wine.c`). On the Ace 5 they are there (wineboot fills them; `HKLM\HARDWARE` is made
at every start and never written to the prefix's files, so a running Wine shows them, `regedit /E`):

| Value | Register | On the Ace 5 | What v0.4.4 makes of it |
|---|---|---|---|
| `CP 4030` | ID_AA64ISAR0 | `0x0021111110212120`: TS (bits 52-55) = 2, FlagM and FlagM2 | FlagM from bit 52 (0), FlagM2 from bit 53 (1): **FlagM missed** |
| `CP 4031` | ID_AA64ISAR1 | LRCPC (bits 20-23) = 2 | not read: no RCPC for WowBox64 |
| `CP 4039` | ID_AA64MMFR1 | AFP = 1 | AFP, right |
| `CP 403A` | ID_AA64MMFR2 | AT (bits 32-35) = 1 | LSE2, right |

So Box64 v0.4.4 runs without FlagM on this CPU. Upstream fixed the field's reading on 2026-08-08, six
days after the release (`d691d07bd9`, "[OS] Fix FLAGM/FLAGM2 extension detection": the field compared
as a number, at least 1 for FlagM, at least 2 for FlagM2). Upstream's LRCPC detection (`c32fb8cba5`,
2026-11-28) is for its ARM64EC build only; for WowBox64 it stays off, as WowBox64 "cannot recover
misaligned LRCPC accesses yet". On stone and the Nothing Phone (1) the field is 0, so the fix changes
nothing there.

Box64 patch [`0002-os-fix-FLAGM-FLAGM2-extension-detection.patch`](../../tools/wine-build/patches-box64/0002-os-fix-FLAGM-FLAGM2-extension-detection.patch)
carries upstream's fix (applies as it is on v0.4.4 with patch 0001), so the comparison gives Box64 the
features it can use on this CPU. Runtime `11.16-20261129.8`: `.7` with only the Box64 part rebuilt.

## Step 2: the plan

1. Runtime `.8` on the Ace 5; Box64's own log (`BOX64_LOG=1`) shows which features it detected, before
   and after the fix.
2. Each game on both translators, from a cool phone, the usual place, measured as in 6.4 (minute 4:
   threads.py, `wineserver-cost.sh`; frame times of minutes 0-3), NTSync on:
   - Need for Speed Most Wanted (32-bit, held by the CPU before NTSync; at its 60 fps cap now while the
     phone is cool, so the CPU time each frame costs is the measure, and the hot minutes);
   - Celeste (32-bit .NET: FEX since stage 4.10, because Box64 then failed Wine Mono's thread check;
     tried again with runtime `.8`);
   - Goat Simulator (32-bit, Unreal Engine 3), if installed on the Ace 5.
3. The default by CPU features in `game-run.sh`, for a game whose settings name no translator, from
   the table; checked on stone that it keeps stone's choice.

## Step 3: runtime `.8` on the Ace 5 (2026-11-29)

Installed. Box64's own log (`BOX64_LOG=1`, `syswow64\cmd.exe` under `HODLL=wowbox64.dll`):

| Runtime | `Dynarec for ARM64, with extension:` |
|---|---|
| `.7` (v0.4.4) | `ASIMD AES CRC32 PMULL ATOMICS SHA1 SHA2 USCAT FLAGM2 FRINT AFP` |
| `.8` (v0.4.4 + patch 0002) | `ASIMD AES CRC32 PMULL ATOMICS SHA1 SHA2 USCAT FLAGM FLAGM2 FRINT AFP` |

Goat Simulator installed on the Ace 5 by the maintainer; `gamecheck.py`: Valve's signed `steam_api.dll`,
no DRM-bypass markers. Its program imports `mscoree.dll` (.NET's loader), so stage 4.10's rule in
`game-run.sh` (a 32-bit program that imports it gets FEX) puts it on FEX unless its settings name a
translator: the Box64 runs need `HODLL=wowbox64.dll`.

### Goat Simulator's warm-up (23:11, FEX, not measured)

The maintainer tried three resolutions; per second in play (the menu left out), from the `.frames` log
and the sensors:

| Resolution | fps | What was busy |
|---|---|---|
| 640x480 | 52-55 | the X4 at 100 % |
| 960x540 | 50-60 | the X4 at 100 % |
| 1280x720, high | 18-31 | the X4 at 100 %; the GPU 80 % busy at 500 of 903 MHz (allowed 770 for a while, the CPU zones at 95-96 °C) |

At low resolutions one thread holds the X4 (the game's thread or its render thread, through FEX), so
the frame rate stops at about 55 whatever the resolution: the translator is the limit, which is what
this stage compares; stone stopped at 30 because of its GPU. At 720p the GPU's governor keeps the clock
low (the port's P3). So the runs are at 640x480.

### Goat Simulator, FEX against Box64 (640x480)

The game caps itself at 62 fps (Unreal Engine 3's smoothing: `bSmoothFrameRate=TRUE`,
`MaxSmoothedFrameRate=62` in its `GoatEngine.ini`), so at the cap the CPU each frame costs is the
measure, not the frame rate. NTSync on, measured on reaching the place (as on stone).

| | FEX (23:17) |
|---|---|
| Start (skin) | 41 °C |
| Translator loaded | `libwow64fex.dll` (stage 4.10's rule: the program imports `mscoree.dll`) |
| fps untouched (20 s), then wineserver traced | 61.9 (the cap), then 52.9 |
| fps per second in the place | 61-62, a few dips to 45-56 |
| X4 / A720s (cpu 2-4) / GPU | 77 % busy / 47 % / 75-78 % busy at 420-450 MHz |
| Game threads, all | 214 % of a core: RenderingThread 55-59 %, the game thread 51 % (80 % of its time on the X4), dxvk-cs 24-28 % |
| wineserver | 17 % of a core, 12197 context switches/s (with NTSync; `winedevice.exe`'s `wine_sechost_se` thread 13 % too) |

Box64 (23:35, `HODLL=wowbox64.dll`, runtime `.8`): **the game hangs before its main menu** (only its
cover picture in the top left, the maintainer). The game's two main threads, `GoatGame-Win32-` and
`RenderingThread`, both run without a pause (about 100 % of a core each); every other thread sleeps
(the pool threads in NTSync waits, Wine Mono's `Finalizer` and `SGen worker` idle). Nothing waits in
Wine: the two threads spin, each on a flag the other should set, the usual sign of memory ordering:
Unreal Engine 3 hands work between those two threads relying on x86's order, which FEX keeps for every
access and Box64 only where its heuristics say (`BOX64_DYNAREC_STRONGMEM=0`, the default).

Box64's developers know it: its list of per-game settings (`system/box64.box64rc`) has `[GoatGame]`
with `BOX64_DYNAREC_STRONGMEM=1`. It does not reach WowBox64: on a Windows build Box64 loads no such
list (`InitializeEnvFiles()` in `src/tools/env.c` is inside `#ifndef _WIN32`, "FIXME"), and the entry
is named for the Linux build's program, not `GoatGame-Win32-Shipping.exe`. Environment variables do
reach WowBox64 (`BOX64_LOG` above), so the next start sets `BOX64_DYNAREC_STRONGMEM=1` itself.

Box64 with `BOX64_DYNAREC_STRONGMEM=1` (23:40; `HODLL` and that variable seen in the game's
environment, `wowbox64` loaded): the game starts and plays, but slowly.

| | FEX (23:17) | Box64, `STRONGMEM=1` (23:40) |
|---|---|---|
| Start (skin) | 41 °C | 50 °C (the phone had not cooled after the hung start) |
| fps untouched (20 s), then wineserver traced | 61.9 (the cap), then 52.9 | 17.7, then 13.8 |
| fps per second in the place | 61-62 | 8-31 |
| Hitches | 64 in minute 1 | 81 in minute 1, 103 a minute over the run |
| X4 / A720s (cpu 2-4) / GPU | 77 % / 47 % / 75-78 % busy at 420-450 MHz | 83-96 % / 46-66 % / 33-44 % busy at 231 MHz |
| Game threads, all | 214 % of a core | 207 % of a core |

The warmer start held the GPU at 231 MHz, but the GPU was not the limit (a third busy) while the X4 was
nearly full: the same game's x86 code costs Box64 about three and a half times FEX's time here. How much
of that is the barriers `STRONGMEM=1` adds cannot be told apart, since without them the game hangs.
**Goat Simulator: FEX** (as stage 4.10's rule already gives it). The maintainer's own settings file put
back (FEX, from the app).


### Need for Speed Most Wanted, FEX against Box64

Hangover's base with NTSync, measured at minute 4 as in 6.4; the FEX run is 6.4's (runtime `.7`,
the same FEX), the Box64 run on runtime `.8` with `HODLL=wowbox64.dll` (Box64's defaults: NFSMW is not
in its list).

| | FEX (6.4, 18:19) | Box64 (00:03) |
|---|---|---|
| Start (skin) | 42 °C | 42 °C |
| fps by minute 0-3 | 59.0, 55.7, 33.1, 31.4 | 58.4, 56.0, 34.4, 27.5 |
| Minutes 0-3: fps, median, 1 % longest from | 44.7 fps, 18.6 ms, 39.7 ms | 44.5 fps, 18.3 ms, 56.9 ms |
| Hitches a minute (minutes 0-3) | 3.8 | 10.2 |
| fps untouched (minute 4), then wineserver traced | 30.3, then 29.1 | 31.1, then 20.8 |
| wineserver (untouched) | 2 % of a core, 1145 context switches/s | 10 % of a core, 3015 context switches/s |
| X4 / GPU at minute 4 | 93 % busy / 86 % busy at 231 MHz | 92 % busy / 88-90 % busy at 231 MHz |
| Game threads | 215 % of a core | 247 % of a core |

No hang. The same frame rate on average (the GPU's clock sets it once the phone is warm, as in 6.4),
but Box64 costs about 15 % more CPU, gives nearly three times the hitches, and its slowest 1 % of frames
take 40 % longer; wineserver is busier too (Box64's own requests: tracing the server now costs the game
a third). **NFSMW: FEX** (its settings file back as it was).

### Celeste, FEX against Box64

2780x1264 (the screen), in a level, NTSync on, measured on reaching the level.

| | FEX (00:21) | Box64 (00:26) |
|---|---|---|
| Translator | `libwow64fex.dll` (`game-run.sh`: "32-bit .NET program (Celeste.exe): FEX for its 32-bit code") | `wowbox64.dll` (`HODLL` in its `utdeck-env`) |
| Start (skin) | 45 °C | |
| fps untouched (20 s) | 60.0 (its cap), 59-60 every second | **hangs at the title screen** |
| Main thread / all the game's threads | 37-38 % / 79 % of a core (the main thread on the X4) | every thread asleep |
| X4 / GPU | 55 % busy / 35-36 % busy at 231 MHz | |
| wineserver | 13 % of a core, 12437 context switches/s (with NTSync; `winedevice.exe`'s `wine_sechost_se` 10 %) | |
| With wineserver traced | **no frame at all** for the 20 s, then 60 fps again at once | |

On Box64 the log has stage 4.10's line again, `Cannot transition thread 00000164 from RUNNING with
DONE_BLOCKING` (Wine Mono's check of its threads' states), and the game stops at its title screen with
all its threads asleep: v0.4.4 with patch 0002 changes nothing there. **Celeste: FEX** (stage 4.10's
rule); its test file removed.

The traced 20 s are a gap in the frame log (89.1 to 110.1 s): the game's loop waits on a server
request every frame, and under `strace` that request came back only when the trace ended. Not a hang
(the game went on by itself), but it shows how much Celeste talks to the server even with NTSync.

## What step 3 shows

| Game (32-bit) | FEX | Box64 v0.4.4 with patch 0002 |
|---|---|---|
| Goat Simulator | 61.9 fps, its cap | hangs before the menu; with `BOX64_DYNAREC_STRONGMEM=1` 17.7 fps |
| Need for Speed Most Wanted | 44.7 fps over minutes 0-3, 3.8 hitches a minute | the same frame rate, 15 % more CPU, 10.2 hitches a minute |
| Celeste | 60 fps, its cap | hangs at the title screen (Wine Mono's thread check) |

On the Ace 5 FEX is as fast or faster in every game and runs every game; Box64 broke two of three.
Both failures look like memory ordering: Box64 by default does not keep x86's order between threads
(Goat Simulator ran once it was told to), FEX keeps it for every access, and this CPU makes that cheap:
LSE2 (`uscat`) for unaligned atomics and RCPC2 (`ilrcpc`) for ordered loads, which stone's A78 lacks.

So the default for 32-bit code follows the CPU: FEX where `/proc/cpuinfo` lists both `uscat` and
`ilrcpc`, Box64 otherwise as before (stone and the Nothing Phone (1) unchanged until measured there);
a game's own `HODLL` still wins, and stage 4.10's .NET rule stays.

## Step 4: FEX the default on every phone (2026-11-30)

The maintainer's choice, over a rule by CPU features: Box64's weaker memory order breaks games on any
CPU, so FEX runs 32-bit code on every phone unless a game's settings name Box64.

- `env.sh` (`tools/ut-probe/wine-env.sh`): `HODLL=${HODLL:-libwow64fex.dll}`. Every Wine use on the
  phone starts there (games, own-game installers, tests), after a game's own settings, so a game's
  `HODLL=wowbox64.dll` still gives it Box64. Hangover's Wine alone would fall back to Box64.
- `game-run.sh`: stage 4.10's rule for 32-bit .NET programs (`dotnet32.py`) is gone, as FEX is now the
  default for every program; the game's log names the translator (`32-bit code: FEX (...)` or
  `32-bit code: Box64 (..., this game's settings)`).
- The app's game settings: "Automatic (FEX)", and its note says Box64 can be tried but some games hang
  on it.
- On the Ace 5: the new `env.sh` and `game-run.sh` pushed (2026-11-30); the app 0.3.68 built (its click
  carries the same scripts for a phone set up from the app).
- Not measured on stone or the Nothing Phone (1) beforehand (stage 3.4 had chosen Box64 on stone without
  a comparison, item 8 left open). On stone, Goat Simulator already ran on FEX by its own setting, and
  Steam's installers always did; the games with no translator setting there (ATRI, Ys: Memories of
  Celceta, where their programs are 32-bit) move from Box64 to FEX, to be checked at stone's next
  session. A game that turns out faster on Box64 gets it in its settings.
