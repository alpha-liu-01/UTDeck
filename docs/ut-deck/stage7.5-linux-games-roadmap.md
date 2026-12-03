# Stage 7.5: Linux games as full UTDeck games

Opened 2026-12-02 by the maintainer, after Aperture Desk Job became the first Linux game to reach the
screen through Steam (stage 7.3, [stage7-roadmap.md](stage7-roadmap.md)). Goal: a Linux game, run by
Steam (x86-64 under FEX, later ARM64 natively) or added by the user, gets everything a Windows game
gets where it makes sense: UTDeck knows it runs, its settings apply, the overlay and frame limit, the
performance levels, pausing, controllers without surprises, the right screen size. Stage 8 (touch
controls and the in-game menu) waits; its 8.2 step 2 stays parked.

## Terms

- *`game-run.sh`*: UTDeck's script around every game run (stage 3.2 on): the game's settings, the
  overlay and limiter (MangoHud), the performance hold (port item P1), pausing, the sensor sampler, the
  run's logs, and the state file through which UTDeck's app knows a game runs. Since stage 7.2 it can
  run a native Linux program without Wine.
- *`utdeck-linux`*: UTDeck's Steam compatibility tool for Linux games (stage 7.3). It builds Steam's
  chain itself (Steam's FEX tool, the soldier container, the scout layer) and so far does not go
  through `game-run.sh`.
- *Steam focus*: `utdeck-steamfocus.py`, which tells hidden Steam which game is in front, so Steam
  Input serves it.
- *Rootless / rootful Xwayland*: X11 windows as separate Lomiri windows (Lomiri's `:0`), or the whole
  X11 screen as one window.

## Where it starts (2026-12-02)

Working, with Desk Job (x86-64 Linux, Source 2, Vulkan on X11):
- X11 with the GPU through the port's Xwayland (DRI3, the opaque fix, optimization C): every frame
  flipped, no copy ([x11-with-the-gpu.md](x11-with-the-gpu.md), [graphics-paths.md](graphics-paths.md)).
- `utdeck-linux`: X11 when the session's X server offers DRI3 (else Wayland); the scout layer on
  soldier; the game's `utdeck-env` (`UTDECK_*` names: `UTDECK_LINUX_WINDOW`, `UTDECK_SCOUT`,
  `UTDECK_SLR`, `UTDECK_STEAM_FOCUS`, `UTDECK_LINUX_ENV`, `UTDECK_LINUX_PRELOAD`); Steam focus (the
  controller works through Steam Input); the game's window under UTDeck's app (`DESKTOP_FILE_HINT`).

Open, each found with Desk Job (details in [stage7-roadmap.md](stage7-roadmap.md)'s status and
[lessons-learned.md](../lessons-learned.md)):

| # | Problem | Cause | Where the fix is |
| --- | --- | --- | --- |
| L1 | UTDeck says "Steam did not start the game" after it ran; two UTDeck cards in the app switcher; no "game in front" (the app's controller navigation and the performance hold do not follow the game) | the app learns of a game only from `game-run.sh`'s state file, which `utdeck-linux` does not write; the app hides its library window only for a game it knows runs | UTDeck: Linux games through `game-run.sh` |
| L2 | no overlay, no frame limit, no sampler, no FEX statistics | the same: none of `game-run.sh`; and UTDeck's MangoHud is built for ARM64 only, so an x86-64 game under FEX has none to load | UTDeck: `game-run.sh`, and an x86-64 build of UTDeck's MangoHud in the x86 system |
| L3 | the game's resolution list offers only 1264x2780 and 720x480; with its defaults (or "native resolution") it draws 2780 rows into 1192-row images (GPU write faults in its own context, a mostly black picture); set to a landscape size it cuts the width to 1264; no fullscreen, Lomiri's top bar stays; touches beyond the X screen's width are cut off | the rootless X screen is portrait (1264x2780, as Lomiri reports the panel), while the window is landscape | the port (asked: [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P7, "Asked from UTDeck: a landscape X screen"); UTDeck's fallback: a rootful Xwayland of its own for X11 games |
| L4 | with a DualSense every press acts again and again (a D-pad press moves 2-3 lines in Desk Job's menus) | Steam's handling of the DualSense for a Linux game: an Xbox-compatible controller does not repeat in Desk Job, and Tales of Arise (Windows, Steam Input's API through Proton's native ARM64 `lsteamclient`) does not repeat with the DualSense; Desk Job reads controllers only through Steam Input; not FEX's memory order (tested) | to find: in Steam (its DualSense handling over Bluetooth with this kernel, or what it sends a Linux game) |
| L5 | UTDeck's per-game and global settings do not reach a Linux game (`UTDECK_RESOLUTION=1184x540` set on Desk Job's page did nothing) | they act through Wine or `game-run.sh` | UTDeck: the settings that make sense on Linux, through `game-run.sh`; the game's page shows only those |
| L7 | closing the game's card (or its window) did not end Desk Job, and UTDeck then would not start ("application ... is closing. Queuing start" from Lomiri on every tap) | since the window owner, the game's processes belong to UTDeck's app, so Lomiri waits for them before it closes the app; Desk Job took Lomiri's close without quitting, then hung in its own exit on SIGTERM (one thread left, waiting on a lock); a Windows game gets a proper close from Wine (patch 0019) and `game-run.sh`'s clean-up, a Linux game has neither | UTDeck: a close for Linux games in `game-run.sh` (the game's X11 window gone, or the app closed from outside: SIGTERM to the chain, SIGKILL after a wait) |
| L8 | Lomiri crashed (the session restarted, UTDeck and the game ended) after the app switcher was opened over Desk Job; once before, the switcher showed no card at all while the game ran | fullscreen Desk Job minimizes itself when it loses focus (its `video.txt` setting `fullscreen_min_on_focus_loss`, which is SDL's "minimize on focus loss"); when Lomiri then activates the minimized X11 window, qtmir asserts `extraInfo->previousState != Mir::MinimizedState` (`wrappedwindowmanagementpolicy.cpp`, `activate()`) and aborts | UTDeck: `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` for Linux games (a game on the phone has no reason to minimize itself); the port: qtmir must not abort there (asked: [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P13) |
| L9 | UTDeck's hidden library acted on the controller during a Linux game: it started Tales of Arise, then wiliwili, behind Desk Job; two runs at once then left the first game running with the app believing none ran | the app's controller navigation followed only its window being active, and during Desk Job (its X11 window in front, attributed to UTDeck's app) the hidden app kept the controllers open the whole run; the app also never refused a second game | UTDeck: navigation off whenever a game owns the front (app 0.3.76); `Library::play()` refuses a second game while one runs |
| L10 | held sideways on the landscape X screen, Desk Job's borderless fullscreen came up fullscreen in one start of five; otherwise Lomiri's bar stays, the window is 2780x1192 and the game, drawing 2780x1264, makes GPU write faults | the game asks for fullscreen 2 ms after mapping and Mir applies it, then 35 ms later Lomiri requests the restored state: `Stage.qml` applies the app's saved window state when the surface is first drawn unless `window.state` already reads fullscreen (a race) | the port: **fixed** 2026-12-03 (giuliac-ut `cfd0e85`, image `5006d032...`: `mir1-0004`, the main cause, Mir wrote its old copy of the state back over the request; `qtmir-0005`, Lomiri's saved state at the first frame; P14) |
| L11 | in fullscreen Desk Job on the landscape X screen, touch works on the OK button shown at launch, then no menu answers a tap | not UTDeck's: X11 touch is right (UTDeck's `inputtest-x11`: all nine targets, dots under the finger, a trail while dragging), and Desk Job's menus are made for a controller (keyboard and mouse are not supported; touch is used in one scene, writing a name) | none; the touch in that scene to check when a run gets there |
| L6 | the x86 system (`fex-rootfs`) is pushed by hand; the runtime on the phone still has Mesa without X11 | not packaged yet | UTDeck: a runtime release with patches 0009-0012 and X11, and the x86 system as a download the app installs, as the runtime is |

## UTDeck's settings for a Linux game

| Setting | Windows games | Linux game | How |
| --- | --- | --- | --- |
| Wine base (`UTDECK_RUNTIME`) | yes | no | no Wine |
| Launch options (`GAME_ARGS`) | yes | yes | added to the game's command line |
| Resolution (`UTDECK_RESOLUTION`) | Wine's screen-shaped modes | not yet | needs L3's landscape X screen first; then a mode offered to the game, or nothing (the game's own setting) |
| 32-bit translator (`HODLL`) | yes | no | FEX runs the whole program |
| CPU boost (`UTDECK_BOOST`) | yes | yes | `game-run.sh` |
| Pause when locked or behind another app (`UTDECK_PAUSE`) | yes | yes | `game-run.sh`, on the game's processes (FEX and the container's) |
| Fast x87 maths (`FEX_X87REDUCEDPRECISION`) | yes | yes | FEX, as an environment variable (Steam's FEX tool already sets it on) |
| Fill the screen with a smaller window (`UTDECK_FILL`) | Wine | no | for X11 the screen size (L3) and fullscreen do that job |
| Wine log, DLL choices (`WINEDEBUG_GAME`, `GAME_OVERRIDES`) | yes | no | |
| More variables (`GAME_ENV`) | yes | yes | as `UTDECK_LINUX_ENV` does today |
| FEX statistics on the overlay (`UTDECK_FEX_STATS`) | yes | yes | with L2's MangoHud |
| More MangoHud options (`UTDECK_OVERLAY_EXTRA`) | yes | yes | with L2's MangoHud |
| Runs kept (`UTDECK_KEEP_RUNS`) | yes | yes | `game-run.sh` |
| Touch controls (`UTDECK_TOUCH_CONTROLS`) | yes | yes, to try | the uinput pad; a Steam Input game may take it through Steam |
| Overlay and frame limit (global and per game) | yes | yes | L2 |
| Display choices (refresh, `DisplayTiming1`) | yes | yes | port interface, independent of Wine |
| Performance levels and clock profiles (`UTDECK_CLOCKS`, P1's hold) | yes | yes | `game-run.sh`'s "game in front" |
| Controller layout for Wine (padlayout) | yes | no | Steam Input or the game's own SDL |
| X11 or Wayland window | | per game | `UTDECK_LINUX_WINDOW` (already) |
| Steam focus | always | per game | `UTDECK_STEAM_FOCUS` (already) |

## Proposed order (to be decided with the maintainer)

1. **Linux games through `game-run.sh`** (L1, most of L5): `utdeck-linux` hands Steam's chain (the
   FEX tool, the runtime, the game's command) to `game-run.sh`'s Linux mode, extended to run a command
   line, not only an ELF file. Then the state file and "in front" (the start page, one card, the app's
   navigation off during play), the sampler, boost, pausing, the game's scope and P1's hold, the runs'
   logs, Steam focus (moved there from `utdeck-linux`). Checked with Desk Job.
2. **UTDeck's MangoHud for x86-64** (L2): `tools/mangohud-build` for `TARGET=x86_64`, into the x86
   system (Steam's container takes Vulkan layers from the graphics provider); the overlay, frame limit
   and FEX statistics for x86-64 games, with UTDeck's patches (the in-game menu later).
3. **Packaging** (L6): a runtime release with Mesa's X11 and patches 0009-0012 (hidden Steam checked
   once with it), and the x86 system as a download the app installs and updates.
4. **The landscape X screen** (L3), in the port; then UTDeck's resolution setting for X11 games if it
   still makes sense, and fullscreen. If the port cannot, UTDeck's rootful Xwayland for X11 games.
5. **The DualSense's repeats** (L4): what Steam sends a Linux game for a DualSense (its controller logs
   while pressing, Steam Input's settings for the controller); whether Steam's virtual controller, or
   a game's own SDL with Steam Input left out, avoids it.
6. **The game's page for a Linux game** (L5): only the settings that apply, the others hidden.
7. **A round of Linux games**: Desk Job, then others the maintainer owns, x86-64 and ARM64 (with stage
   7.4's runtimes), each with the overlay's numbers.

Exit: a Linux game started from UTDeck's library behaves like a Windows one: UTDeck sees it start and
end, one card, the overlay and limit, the performance hold, pausing, a controller that acts once per
press, the screen's full landscape size.

## Status

- 2026-12-02: opened. Also found: Desk Job's "Use Native Resolution" gives the same GPU fault picture
  (to the game, native is the X screen's portrait 1264x2780), part of L3.
- 2026-12-02: **Step 1 built: Linux games through `game-run.sh`.** `utdeck-linux` now has two phases. Steam
  calls it for a game (`run`/`waitforexitandrun`, an app id): it moves the run into the game's own
  systemd scope (as `utdeck-compat`, stage 6.2), reads the game's `utdeck-env` (`UTDECK_*`, `GAME_ARGS`,
  `GAME_ENV`), adds `GAME_ARGS`, and runs `game-run.sh steam-<appid> <cwd> utdeck-linux --chain VERB
  <command>` with `UTDECK_LINUX_CHAIN=1`. `game-run.sh` takes that as a native program (no Wine; the
  state file, "in front", the sampler, boost, pausing, keep-awake, the performance hold, Steam focus,
  the window owner, Steam's processes on the small cores, the run's logs), and logs the overlay and
  limit as not yet for x86-64 Linux games (step 2). The chain phase clears again what `env.sh` set for
  ARM64 programs (Mesa's paths, MangoHud's ARM64 layer, `MESA_LOADER_DRIVER_OVERRIDE`, GStreamer's
  plugins, Wine's variables), then chooses the runtime, the window and the controllers and starts
  Steam's chain, as before. Its own Steam focus and window owner are gone (`game-run.sh` does both).
  Steam's other verbs, app id 0, or `UTDECK_LINUX_GAME_RUN=0` in the game's `utdeck-env`: the chain
  directly, as before. Both pushed (no game running); to try with Desk Job.
- 2026-12-02: **L7 met**: the previous Desk Job run (started before step 1 was pushed, so on the old route)
  outlived its closed card, and Lomiri held every start of UTDeck as "closing". Stopped with the
  maintainer's OK: SIGTERM, after which the game hung in its exit on a lock (`futex_wait_queue`, one
  thread), then SIGKILL; the chain wound down and Lomiri started UTDeck at once.
- 2026-12-02: **L7's fix built into step 1**: `game-run.sh` watches UTDeck's app process while a Steam Linux
  game runs (its processes joined to the app); once the app is gone (its card closed), the game's
  process tree (found by parent pid, signalled by pid) gets SIGTERM, and what is left 10 s later SIGKILL,
  each logged in the run's log. The tree walk was tried on the PC. Pushed with step 1.
- 2026-12-02: **Step 1 works with Desk Job** (19:59:59, an Xbox-compatible BETOP controller this time): one
  card in the app switcher (the maintainer). From the run's log (`wine/games/steam-1902490-*.log`): the
  game's own scope; the app's id; the performance hold ("held (hold 2), thermal level 1 cpu-max, the clock
  caps lifted"); boost on the scope; keep-awake; Steam focus; hidden Steam's 16 processes on the smallest
  cores and back; the sampler (19 lines); the overlay logged as not yet. `utdeck-linux` logged both
  phases: the scope, game-run.sh, the chain with scout-on-soldier, Steam's controller choice kept, X11
  on `:0`. The game ended normally after 35 s ("CSteam3Client::Shutdown", exit 0). Still 50 GPU write
  faults in the run: the game's `video.txt` holds 1264x2780 again (its "native resolution", since
  19:43), L3.
- 2026-12-02: **Run 2 of step 1 (20:33:22): no card in the app switcher, then a Lomiri crash (L8).** The
  maintainer opened the switcher over the game and saw no card. A read-only watcher of the game's X11
  window then showed, on the next switcher opening: the window resized to 2780x1264 (20:40:07), then
  minimized by the game itself (`WM_STATE` iconic, `_NET_WM_STATE_HIDDEN`, 20:40:14); 3 s later Lomiri
  aborted on qtmir's assert `extraInfo->previousState != Mir::MinimizedState` and restarted. The game
  minimizes itself because its `video.txt` has `fullscreen_min_on_focus_loss` 1 and it ran fullscreen.
  The no-card moment is probably the same self-minimize (not proven). **L7's watcher worked**: UTDeck's
  app ended with the session, and the run's log has "closed: UTDeck's app (pid ...) ended while the game
  ran ... (20:40:17)"; the game ended within 2 s, with no SIGKILL needed. Run 3 (20:40:49): one UTDeck card
  in the switcher; closing it ended the game (it quit by itself on the window's close, 20:41:17), and the
  app stayed.
- 2026-12-02: **L8, UTDeck's side pushed**: `utdeck-linux` sets `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` for
  Linux games (kept when the game's `GAME_ENV` sets it; listed in `utdeck-linux.log`'s environment).
  To try: Desk Job fullscreen, open the app switcher, go back. The port's side is P13.
- 2026-12-02: **L8's UTDeck side works, the missing card does not come from it.** Run 4 (fullscreen, the
  game's window 2780x1192 on the 1264x2780 X screen): the game started with
  `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0`, its window stayed normal (never iconic) through two openings of
  the app switcher, and Lomiri did not crash; still no card in the switcher. Screen frames taken once a
  second with `mirscreencast` (it needs `GLIBC_TUNABLES=glibc.rtld.optional_static_tls=4000000` here, or
  libhybris' linker fails to load) show only the game's broken picture (L3) at those moments, never
  Lomiri's switcher. Both runs without a card had the game fullscreen in a window wider than the X screen;
  the runs with one card are not known to have. Next: try it with a window that fits the screen.
- 2026-12-02: **Run 5: Desk Job's `video.txt` set to 1264x542, windowed** (`coop_fullscreen` 0, the old file kept
  as `video.txt.before-1264x542-20261202`): one card in the app switcher, and a correct, whole picture (the
  maintainer's screenshot, 20:55: the title menu in landscape, Lomiri's top bar shown). The window is
  still 2780x1192 (Lomiri sizes it); the game draws at its 1264x542 setting and stretches that to the
  window, and the kernel logged no GPU fault in the run (the last at 20:53:12, before it started).
  So: L3's broken picture comes from a draw size taller than the window (2780 rows), and a draw size
  that fits is a working stopgap until the landscape X screen (lower detail: about 2.2 times upscaled).
  The missing card goes with the game's fullscreen (the borderless kind, `coop_fullscreen`): both runs
  without a card had it on, this one has it off; why Lomiri drops the card then is still to find.
- 2026-12-02: **Run 5 closed from its card (20:58:02).** The card was the game's window: Desk Job got the
  window's close, quit by itself ("CSteam3Client::Shutdown", exit 0), its scope ended 1 s later, and
  UTDeck's app (started 20:53:18) kept running. The close watcher had nothing to do
  (it acts only when the app itself ends, as after the Lomiri crash at 20:40:17, when it ended the game
  in 2 s). L7 is closed for both ways out: the game's card, and the app going away.
- 2026-12-02: **Step 4's port side and L8's port side done** (giuliac-ut `ee39124`, image `d06696b4...`, on the
  Ace 5 since a boot at 22:32): the X screen follows Lomiri's orientation (2780x1264 sideways, one RandR
  mode), screen-sized X11 windows are made fullscreen, and qtmir no longer aborts on a window that
  minimized itself (P13). Read and checked in UTDeck (see the shared port items, "Checked in UTDeck"
  under P7 and P13). Next: Desk Job at 2780x1264 (its `video.txt` holds 1264x542 from run 5), whether
  the fullscreen game keeps its card, and one Wayland game (qtmir-0004 also places Wayland fullscreen
  windows).
- 2026-12-02: **Desk Job on the landscape X screen.** Windowed (`video.txt` 2780x1264, `coop_fullscreen` 0,
  22:39): a whole picture, the card kept, no GPU fault; the window 2780x1192 under Lomiri's bar (a
  windowed game, so the bar is right). Borderless fullscreen (`coop_fullscreen` 1, 22:43-22:52, three
  starts): the bar stays, the window again 2780x1192 with `_NET_WM_STATE` empty, `_MOTIF_WM_HINTS` "no
  decorations", so the port's screen-sized rule (mir1-0003) did not make it fullscreen; the game draws
  2780x1264 into it: about 400 GPU write faults in the game's context, and one every ~10 s in
  `lomiri-system-compositor`'s (both just past a buffer's end, the L3 pattern). In one start the phone
  was upright when the window appeared (1264x2652, Lomiri's portrait area), then turned. Next: a
  read-only X11 event trace (`xevents.py`: the window's size as the game creates it, its configure
  requests' results, `_NET_WM_STATE` requests) for one start, to see why the rule missed it.
- 2026-12-02: **L9 met: UTDeck's library acted on the controller during Desk Job.** With the Xbox-compatible
  controller, the app started Tales of Arise (`utdeck-play-740130` at 22:54:04, 8 s before that Desk Job
  ended) and, in the next run, wiliwili (22:56:42, 6 s before Desk Job ended). Not the app's log check
  (no problem pattern in Desk Job's logs), and the native focus file is 1 for the whole run. Side effect:
  two `game-run.sh` at once share the app's one state file (`$XDG_RUNTIME_DIR/utdeck/game`): Desk Job's
  run replaced Tales of Arise's and removed it at its end, so Tales of Arise kept running with no state
  file, and the app then saw no game (its controllers open, 12 input devices). Cause still to find.
- 2026-12-02: **Borderless fullscreen worked in one start (22:55:23, traced):** the game creates its window
  at 2780x1264+0+0, maps it, then asks `_NET_WM_STATE_FULLSCREEN` (a client message 2 ms after the map);
  Mir placed it first at 2780x1264+-758+506 (centred by the portrait output), then fullscreen at +0+0.
  The earlier three starts stayed at 2780x1192; the trace of 22:54:08 shows that run's window asking to
  leave fullscreen too, so it had asked for it, and Mir did not apply it. Probably a race between the
  request and Mir's surface creation; one traced failing start is needed for the port.
- 2026-12-02: **L9 measured, then fixed in the app (0.3.76, built, not installed yet).** A read-only watcher of
  the app's open input devices (`/proc/<app>/fd`) through one Desk Job start (23:02:54-23:04:18, D-pad
  only, quit by touch): 12 for the whole run, as before and after it. Read later (with 0.3.76): SDL keeps
  11 event devices open in the app at all times, and the twelfth is the controller, which the app opens
  only while its navigation is on (or its Controllers page is open). So the hidden app's navigation
  stayed on behind the game. Why the hidden window still counted as active is not found (the app is
  Qt Wayland); the fix does not depend on it: `Main.qml`'s navigation binding also needs "no game owns
  the front" (`gameOwnsFront`: a game in front, no problem in its log, Steam not waiting for an answer),
  and `Library::play()` reads the state file and refuses with "A game is still running. End it before
  starting another one." while one runs.
- 2026-12-02: **The fullscreen drop, traced in a failing start (23:03:15):** the game created its window at
  2780x1264+0+0, mapped it, asked for fullscreen 2 ms later; Mir set `_NET_WM_STATE_FULLSCREEN`, placed it
  at +-758+506 then +0+0, and 35 ms later cleared the state and made it 2780x1192. Something in Lomiri
  undid it. A lead to check: Lomiri keeps each app's last window state ("Saved window state is
  fullscreen, using initial window state" was logged when a game window appeared at 22:44:43, the app
  works around the same store for its library window), and the game's window counts as UTDeck's app.
- 2026-12-02: **L9's fix works (app 0.3.76, installed 23:07).** Desk Job (23:08:43-23:10:15), the controller used
  normally, A included: nothing started behind the game (the maintainer); the app held 11 input devices
  during the game (the controller closed: navigation off) and 12 again in the library. Fullscreen was
  dropped again in this start (traced as at 23:03:15: Mir sets it, 35 ms later it is cleared and the window
  made 2780x1192), with 110 GPU write faults in the game's context: L10, next.
- 2026-12-03: **L10 fixed in the port** (giuliac-ut `cfd0e85`, image `5006d032...`, on the Ace 5 since a boot at
  2026-12-02 23:59): Desk Job fullscreen at 2780x1264 in 6 of 6 starts, no GPU fault (the port's test,
  the maintainer playing). The main cause was in Mir, not in Lomiri's QML as UTDeck read it: Mir wrote its
  old copy of the window's state back over the game's fullscreen request while it waited for X replies;
  Lomiri's saved-state race came second. Read and checked in UTDeck (shared port items, "Checked in
  UTDeck: P14's fix"). Desk Job's `video.txt` stays 2780x1264 with `coop_fullscreen` 1.
- 2026-12-03: **Check run after P14** (00:09-00:30): Desk Job fullscreen at once, its card kept in the app
  switcher; Celeste (Wayland, the direct path, the overlay) as before, so qtmir-0004 and qtmir-0005 change
  nothing for Wayland games. New, L11: in Desk Job only the OK button at launch answers touch, no menu
  does afterwards. A centred button answering while nothing else does fits touches mapped wrongly
  (the centre maps to itself under a turn or a swap), but it is not shown yet. Next: UTDeck's new X11 test
  program (`tools/ut-probe/x11/inputtest-x11.c`, ARM64, built by `tools/ut-probe/x11/build.sh`): a
  borderless screen-sized window asking for fullscreen as SDL2 does, nine targets, a dot where X puts
  each touch, every touch, pointer and key event logged.
- 2026-12-03: **L11 is the game, not the touch path.** `inputtest-x11` on the landscape X screen (two runs, the
  maintainer): X offers `xwayland-touch` as a direct touch device (up to 44 touches); every tap landed
  where the finger was (all nine targets, corners and edge middles included: x 52-2737, y 46-1208), and a
  dragged finger left a trail (touch updates arrive), with the right start and end. Desk Job's menus are
  made for a controller: keyboard and mouse are not supported by the game, and its touchscreen use is one
  scene (writing the player's name). The OK button answering at launch fits that (a dialog before the
  game's own menus). Left: the touch in that scene, when a run reaches it.

