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
| L4 | with a DualSense every press acts again and again (a D-pad press moves 2-3 lines in Desk Job's menus) | Steam's handling of the DualSense for a Linux game: an Xbox-compatible controller does not repeat in Desk Job, and Tales of Arise (Windows, Steam Input's API through Proton's native ARM64 `lsteamclient`) does not repeat with the DualSense; Desk Job reads controllers only through Steam Input; not FEX's memory order (tested); not the game's own SDL reading the pad's hidraw node beside Steam (2026-12-06: with SDL's HIDAPI off the presses still repeat) | to find: in Steam (its DualSense handling over Bluetooth with this kernel, or what it sends a Linux game) |
| L5 | UTDeck's per-game and global settings do not reach a Linux game (`UTDECK_RESOLUTION=1184x540` set on Desk Job's page did nothing) | they act through Wine or `game-run.sh` | UTDeck: the settings that make sense on Linux, through `game-run.sh`; the game's page shows only those |
| L7 | closing the game's card (or its window) did not end Desk Job, and UTDeck then would not start ("application ... is closing. Queuing start" from Lomiri on every tap) | since the window owner, the game's processes belong to UTDeck's app, so Lomiri waits for them before it closes the app; Desk Job took Lomiri's close without quitting, then hung in its own exit on SIGTERM (one thread left, waiting on a lock); a Windows game gets a proper close from Wine (patch 0019) and `game-run.sh`'s clean-up, a Linux game has neither | UTDeck: a close for Linux games in `game-run.sh` (the game's X11 window gone, or the app closed from outside: SIGTERM to the chain, SIGKILL after a wait) |
| L8 | Lomiri crashed (the session restarted, UTDeck and the game ended) after the app switcher was opened over Desk Job; once before, the switcher showed no card at all while the game ran | fullscreen Desk Job minimizes itself when it loses focus (its `video.txt` setting `fullscreen_min_on_focus_loss`, which is SDL's "minimize on focus loss"); when Lomiri then activates the minimized X11 window, qtmir asserts `extraInfo->previousState != Mir::MinimizedState` (`wrappedwindowmanagementpolicy.cpp`, `activate()`) and aborts | UTDeck: `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS=0` for Linux games (a game on the phone has no reason to minimize itself); the port: qtmir must not abort there (asked: [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P13) |
| L9 | UTDeck's hidden library acted on the controller during a Linux game: it started Tales of Arise, then wiliwili, behind Desk Job; two runs at once then left the first game running with the app believing none ran | the app's controller navigation followed only its window being active, and during Desk Job (its X11 window in front, attributed to UTDeck's app) the hidden app kept the controllers open the whole run; the app also never refused a second game | UTDeck: navigation off whenever a game owns the front (app 0.3.76); `Library::play()` refuses a second game while one runs |
| L10 | held sideways on the landscape X screen, Desk Job's borderless fullscreen came up fullscreen in one start of five; otherwise Lomiri's bar stays, the window is 2780x1192 and the game, drawing 2780x1264, makes GPU write faults | the game asks for fullscreen 2 ms after mapping and Mir applies it, then 35 ms later Lomiri requests the restored state: `Stage.qml` applies the app's saved window state when the surface is first drawn unless `window.state` already reads fullscreen (a race) | the port: **fixed** 2026-12-03 (giuliac-ut `cfd0e85`, image `5006d032...`: `mir1-0004`, the main cause, Mir wrote its old copy of the state back over the request; `qtmir-0005`, Lomiri's saved state at the first frame; P14) |
| L11 | in fullscreen Desk Job on the landscape X screen, touch works on the OK button shown at launch, then no menu answers a tap | not UTDeck's: X11 touch is right (UTDeck's `inputtest-x11`: all nine targets, dots under the finger, a trail while dragging), and Desk Job's menus are made for a controller (keyboard and mouse are not supported; touch is used in one scene, writing a name) | none; the touch in that scene to check when a run gets there |
| L12 | Desk Job at the full 2780x1264 is GPU-bound: the GPU at its top clock (903 MHz) and 97-99 % busy, 30 fps held, dropping to 22 in heavier scenes, at 8-10 W | the X screen offers one mode, its own size (Xwayland emulates smaller modes only with `wp_viewporter`, which Mir 1.8.3 lacks, port note), so a game's resolution list has nothing smaller | the port: P15 (done 2026-12-03: Xwayland emulates a smaller mode by itself, with modes of the screen's shape, scaled to fit), which Desk Job does not reach: it sets no RandR mode, it only makes its picture smaller (as for the Steam Deck's compositor); so P17 (asked 2026-12-03, [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md)): Xwayland scales a fullscreen window's picture when it is smaller than the window. At 1576x720, unscaled: 30 fps at 5.9-6.2 W against 8-10 W |
| L13 | Goat Simulator's Linux build (OpenGL through zink) runs slower than its 32-bit Windows build: 35 fps at 640x480, 4.2 W | (1) its saved "auto" clock profile (from the Windows build) capped the cores and the GPU, and the biggest core sat at 100 % at its 1939 MHz ceiling; (2) under FEX a Linux game's whole graphics driver (Mesa's GL state tracker, zink and Turnip, all x86-64 code in the x86 system) is emulated with the game, while for a Windows game the Vulkan driver (Turnip) is always ARM64 code, reached through Wine's thunks, and so is DXVK for an x86-64 game (ARM64EC; a 32-bit game's DXVK is emulated, as Goat Simulator's Windows build's is); OpenGL through zink is also the heaviest driver path | to measure: the same run at full speed, with FEX's statistics; then FEX's thunks (its forwarding of GL and Vulkan calls to the phone's ARM64 libraries) as the real cure, if Steam's FEX tool can use them in its container |
| L14 | in Goat Simulator (Linux, X11, fullscreen) the volume buttons do not change the volume | the buttons reach Lomiri (its volume popup shows), but they set the volume of the "multimedia" media role (ayatana-indicator-sound, PulseAudio's stream-restore; the sink itself stays at 100 %), and the game's stream has no role: OpenAL Soft 1.19.1 (Steam's runtime, which the game plays through) blanks `media.role` and `phonon.streamid` on every stream it makes (`prop_filter`, always, no setting), which wins over the `media.role=multimedia` that `PULSE_PROP` gives the game's client; newer OpenAL Soft no longer does it | UTDeck: `utdeck-volume.py`, started by `game-run.sh` for every game: the game's streams without the multimedia role follow that role's volume and mute (**fixed** 2026-12-03, with Goat Simulator) |
| L15 | Goat Simulator (Linux) with the GL thunk is still held by the CPU: 45-50 fps, the biggest core at about 97 %, the GPU at its lowest clock | PhysX (NVIDIA's physics engine, here its CPU part; its GPU part needs CUDA, which only NVIDIA graphics cards have) runs as emulated x86-64 code: its two worker threads (`PxWorker00/01`) take about 97 % of a core each. Not known yet: whether that is work or waiting by spinning. PhysX cannot become ARM64 code: the game ships it as separate x86-64 libraries (`libPhysXLoader.so.1`, `libPhysXCore.so`; as far as known PhysX 2.8, which was never released as source), and its C++ interface does not suit a thunk | to measure: what the workers do (FEX's statistics, a CPU profile); then FEX's per-game settings, mainly its x86 memory-ordering emulation (TSO, costly in multi-threaded code; relaxing it can break a game, so per game and tested), and the threads' placement on the cores |
| L16 | Linux games have no touch controls and no in-game menu (stage 8.2, 8.3): the app hides the "Touch controls" switch for them | the fingers are sorted where they arrive, before the game sees them: for Windows games in UTDeck's Wine (patch 0035), for an X11 game in the port's Xwayland, which does not do it; the menu and the controls are drawn by UTDeck's MangoHud, and the x86 system's x86-64 MangoHud lacks patches 0007-0009, whose variables do not reach Steam's container either | the port (asked 2026-12-03: [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P16): Xwayland sends the fingers on the controls to UTDeck's helper, by the same files and messages as Wine; UTDeck: the helper writes `touch.layout` for it, the x86 MangoHud built with 0007-0009, the variables passed into the container, the menu on for Steam Linux games; then Desk Job by touch; **done 2026-12-06** (P16 in the port, UTDeck's side in stage 8's "Linux games: the menu and the touch controls") |
| L17 | `vkcube` (Ubuntu's, native ARM64 or x86-64 through FEX's Vulkan thunk) cannot create its swapchain on X11: `vkCreateSwapchainKHR` fails, at any window size and with Mesa's linear or buffer image paths, with the runtime's Turnip before and after Mesa 0013; Mesa's software path (`MESA_VK_WSI_DEBUG=sw`) works, and Desk Job uses the DRI3 path fine | to find: which step of the X11 swapchain's DRI3 image creation fails for this program (its format, usage or composite alpha against Desk Job's), and the error code | UTDeck's Mesa (`wsi_common_x11.c`, patches 0009-0011 and 0013), or the port's Xwayland (DRI3) |
| L6 | the x86 system (`fex-rootfs`) is pushed by hand; the runtime on the phone still has Mesa without X11 | not packaged yet | UTDeck: a runtime release with patches 0009-0012 and X11, and the x86 system as a download the app installs, as the runtime is |

## UTDeck's settings for a Linux game

| Setting | Windows games | Linux game | How |
| --- | --- | --- | --- |
| Wine base (`UTDECK_RUNTIME`) | yes | no | no Wine |
| Launch options (`GAME_ARGS`) | yes | yes | added to the game's command line |
| Resolution (`UTDECK_RESOLUTION`) | Wine's screen-shaped modes | no (the game's own list) | the game's own setting: the port's Xwayland lists modes of the screen's shape (P15) and scales a smaller picture to the screen (P17), with UTDeck's Mesa 0013 letting the game make a smaller swapchain (`UTDECK_X11_ANY_EXTENT`, on by default; L12) |
| 32-bit translator (`HODLL`) | yes | no | FEX runs the whole program |
| CPU boost (`UTDECK_BOOST`) | yes | yes | `game-run.sh` |
| Pause when locked or behind another app (`UTDECK_PAUSE`) | yes | yes | `game-run.sh`, on the game's processes (FEX and the container's) |
| Fast x87 maths (`FEX_X87REDUCEDPRECISION`) | yes | yes | FEX, as an environment variable (Steam's FEX tool already sets it on) |
| Fill the screen with a smaller window (`UTDECK_FILL`) | Wine | no | for X11 the screen size (L3) and fullscreen do that job |
| Wine log, DLL choices (`WINEDEBUG_GAME`, `GAME_OVERRIDES`) | yes | no | |
| More variables (`GAME_ENV`) | yes | yes | as `UTDECK_LINUX_ENV` does today |
| FEX statistics on the overlay (`UTDECK_FEX_STATS`) | yes | yes | with L2's MangoHud |
| Graphics driver (`UTDECK_FEX_THUNKS`: FEX's thunks) | no | yes | L13: `utdeck-linux` and `utdeck-linux-thunks` |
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

- 2026-12-03: **Step 2 built and put on the phone, not yet tried.** UTDeck's MangoHud 0.8.4 with its six patches
  for x86-64 (`TARGET=x86_64 tools/mangohud-build/build-mangohud.sh`: native in the same container, X11 and
  Wayland, FEX statistics; it needs `libwayland-client`, `libxkbcommon` and glibc 2.38, all in the x86
  system). `build-x86-system.sh` puts it in place of Ubuntu's MangoHud 0.7.1 (layer
  `VK_LAYER_MANGOHUD_overlay_x86_64`, by its full path). `game-run.sh` gives a Linux game the same overlay
  and limit file as a Windows game (left off, with a log line, while the x86 system still has Ubuntu's
  MangoHud); `utdeck-linux` sets `MANGOHUD=1`, the file and the layer's name after clearing the ARM64
  settings, and shows the display service's timing folder (`/run/utdeck`, which the container replaces)
  to the container read-only (`PRESSURE_VESSEL_FILESYSTEMS_RO`), for the limit on the panel's refresh grid.
  On the phone: the x86 system's MangoHud swapped by hand (Ubuntu's kept in
  `fex-rootfs/ubuntu-mangohud-0.7-backup-20261203`), both scripts pushed (no game running).
- 2026-12-03: **Step 2 works with Desk Job** (00:46:37, overlay full, limit 30, the maintainer: "information on
  MangoHud seems okay"). The run's log: the display service set the panel to 60.08 Hz for the limit
  (30.04 fps), `utdeck-linux` set the x86-64 layer and showed `/run/utdeck` to the container, and the
  x86-64 MangoHud logged inside Steam's container "fps limit on the display's grid: period 16643222 ns"
  (patch 0004 read the timing file), its thermal zone and the phone's battery (patches 0002, 0005, 0006).
  The maintainer's screenshot: "VULKAN 30 fps, 33.3 ms, min 31.3 max 35.4", CPU 26 %, GPU 87 % at
  834 MHz, 72/77 degC, RAM 7.9 GiB, battery 92 %, 8.1 W, placed as on Windows games. No GPU fault. The
  game later fell to 22 fps: the sampler shows the GPU at its top clock and 97-99 % busy, temperatures
  steady (GPU 76-81 degC), so the game's load at 2780x1264, not throttling: L12. Not tried yet: FEX's
  statistics from inside the container, and an OpenGL Linux game (zink) with the overlay.

- 2026-12-03: **FEX's statistics work for Linux games** (01:01:40, `UTDECK_FEX_STATS=1` in Desk Job's advanced
  lines): `FEX_PROFILESTATS=1` reached the container, FEX wrote its counters for each emulated process
  (`/dev/shm/fex-<pid>-stats`, the game's among them: pid 89146), and the x86-64 MangoHud showed them (the
  maintainer: "FEX seems to have very little load", as expected once the game's code is translated). The
  setting is a line to type, not a switch: step 6 (the game's page) should offer it as one.
- 2026-12-03: **Goat Simulator switched to its Linux build** (the maintainer's OK; for an OpenGL Linux game with
  the overlay). Its Linux launch entries have a 32-bit (`Binaries/linux-x86`) and a 64-bit
  (`Binaries/linux-amd64`) build, read from Steam's app data on the phone; Steam starts the 64-bit one.
  Hidden Steam stopped, `set-default.py --app 265930 utdeck-linux`, Steam started: it installed the Linux
  depot (265932) by downloading only 29 MB (the Windows and Linux builds share the game's data), the
  Windows binaries went, both Linux ones came. The Windows prefix (`compatdata/265930/pfx`, its saves)
  stays. Back to Windows: `set-default.py --app 265930 utdeck-proton`.
- 2026-12-03: **Goat Simulator's Linux build runs, slowly (L13).** 01:10:57, overlay full, limit 60: the picture
  right and playable (the maintainer), the overlay's API line reads "ZINK" (MangoHud sits under zink, at
  Vulkan, and names zink's engine). 35 fps at its lowest resolution (640x480), 4.2 W, slower than its
  32-bit Windows build. The run's log: the game's saved `UTDECK_CLOCKS=auto` (set for the Windows build)
  put ceilings on every core and the GPU (policy7 1939200, policy2 1920000, policy5 1075200, policy0
  672000, gpu 629000 kHz) and turned the CPU boost off; the sampler: the biggest core (c7) at 100 % at its
  1939 MHz ceiling, the middle cores 74 %, the GPU 61 % at 231 MHz. So one thread is CPU-bound, at a
  capped clock. Why that thread is so busy: the game and its whole graphics driver run as emulated x86-64
  code (see L13); a Windows game's Vulkan driver is ARM64.
- 2026-12-03: **Goat Simulator at full speed with FEX's statistics** (01:19:48, no clock profile, 640x480): about
  46 fps (35 under the auto profile) at 8.2-8.4 W. The sampler: the biggest core at 97-99 % at its full
  3244 MHz, the middle cores 62-66 %, the GPU 68-72 % busy at its lowest clock (231 MHz). So one emulated
  thread is the limit even unthrottled, and the GPU has room: L13's second part. A screen capture
  (`mirscreencast`) showed MangoHud's FEX lines present: "FEX-2607-76-g37265b1", type Linux64, SIGBUS, SMC
  and soft-float all 0, the JIT's top threads and load empty. The JIT's load counts only the time FEX
  spends translating new code, which is near zero once a game's code is translated; the cost of running
  the translated code (the game and its driver) does not appear there, only as CPU load. New: L14, the
  volume buttons do nothing during this game.

- 2026-12-03: Goat Simulator's picture at 640x480 fits the screen's height (4:3, black at the sides, the
  overlay over the game; the maintainer): what the screen capture showed, turned. Not a problem.
- 2026-12-03: **Step 3, part 1 built locally, not released** (the maintainer: more changes are likely tonight; the
  x86 system as a download and the app's part wait). `PARTS="gpu overlay" build-runtime.sh` on top of the
  last full build: runtime `11.16-20261203` (`build/runtime/utdeck-runtime-11.16-20261203.tar.xz`, 232 MB,
  1.3 GB unpacked) with Mesa 26.3.1 and patches 0000-0007 and 0009-0012 (Turnip `5ab5541c...`, gallium
  `6cd9f5a0...`), zink's GLX in `lib/gpu/glx/` (`15cb813f...`), and the ARM64 MangoHud rebuilt after the
  build script's new x86-64 target (`f33dedbe...`, target aarch64). The phone still runs
  `runtime-11.16-20261201.2` with Turnip and 0012 put in by hand and no `glx/`.
- 2026-12-03: **Runtime `11.16-20261203` installed on the Ace 5** (the maintainer's OK, `runtime-push.sh`, no game
  running): `wine/runtime` points at it, its Turnip (`5ab5541c...`) and GLX (`15cb813f...`) as built, and
  `lib/gpu/glx/` present; `runtime-11.16-20261201.2` kept for going back, `runtime-11.16-20261201`
  removed. The scripts it installs match the repository (`game-run.sh` `2e7b1954...`). Hidden Steam,
  started before the switch, still has the old runtime's libraries loaded until its next start.
- 2026-12-03: **L14's cause found.** With Goat Simulator playing, the volume popup shows (Lomiri gets the
  buttons) but the sound stays. `pactl list sink-inputs`: the game's stream ("Playback Stream",
  application GoatGame) has `media.role = hex:` and `phonon.streamid = hex:` (empty), so stream-restore
  files it by application name at 100 %, outside the "multimedia" role the buttons set; the game's
  client has `media.role = "multimedia"` (from `PULSE_PROP`, which reached the container). The game's
  sound goes through `libopenal.so.1.19.1` (Steam's runtime), whose PulseAudio backend makes every stream
  with a property list that blanks both (`Alc/backends/pulseaudio.c`, lines 1798-1800, 786), and a
  stream's own value wins over its client's. Current OpenAL Soft makes streams without it. Steam's FEX
  tool drops `LD_PRELOAD`, so a library shim in the container is no way in; the fix goes on the phone's
  side.
- 2026-12-03: **L14's fix built: `tools/ut-probe/utdeck-volume.py`.** It runs beside the game (started by
  `game-run.sh`, every game but install scripts; `UTDECK_VOLUME_FOLLOW=0` turns it off), connected to
  PulseAudio through the phone's libpulse. It reads the "multimedia" role's volume and mute from
  stream-restore (the store the buttons write), and gives them to every sound stream of a process in
  game-run.sh's own group (its scope or unit, compared by `/proc/<pid>/cgroup`) that lacks the role,
  then follows each change of the role and each new stream. Never above 100 % (where such a stream plays
  without it) nor above the role. Streams with the role (Wine's) are left to PulseAudio. Tried alone on
  the Ace 5: a short system sound played with `media.role=game` in the helper's group was at the role's
  48 % within 0.4 s, one log line. Added to `runtime-push.sh` and `home-files.sh` (the app's click).
- 2026-12-03: **L14, first try with Goat Simulator: the game's streams took the multimedia volume (48 %), but the
  buttons still did nothing.** Measured with the role volumes logged while the maintainer pressed: with no
  stream of the multimedia role playing, the sound indicator turns the buttons to the "alert" role (the
  ringtone's volume: 40 % went to 14 % and back to 18 %, multimedia unchanged). A paused (corked)
  multimedia stream does not count; one that plays does (a silent file played with the role: multimedia
  48 % to 44 % and back, alert unchanged). So `utdeck-volume.py` now also plays a silent stream with the
  multimedia role (8 kHz mono, 2 s blocks) while it follows at least one of the game's streams, and stops
  it when the last one goes; tried alone on the Ace 5 (started with a test stream, gone 1 s after it). The
  ringtone's volume is left at 18 % by the test presses.
- 2026-12-03: **L14 fixed: the volume buttons work in Goat Simulator** (01:59:35, the maintainer). The run's log:
  the helper started its silent multimedia stream, took the game's stream (role none) at the multimedia
  volume, stopped the silence when the game closed that stream and started it again with the game's next
  one (#38, then #40).
- 2026-12-03: **L13: Goat Simulator directly under FEX, with and without the GL thunk** (`tools/ut-probe/goat-direct.sh
  off|gl`: the game's Linux build run by Steam's FEX on the x86 system, no Steam container, hidden Steam
  running for its Steam login, the port's performance hold as game-run.sh asks it, no CPU boost; MangoHud
  logging every frame, the x86-64 one or, with the thunk, the runtime's ARM64 one; the maintainer playing
  30 s in a busy spot each time). With the thunk the game's process had FEX's `libGL-host.so` and the
  runtime's ARM64 gallium and Turnip, no x86-64 Mesa. The last 32 s of each:

  | | usual (x86-64 Mesa emulated) | GL thunk (ARM64 Mesa) |
  | --- | --- | --- |
  | frames a second (average) | 28.5 | 33.7 |
  | frame time, median / 99th percentile | 33.6 / 57.3 ms | 28.3 / 52.5 ms |
  | CPU load (whole phone) | 51 % | 53 % |
  | GPU load (at 231 MHz) | 38 % | 54 % |

  The maintainer: "smoother than before", 36-40 fps seen on the overlay. So 18 % more frames: the driver's
  share of the main thread, now native. The rest is the game's own emulated code. Both runs lacked
  game-run.sh's CPU boost, which Steam runs have (46 fps in an earlier full-speed run inside Steam, a
  different spot), so the absolute numbers are low and only the comparison counts.

- 2026-12-03: **L13: Desk Job directly under FEX, with and without the Vulkan thunk** (`tools/ut-probe/desk-direct.sh
  off|vk`: as `game/deskjob.sh` starts it, plus scout's `libpng12` by a link; hidden Steam running, the
  performance hold, no CPU boost, no controller (Steam Input only), the title screen's scene untouched
  30 s each; `fexthunk.sh` gained `vk` and `glvk`). With the thunk the game's process had FEX's
  `libvulkan-host.so` and the runtime's ARM64 Turnip, no x86-64 Vulkan loader; FEX noted Vulkan functions
  its thunk does not know (`vkGetPhysicalDeviceQueueFamilyDataGraph...ARM`, `vkCmdSetPrimitiveRestartIndexEXT`),
  with no effect seen. The picture the same (the maintainer). The last 27 s of each:

  | | usual (x86-64 Turnip emulated) | Vulkan thunk (ARM64 Turnip) |
  | --- | --- | --- |
  | frames a second (average) | 23.2 | 27.2 |
  | frame time, median / 99th percentile | 45.6 / 61.5 ms | 41.8 / 61.2 ms |
  | GPU load, clock | 99 %, 903 MHz | 98 %, 903 MHz |
  | CPU load (whole phone) | 27 % | 28 % |

  17 % more frames with the GPU at its top clock either way: probably the emulated driver handing work to
  the GPU later or with gaps. One run each, so a first result. With Goat Simulator's 18 % (GL thunk), the
  thunks are worth having for Steam's Linux games, which run inside Steam's container: the next part.

- 2026-12-03: **L13: what thunks need inside Steam's container** (read only, Desk Job started from UTDeck
  as usual; pressure-vessel's source, steam-runtime-tools `e6f7ced`):
  - Steam's FEX tool (`fex-compat-tool`) already has a switch for thunks (`STEAM_COMPAT_FEX_CONFIG`,
    `ThunksDB_GL:1`, `ThunksDB_Vulkan:1`), sets `FEX_PORTABLE=1` and points FEX's config at its thunk
    libraries. But that switch also writes TSO (FEX's strict x86 memory ordering) and Multiblock as off
    unless they are named. Steam sets `STEAM_COMPAT_FEX_CONFIG` empty for Desk Job and no
    `STEAM_FEX_TSOENABLED`/`STEAM_FEX_MULTIBLOCK`, so FEX runs on its defaults; the tool writes its
    per-game file (`FEX_APP_CONFIG`) only when that variable is not set already.
  - FEX knows the container's library folder (`/usr/lib/pressure-vessel/overrides/lib` is in its list for
    `@PREFIX_LIB@`), so its swap of the game's libGL or libvulkan works there. (Wrong, found in the runs
    below: FEX uses that list only if its root has `usr/lib/x86_64-linux-gnu/`, and in the container it
    has no root, so it looks in the game's folder.)
  - pressure-vessel runs as ARM64 code (`pressure-vessel-arm64`), adds `aarch64-linux-gnu` to the
    container's architectures (the FEX tool's `emulator.json` asks for it) and brings in the phone's own
    ARM64 libraries from `/run/host` (`overrides/lib/aarch64-linux-gnu`: glibc, glvnd, the Vulkan loader,
    xcb, X11; the game's FEX process already loads its glibc from there). Missing: a Vulkan driver. The
    phone's Mesa (24.0.9) has no Vulkan ICD, so `VK_DRIVER_FILES` lists only the x86 system's x86-64 and
    i386 Turnip, which the ARM64 side cannot load.
  - UTDeck's ARM64 Mesa from the runtime (`lib/gpu`) needs only libraries the container already brings in
    from the phone (X11, xcb, wayland-client, zlib, zstd, libstdc++). So it is enough to put its folders
    first on the library path, and Turnip's ARM64 manifest in `VK_DRIVER_FILES`, inside the container.
    (A separate ARM64 graphics provider, `PRESSURE_VESSEL_GRAPHICS_PROVIDER_aarch64_linux_gnu`, which the
    phone's pressure-vessel 0.20261007.0 supports, would need a whole ARM64 system down to glibc: not
    needed.)

  Done (run below): `UTDECK_FEX_THUNKS=gl|vk|glvk` in a game's `utdeck-env`. `utdeck-linux` writes FEX's
  per-game file itself (the thunks; TSO and Multiblock only where Steam set them, as the tool does) and
  puts `utdeck-linux-thunks` right before the game's command. That script runs inside the container,
  puts `lib/gpu` first on the library path, and sets Turnip's manifest, the ARM64 MangoHud's layer folder
  and, for GL, zink. With the overlay on, `VK_LAYER_MANGOHUD_overlay_aarch64` is enabled too.

- 2026-12-03: **L13: Desk Job through Steam with the Vulkan thunk (`UTDECK_FEX_THUNKS=vk`).** Started from
  UTDeck as usual, frame limit off, overlay and FEX's statistics on. Four fixes before it ran as meant, each
  in `docs/lessons-learned.md`:
  1. zink named outright in every mode (`MESA_LOADER_DRIVER_OVERRIDE=zink`): the game's OpenGL context at
     start failed through Mesa's software screen ("drisw") once Vulkan was thunked;
  2. a per-game `ThunksDB.json` in `compatdata/<appid>/fex-emu`, written by `utdeck-linux`, naming the
     container's library paths outright: FEX's own list missed them (see the correction above), so the
     game kept the container's x86-64 Vulkan loader;
  3. and 4. the ARM64 MangoHud's folder in front of `VK_LAYER_PATH`: the loader ignores
     `VK_ADD_LAYER_PATH` when `VK_LAYER_PATH` is set (pressure-vessel sets it), and the runtime's loader
     (1.3.275) does not know `VK_IMPLICIT_LAYER_PATH`.

  With them the game's process had FEX's `libvulkan-host.so`, the runtime's ARM64 Vulkan loader, Turnip and
  MangoHud, and no x86-64 Vulkan driver. It started much faster (the maintainer: "quite a bit faster"). At
  the title screen, untouched (the overlay's fps read by the maintainer; the rest from the run's
  `.sensors`, every sample with the GPU at 95 % or more, about 3 minutes each):

  | | usual (x86-64 Turnip emulated) | Vulkan thunk (ARM64 Turnip) |
  | --- | --- | --- |
  | frames a second (overlay) | 30, falling to 28-29 | 30 |
  | GPU load, clock (average) | 97-98 %, 869 MHz | 97-98 %, 896 MHz |
  | CPU load (whole phone) | 28 % | 27 % |
  | power (whole phone) | 10.18 W | 9.54 W |
  | at the end: skin, GPU | 62 °C, 85 °C | 61 °C, 74 °C |

  The GPU limits both, so the frame rate is about the same; the thunk saves about 0.6 W (6 %) for it,
  and the GPU ran 11 °C cooler. The usual run warmed the GPU until it lowered its own clock (770-834 MHz
  at the end), hence its 28-29 fps. The direct runs' 17 % more frames did not show here: both run at
  about 30, above the direct runs' 23 and 27; not explained yet (the title scene, vsync on through
  Steam with the limit off, or the performance settings UTDeck applies). The usual run hung once at the
  Valve logo before this one (a race, in `docs/lessons-learned.md`; open).

  Next: Goat Simulator through Steam with the GL thunk (`UTDECK_FEX_THUNKS=gl`), where the direct run found
  the CPU to be the limit, so the thunk should show in the frame rate.

- 2026-12-03: **L13: Goat Simulator through Steam with the GL thunk (`UTDECK_FEX_THUNKS=gl`).** Started from
  UTDeck as usual, limit 60, overlay and FEX's statistics on, the same spot untouched; the phone cooled to
  about 45 °C before each run. It worked at the first try (the fixes from Desk Job's runs cover GL too):
  the game's process had FEX's `libGL-host.so`, the phone's glvnd and the runtime's zink, Turnip and
  MangoHud, all ARM64, and no x86-64 graphics driver. The overlay's fps read by the maintainer; the rest
  from the runs' `.sensors` (every sample while the game ran, about 2.5-3.5 minutes each):

  | | usual (x86-64 Mesa emulated) | GL thunk (ARM64 Mesa) |
  | --- | --- | --- |
  | frames a second (overlay) | about 43 | 45-50 |
  | CPU load (whole phone) | 55 % | 55 % |
  | biggest core (c7) | 97 %, 3244 MHz | 97 %, 3244 MHz |
  | GPU load, clock (average) | 60 %, 233 MHz | 64 %, 232 MHz |
  | power (whole phone) | 8.31 W | 8.04 W |
  | CPU temperature at the end | 95 °C | 95 °C |

  The thunk gives about 5-15 % more frames for slightly less power, less than the direct run's 18 %. The
  usual run's 43 fps is well above the 35 of the first run through Steam (2026-12-03 01:10), which still
  had the old "auto" clock profile capping the cores. In both runs the game's process used about three
  cores' worth of time (301 % of one core over 30 s), most of it in PhysX's two worker threads (97 % each,
  which looks like waiting by spinning) and the biggest core sat at about 97 %, so a CPU thread remains the
  limit; the GPU stayed at its lowest clock. Worth keeping on for Goat Simulator.

- 2026-12-03: **Step 6 built: the game's page for a Linux game** (app 0.3.77; installed, and its pages checked by the maintainer on Desk Job, Goat Simulator and a Windows game). The app tells
  a Linux game by Steam's mapping: a game mapped to `utdeck-linux` in Steam's `CompatToolMapping`
  (`config.vdf`, read as `set-default.py` reads it; only that block, nothing of the file kept or shown).
  For such a game the page hides the Wine base, the resolution, the picture scaling, the 32-bit
  translator and "Fill the screen" (their lines stay in the file), and shows a **Graphics driver**
  choice: translated with the game (the default), native for OpenGL, for Vulkan, or both
  (`UTDECK_FEX_THUNKS`). **FEX statistics on the overlay** (`UTDECK_FEX_STATS`) is now a switch for
  every game instead of an advanced line. The last run shows `utdeck-linux.log` instead of
  `utdeck-compat.log`, and the Advanced hint, the Steam Cloud line and the uninstall question no longer
  speak of a Windows folder for a Linux game. Saving checked on Desk Job: saved unchanged, then with
  "OpenGL and Vulkan", the file kept every line in its place (the hidden `HODLL` too) and only the driver
  line became `glvk`. Not done in step 6: the resolution for X11 games (waits
  for L3).

- 2026-12-03: **L12: lower resolutions for X11 games asked from the port (P15).** Read in the port's Xwayland
  (23.2.6): a game's smaller RandR mode is faked per game and shown through `wp_viewporter`, which Mir
  1.8.3 lacks, so only the screen's own mode is offered; and the fake modes are 4:3, 16:10 and 16:9
  sizes, stretched to the output. Three routes weighed with the maintainer: (A) Xwayland scales by
  itself, with screen-shaped modes; (B) `wp_viewporter` in Mir, qtmir and Lomiri; (C) each game's own
  render scale (Desk Job's `video.txt` has none). The maintainer chose A. Also seen in that file: Desk
  Job runs 4x MSAA (`msaa_samples 4`) and vsync (`mat_vsync 1`), the game's own settings, which may
  explain why both thunk runs sat at 30 fps.
- 2026-12-03: **L12 parked** until the port takes up P15 (it is rebuilding Chromium for 120 Hz and hardware
  video decoding first); stage 8.2 resumes meanwhile.
- 2026-12-03: **L16: touch controls and the in-game menu for Linux games asked from the port (P16)** (the
  maintainer: Desk Job's page has no "Touch controls" switch). The finger sorting for an X11 game belongs in the
  port's Xwayland (`xwayland-input.c`, the same file as P15), with the same files and messages as UTDeck's Wine;
  UTDeck's parts (the helper's `touch.layout`, the x86 MangoHud with 0007-0009, the container's variables, the
  menu for Steam Linux games) wait with it.
- 2026-12-03: **L12: P15 done in the port** (giuliac-ut `16a020d`: `xwayland-0005`, Xwayland scales a window in an
  emulated mode itself; `mir1-0005`, Mir keeps a fullscreen X11 window at its game's mode's size), read and
  checked in UTDeck (shared port items, P15, "Checked in UTDeck"); the Ace 5 runs both since a boot at 17:49.
  **What L12 still needs, on UTDeck's side:**
  1. **Desk Job must ask for a smaller mode.** It runs in borderless fullscreen (`video.txt`:
     `setting.fullscreen` 0, `setting.coop_fullscreen` 1), which keeps the desktop's 2780x1264. Exclusive
     fullscreen (SDL2 sets a RandR mode) at a screen-shaped size is the test: in the game's own video menu if
     its resolution list offers the new modes (that list is the first check), else in `video.txt`
     (`setting.fullscreen` 1, `setting.coop_fullscreen` 0, `defaultres` 1576 x 720), the file kept first.
  2. **Seen to scale:** Lomiri's journal reads "XWAYLAND: scaling window ... from 1576x720 to 2780x1264", the
     picture fills the screen in shape, and the kernel logs no GPU fault.
  3. **Measured** at the same spot, 30 s each with the overlay and the sampler, 2780x1264 (flipped, no copy)
     against 1576x720 (two GPU passes a frame while scaled: Present's copy and the scale): frame rate, GPU
     load and clock, power. Desk Job's own 4x MSAA and vsync stay as they are in both.
  4. **The rest:** the overlay and the frame limit while scaled (MangoHud draws into the game's 1576x720 picture,
     which is then scaled up); a 16:9 mode shows with bars; back at 2780x1264 the old path; the name scene's
     touch, when a run reaches it.
  5. **The documents:** the Resolution row of the settings table (the game's own list now has the screen's
     shape), and L12 closed.
- 2026-12-03: **L12 with Desk Job: the new modes are listed, but the picture is not scaled** (the maintainer, every
  display mode of the game: fullscreen, windowed, borderless). Its resolution list offers the four screen-shaped
  sizes; at 1576x720 the game holds 30 fps at **5.9-6.2 W** (8-10 W at 2780x1264), but its picture shows 1:1 in the
  top-left corner, black around it; a 16:9 size the same. Read on the Ace 5 (`tools/ut-probe/x11/xemu.py`, read
  only, the game running at 1576x720): the game's window is `2780x1264+0+0`, `_NET_WM_STATE_FULLSCREEN`, **with no
  `_XWAYLAND_RANDR_EMU_MONITOR_RECTS`**, and Xwayland never logged "scaling window". So Desk Job sets no RandR mode:
  it keeps a screen-sized window and only makes its Vulkan picture (the swapchain) smaller, which X copies 1:1
  into the window's corner. That is how a game behaves when it expects the compositor to scale (the Steam Deck's
  gamescope does). P15 scales a game that sets a mode, as asked, so it is right but not reached by this game.
  Proposed to the maintainer: where to scale a picture smaller than its window (the port's Xwayland, as a P15
  follow-up; UTDeck's Mesa; or a Vulkan layer of UTDeck's).
- 2026-12-03: **L12: P17 asked from the port** (the maintainer chose the port's Xwayland over UTDeck's Mesa or a
  Vulkan layer of UTDeck's): when a fullscreen window keeps presenting a picture smaller than itself at 0,0,
  Xwayland scales it to the output with P15's scaling, input unchanged (the window is the screen's size). UTDeck's
  test plan is in P17.
- 2026-12-03: **L12: P17 done in the port** (giuliac-ut `3c5668b`, `xwayland-0006`, live-tested with a test client
  presenting 1576x720 and 1920x1080 frames into a fullscreen 2780x1264 window: scaled, bars kept, flips before and
  after, input unmapped), **and the port found why Desk Job still showed its picture in the corner: its swapchain
  is the window's size** (six 2780x1264 images, every frame flipped), because UTDeck's Mesa offered X11 surfaces
  only the window's size (`x11_surface_get_capabilities()`: currentExtent, minImageExtent and maxImageExtent all
  the window's). Asked from UTDeck (shared port items, P17, "Found with Desk Job"): a Mesa patch for X11 on
  Xwayland.
- 2026-12-03: **Mesa patch 0013 built** (`tools/mesa-build/patches-26.3/`, "vulkan/wsi/x11: a swapchain smaller than
  its window on Xwayland"): on Xwayland only, minImageExtent 1x1 (maxImageExtent and currentExtent stay the
  window's); a swapchain no larger than its window is not `VK_SUBOPTIMAL_KHR` at creation nor on Present's
  configure notify (only a window smaller than the swapchain counts); `UTDECK_X11_ANY_EXTENT=1` leaves currentExtent
  undefined, as Mesa's Wayland surface does, for a game that takes currentExtent; and each swapchain made on
  Xwayland is logged once ("MESA: info: UTDeck: X11 swapchain WxH for a WxH window (Xwayland)") in the run's log.
  The first try with Desk Job tells which case it is: a 1576x720 swapchain with the caps alone, or 2780x1264
  (it takes currentExtent), then the switch.
- 2026-12-03: **Mesa 0013, first try with Desk Job: still in the corner.** The run's log: "X11 swapchain 2780x1264
  for a 2780x1264 window", so the game takes currentExtent, the port's case 3. Also found: the window went from
  2780x1192 to fullscreen 2780x1264 after the game made a 2780x1192 swapchain, and the first version's rule (only a
  window smaller than the swapchain is suboptimal) let the game keep it, which Xwayland then scaled with thin bars
  ("presented 2780x1192 to 2780x1192 at 0,36"). Fixed in 0013: on Xwayland a change of the window's size is
  suboptimal again (as everywhere), only a swapchain made smaller than an unchanged window is not.
- 2026-12-03: **L12 works: Desk Job at 1576x720 fills the screen** (the maintainer; `UTDECK_X11_ANY_EXTENT=1` in its
  `utdeck-env`, the corrected 0013 in the runtime's Turnip, the Vulkan thunk, limit 30, overlay full). The run's log:
  "X11 swapchain 1576x720 for a 2780x1264 window (Xwayland)"; Lomiri's journal: "XWAYLAND: scaling window 0x40001a
  presented 1576x720 to 2780x1264 at 0,0 of 2780x1264"; no GPU fault. The sampler, in the game: the GPU about 70 %
  busy at 500-580 MHz (97-99 % at its top 903 MHz at 2780x1264), the whole run 6.2 W on average (8-10 W at
  2780x1264), skin about 46 degC, at the same 30 fps. Left:
  - `UTDECK_X11_ANY_EXTENT` is a line to type: either a default for Linux games on X11 (after checking that another
    X11 Vulkan program and an OpenGL one through zink still make a window-sized swapchain and flip), or a switch
    on the game's page;
  - Mesa 0013 in the x86 system's x86-64 Mesa too (games without the Vulkan thunk), and in the runtime's release;
  - a 16:9 size with bars, and back at 2780x1264 flipped again, with this game.
- 2026-12-03: **The switch as a default, check 1: another X11 Vulkan program** (`vkcube`, before the switch becomes
  the default). Ubuntu 24.04's arm64 `vkcube` (vulkan-tools 1.3.275, only the binary, in `utdeck-probe/input/`), run
  natively with the runtime's loader and Turnip on `:0`: with `UTDECK_X11_ANY_EXTENT=1` it made "X11 swapchain
  500x500 for a 500x500 window" (it takes its window's size when the surface leaves the size open), and after
  Lomiri resized its window, a new one at the new size ("1264x2652 for a 1264x2652 window"): a resize still makes
  a program rebuild, as 0013's corrected rule meant. **Found on the way, older than 0013 and not from the switch:**
  `vkcube` cannot create its swapchain on X11's DRI3 path (`vkCreateSwapchainKHR` fails right after Mesa's log
  line, `cube.c:1369`), natively and through FEX's Vulkan thunk (x86-64 `vkcube`), with the switch on or off, at
  500x500, 1024x512 and 1000x600, with `MESA_VK_WSI_DEBUG=linear` or `buffer`, and with the runtime's Turnip from
  before 0013 too; only Mesa's software path (`MESA_VK_WSI_DEBUG=sw`, MIT-SHM copies) works. Desk Job uses the DRI3
  path fine. Open as **L17** (the error code and the step of image creation that fails, to find).
- 2026-12-03: **The switch as a default, check 2: Goat Simulator (OpenGL through zink) broke** (the maintainer's
  screenshot: a slice of the picture at the right, the rest the overlay, about 2.6 times its size). The log: "X11
  swapchain 640x480 for a 2780x1264 window", Xwayland "presented 640x480 to 1685x1264 at 547,0": zink takes its
  window's size from `currentExtent` alone on X11, so with the switch it kept the 640x480 of the window as first
  made (lessons-learned). Mesa 0013 changed: the switch leaves `currentExtent` undefined only for an instance whose
  engine is not "mesa zink" (zink's own instance), so the game's own Vulkan gets it and zink does not. Rebuilding;
  then Goat Simulator again with the switch.
- 2026-12-03: **Check 2 passed with the zink exception** (Mesa 0013 rebuilt, `feb7bd5d...` in the runtime's Turnip;
  Goat Simulator with the switch still on): its picture as always (the maintainer), and the log follows the window:
  "640x480 for a 640x480 window", then "2780x1264 for a 2780x1264 window" once it went fullscreen; Xwayland scaled
  nothing; no GPU fault.
- 2026-12-03: **Check 3 passed: Desk Job's three sizes in one run** (the maintainer: all three work). The log and
  Xwayland's journal, in the order switched: 1576x720 (scaled to the whole screen), 1920x1080 ("to 2247x1264 at
  266,0": bars at the sides), 2780x1264 (a 2780x1264 swapchain, "no longer scaling": flipped again), 1576x720
  (scaled again); a new swapchain at each change; no GPU fault.
- 2026-12-03: **`UTDECK_X11_ANY_EXTENT=1` is the default for Linux games on X11** (`utdeck-linux`, in the X11 branch,
  kept where a game's `utdeck-env` sets it; listed in `utdeck-linux.log`'s environment). The hand-added lines taken
  out of Desk Job's and Goat Simulator's `utdeck-env`; Desk Job again at 1576x720 on the default alone: "env:
  UTDECK_X11_ANY_EXTENT=1", "X11 swapchain 1576x720 for a 2780x1264 window", scaled to the whole screen (the
  maintainer). **L12 done** for Linux games using the Vulkan thunk. Left: Mesa 0013 in the x86 system's x86-64 Mesa
  (Linux games without the thunk), and in the next runtime release (its Turnip rebuilt); L17 (`vkcube`), open.
- 2026-12-03: **L6, the x86 system as a download in the app** (for the first alpha; it was pushed by hand until
  now, and `utdeck-linux` stops without it). Built: the x86 system again (`build-x86-system.sh`, with the x86-64
  Mesa now carrying patch 0013 and the x86-64 MangoHud 0001-0009); `get-runtime.sh x86 [FILE]`: runtimes.list's
  `x86 VERSION SHA256 URL` (`utdeck-x86-system-VERSION.tar.zst`, about 430 MB, 1.6 GB unpacked), checked, unpacked
  beside the current one, swapped in as `fex-rootfs/Ubuntu_24_04` (the path everything uses), the one it replaces
  kept as `Ubuntu_24_04.prev`; refused while a Linux game uses it, and with less than 2.5 GB free. The app's
  Settings, under Wine, list it as "x86 system (Linux games)" with its version (`UTDECK-BUILD-INFO`'s first line),
  a Download button where it is missing and Update where the list names a newer one; a Linux game's page says
  when it is missing. Since app 0.3.79 the click also carries `utdeck-linux` itself.
- 2026-12-03: **The x86 system `20261204` installed through `get-runtime.sh x86`** (pushed, `62bedbd4...`, 427 MB, 1.6 GB
  unpacked; the old one kept as `Ubuntu_24_04.prev`) and checked (the maintainer): Desk Job (Vulkan thunk) at 1576x720
  filling the screen; Goat Simulator with "Translated with the game" (no thunk: the x86-64 Mesa with 0013 and the
  x86-64 MangoHud 0001-0009): its swapchain followed the window (640x480, then 2780x1264), the overlay and the frame
  limit on the display's grid; no GPU fault.
- 2026-12-06: **L16 done** (stage 8, [stage8-roadmap.md](stage8-roadmap.md), "Linux games: the menu and the touch
  controls"): the in-game menu (Home, or the touch button) and the touch controls in Steam Linux games, the fingers
  sorted by the port's Xwayland (P16, giuliac-ut `1acafbc`); Desk Job played by touch on the Ace 5 (app 0.3.97). On
  the way: the game's SDL took the touch panel for a joystick inside Steam's container; `utdeck-linux` hides touch
  screens from it.
