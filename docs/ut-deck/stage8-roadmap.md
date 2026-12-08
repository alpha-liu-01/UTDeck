# Stage 8: touch controls and the in-game menu

Planned 2026-12-02, while stage 7.3 waits for the port's X11 work (P7). The goal and the first ideas are in
[feasibility-and-roadmap.md](feasibility-and-roadmap.md) (stage 8, and "Touch, in a driver that has
none"); this file is the plan against what UTDeck has now.

**Goal:** games are playable with touch only, and a menu works during a game.

**Exit (from the general roadmap, with the menu made concrete):** a game that needs a mouse in its
launcher and a gamepad in game is played on the OnePlus Ace 5 with touch only; the in-game menu opens with
the controller's Home button and with a touch, and each of its items works while the game runs.

Terms used here:
- *virtual controller* = a gamepad that exists only in software; games see it like a real one.
- *uinput* = the kernel's way for a program to create such a device (`/dev/uinput`); every program then
  sees it, as it sees a pad plugged in.
- *layer* = a library the Vulkan loader puts between a game and the driver; it can draw into the game's
  own picture. UTDeck's overlay (MangoHud) is one.
- *grab* (`EVIOCGRAB`) = a program takes an input device for itself; nobody else gets its events until it
  lets go.
- *hfd-service* = Ubuntu Touch's vibration service (`com.lomiri.hfd`).

## What changed since stage 8 was written (2026-11-17 to 11-23)

| Then | Now (read 2026-12-02 on the Ace 5 unless said) |
| --- | --- |
| `/dev/uinput` is closed to apps (stone: `root:3011`), so a virtual controller has to come from inside Wine | **open on the Ace 5**: `root:plugdev 0660`, and phablet is in `plugdev` (written successfully); open on the Nothing Phone (1) too; still closed on stone |
| stone is the test device for this stage | the Ace 5 is UTDeck's main phone since stage 6; stone has no uinput |
| the controls and menu drawn by "a UTDeck Vulkan layer", to be written | UTDeck already ships a Vulkan layer in every game: its MangoHud build (6 patches), which draws with Dear ImGui (a small drawing toolkit for overlays). Every UTDeck game reaches it: Direct3D 8-11 through DXVK, 12 through VKD3D-Proton, OpenGL through zink, Vulkan directly, and native programs through UTDeck's Mesa (wiliwili, stage 7.2). It rereads its config file when the file changes (inotify), so frame limit and overlay can change during a game |
| Windows games only | stage 7 adds native Linux ARM64 programs and x86-64 Linux games (FEX) |
| haptics "as Dolphin does" | `hfd-service` runs, with `vibrate`, `vibratePattern` and `rumble` on `com.lomiri.hfd.Vibrator`; its policy lets any user call it |
| touch: "the first finger is the mouse" | Wine patches (the default base's numbers) 0002 (first finger as mouse), 0025 (a finger's motion at each touch frame), 0026 (raw mouse motion without Lomiri's missing relative pointer) |
| controllers | stage 4.4 and 6.1: real pads through SDL on the kernel's input devices (patch 0030), PlayStation and Nintendo pads also as an Xbox 360 pad (0028), Steam's virtual pad followed (0029) |
| the Home button during a game: "nothing for now (stage 5's in-game menu)" (4.8) | still nothing |
| quitting a game | the game's own menu, or closing it in Lomiri's app spread (patch 0019 reports the close); the app's "End the game" only shows when a start failed |
| no on-screen keyboard in games | the same: Lomiri (Mir 1) offers Wine no text-input protocol |

## Proposed design

```mermaid
flowchart LR
    touch["touchscreen"] --> lomiri["Lomiri"]
    lomiri -->|wl_touch| wine["Wine's Wayland driver<br/>(patch: touch routing)"]
    pads["real pads<br/>/dev/input"] --> helper
    wine -->|"touches on a control"| state[("shared state<br/>layout, pressed, menu")]
    helper["utdeck-input<br/>(one per game run)"] <--> state
    helper -->|uinput| vpad["virtual pad + keyboard"]
    vpad --> game["the game"]
    pads -.->|"grabbed while the menu is open"| game
    state --> layer["UTDeck's MangoHud<br/>controls, menu, keyboard"]
    layer --> picture["the game's picture"]
    helper -->|rumble| hfd["hfd-service"]
    helper -->|menu actions| actions["frame limit, overlay,<br/>performance level, quit"]
```

1. **Touches are sorted in Wine's Wayland driver, where they already arrive.** A finger that goes down on
   a touch control belongs to that control until it lifts; every other finger stays the mouse, as today.
   Reading the touchscreen from `/dev/input` instead (the old design) would see each touch twice (Wine
   would still get it from Lomiri) and would compete with Lomiri's edge gestures.
2. **A small helper per game run, `utdeck-input`** (started by `game-run.sh`, ending with the game):
   - makes the **virtual pad** through uinput (an Xbox 360-style pad with rumble) and feeds it from the
     touch controls; Wine reads it as it reads a real pad (patch 0030), and so would a native or FEX
     program;
   - reads the real pads' **Home button** to open the menu, and **grabs** the real pads while the menu
     is open, so the game gets no input then, whatever kind of program it is;
   - passes the pads' rumble to **hfd-service** when the game is played by touch (the phone vibrates);
   - carries out the **menu's actions**.
3. **The drawing in UTDeck's MangoHud**, as new patches: the touch controls (from a layout file, with
   pressed state), the menu, and the on-screen keyboard. The helper, the Wine patch and the layer share
   one small state file in memory (`$XDG_RUNTIME_DIR`, one per game run).
4. **The menu does not stop the game.** The layer draws only when the game presents a frame, so a stopped
   game would freeze its menu too. As on the Steam Deck, the game keeps running and gets no input while
   the menu is open; to really pause, "Back to the library" uses the pause UTDeck already has (the game is
   stopped while the library is in front).

## Steps (proposed order)

| Step | What | Test |
| --- | --- | --- |
| **8.1 The helper and the virtual pad** | `utdeck-input` with a uinput pad; a test feed (no touch yet); its rumble to hfd-service; Wine's pad settings (0028's layouts) for it; uinput's absence handled (stone: no virtual pad, a log line) | a game sees "the UTDeck pad" beside a real one; rumble reaches the motor |
| **8.2 The in-game menu** | the Home button (Guide, PS, Home) opens it, a second press or B closes it; real pads grabbed while open; drawn by MangoHud; items: Resume, Quit the game (as a close from Lomiri, then forced after a wait), Frame limit and Overlay (rewrite the overlay file, MangoHud rereads it), Performance level (the port's `Performance1` hold, live), Back to the library | each item during a game, with a controller |
| **8.3 Touch controls** | Wine's touch routing; the layout file (a default Xbox-style layout: two sticks, D-pad, four face buttons, shoulders and triggers, Start, Select, and the menu button); drawn by the layer; per-game on or off in the app; opening the menu by touch (its own button on the layout) | a gamepad game played by touch |
| **8.4 Editing the layout** | an edit mode in the menu: move, resize, opacity, hide; saved per game, with a reset | a layout changed in game and kept at the next start |
| **8.5 Trackpad mode** | an option per game: a finger moves the mouse by relative motion (patch 0026) instead of jumping to where it touches, for games that turn the camera with the mouse; touch as a mouse otherwise stays as it is (0002, 0025) | a mouse-look game by touch |
| **8.6 Keys on screen** | single keys bound to buttons of the touch layout (for what a controller does not cover: a map key, a quick save), typed through a uinput keyboard (Lomiri then sends the keys to the game's window as from a real keyboard, so it works for every kind of program); bound in the layout's edit mode; and a full on-screen keyboard from the menu, for the rare text field | a game's extra key played from a screen button; a name typed into a game |
| **8.7 Steam Input, way B (research)** | the stand-in window on hidden Steam's screen, marked with the game's app ID, so Steam applies the game's layout (feasibility-and-roadmap.md, stage 8); with uinput on the Ace 5, Steam makes its virtual pad there | Ys IX with Steam's layout  **Done 2026-12-06** (built in stage 4.4 as Steam focus, checked with Ys IX: see "8.7" below) |
| **8.8 Steam's own interface** (added 2026-12-06) | a "Steam" button beside Settings on the library's main page, usable at any moment: Steam's window (its desktop interface and Big Picture) shown on the phone, drawn by the GPU, worked by touch, a controller and UTDeck's touch controls; hidden again with the same button; during a game Steam's web view stays frozen and out of RAM as today | the store, a game's page and Big Picture used by touch and by controller, smooth; a game started and played after it; Steam's memory back down during the game |

8.1 comes first because the menu and the touch controls both stand on the helper. The menu (8.2) comes
before touch controls: it is useful at once with a controller, and touch editing (8.4) lives in it.

## The maintainer's answers (2026-12-02)

1. **The virtual pad through uinput.**
2. **The test device: the OnePlus Ace 5.**
3. **The menu by touch: a small button that shows only after a tap on the screen** (hidden otherwise, so
   it never covers the game).
4. **The menu's items:** no screenshot, volume or brightness. **No more "touch as a mouse"** than there is;
   a **trackpad mode** is useful as an option (8.5). Besides a full on-screen keyboard (rarely needed in
   games), **single keys bound to buttons on the screen** (8.6), for what a controller cannot cover.
5. **Touch already works in native Linux programs** (wiliwili, stage 7.2: they handle it themselves).

8.1 started the same day.

## Questions for the maintainer (as asked)

1. **The virtual pad through uinput (the Ace 5, the Nothing Phone (1)), or inside Wine (every phone,
   Windows games only)?** Proposed: uinput. It also serves native and FEX programs, Lomiri would carry the
   on-screen keyboard the same way, and the Ace 5 is the main phone; stone (no uinput) would get the menu
   and touch as a mouse but no touch gamepad, unless its port opens uinput (a udev rule there).
2. **The test device:** the old note made stone this stage's test device (the BETOP T6 was unreliable on
   the Nothing Phone (1)). Proposed: the Ace 5, with stone checked for the parts that do not need uinput.
3. **What opens the menu by touch:** a small button on the touch layout (proposed), or a gesture such as
   a three-finger tap (no button on screen, but easy to trigger by accident and close to Lomiri's own
   gestures).
4. **The menu's items:** the list in 8.2 is a proposal; screenshots, volume or brightness could be added.
5. **Native and x86 Linux programs:** the helper's pad, menu and keyboard work for them, but touch
   controls need Wine's touch routing, which they do not have. Proposed: they keep their own touch
   handling (wiliwili has it) in stage 8; touch controls for them later, if a game needs it.

## To check before building

- **Lomiri and new input devices:** whether a uinput keyboard or pad makes Lomiri change its mode (some
  shells switch to a desktop layout when a keyboard appears) or show a notification; whether Lomiri gives
  a uinput keyboard's keys to the focused game window.
- **hfd-service's `rumble(ii)`:** what its two numbers mean (strength and duration, or duration and
  repeat), from its source.
- **The Home button:** whether Lomiri or the Bluetooth stack already uses it (a PS button may wake or
  turn on things).
- **Lomiri's edge gestures** against controls placed near the edges (the default layout keeps a margin).
- **K3:** a controller connected while a game runs (3.S, 4.4). In stage 6.8's long pause test on the Ace
  5, a pad turned on while the game was paused did not respond at first and worked again later; to check
  properly with 8.1's helper running.
- **x86-64 Linux games (stage 7.3):** UTDeck's MangoHud is ARM64 code and cannot load into them; their
  menu and controls would need an x86-64 build of it in the x86 system.
- **The menu's frame rate:** it is drawn when the game presents, so at a game's 30 fps the menu runs at
  30 fps too; a game that hangs leaves the menu frozen (Lomiri's app spread still closes it).

## Status

- 2026-12-02: planned (this file), while 7.3 waits for P7.
- 2026-12-02: the maintainer's answers (above); 8.5 is now the trackpad mode only, 8.6 keys on screen
  with the full keyboard; 8.1 started.
- 2026-12-02: **8.1 begun: `tools/ut-probe/utdeck-input.py`** (`run`, `send`, `rumble-test`). The pad: uinput,
  Microsoft's Xbox 360 identity (USB, 045e:028e, version 0x0114) with the buttons, axes and ranges the
  kernel's Xbox driver (xpad) reports, named "UTDeck virtual pad", rumble (`FF_RUMBLE`, up to 16 effects).
  Only Python's standard library (uinput through `ioctl`; the structures checked against the kernel's
  sizes) and GLib's D-Bus binding: `python3-evdev` is on the Ace 5's image, but nothing says every Ubuntu
  Touch image has it. Test commands through a pipe (`$XDG_RUNTIME_DIR/utdeck-input/cmd`).
  - **hfd-service** (its source, `ubports/development/core/hfd-service`, 2026-10-28): `vibrate(ms)` runs
    the motor that long (1 ms to 60 s); `rumble(ms, repeat)` is that on-time and the same off-time,
    repeated (up to 1 s and 60 times); `vibratePattern` takes on/off times. **No strength**: a game's
    rumble becomes on or off above a threshold (`UTDECK_RUMBLE_MIN`, 4096 of 65535); strength could come
    later from on/off patterns. Calls on `/com/lomiri/hfd` follow the user's vibration setting
    (`callIfVibrateAllowed`); `/com/lomiri/hfd/privileged` does not, and is not used. Any user may call it
    (its D-Bus policy).
  - **To find out in the first test: when the pad must exist.** For a game that uses Steam Input (Stray,
    Ys IX), Steam takes the real pads it sees and gives the game its own virtual pad (Wine patch 0029
    follows that), with the list of pads to ignore made when Steam launches the game. A pad that appears
    after the launch (the helper started by `game-run.sh`) would then reach the game twice, directly and
    through Steam's copy. If so, the pad has to exist before Steam launches the game (made by
    `steam-game.sh`, or for as long as UTDeck runs).
- 2026-12-02: **the virtual pad on the Ace 5**: the helper (in a test folder, `utdeck-probe/input`, started as
  a user unit) made "UTDeck virtual pad" as `/dev/input/event10` (`root:android_input 0660`, phablet is
  in `android_input`, so games can open it), with the kernel's input boost (`cpufreq`) and the vendor's
  `oplus_keyevent_notifier` attached as to any input device. Lomiri showed nothing, as with a real pad
  (the maintainer). The rumble test (a 500 ms `FF_RUMBLE` effect played on the pad, as a game does)
  reached hfd-service and the motor ran (the maintainer); hfd-service writes nothing to its log for it.
- 2026-12-02: **a game played by the virtual pad: Celeste** (no Steam Input; the real controller off; the
  helper started before the game). `game-run.sh` saw it as `"Xbox 360 Controller"
  (030013915e0400008e02000014010000): SDL's layout fits`, the GUID carrying the pad's 045e:028e and
  version 0x0114. From the PC (`utdeck-input.py send`): A took the title screen to the main menu, and the
  D-pad down then the left stick down moved the selection two places (screenshots). So buttons, the hat
  and a stick reach a Windows game through Wine's SDL path (patch 0030) as from a real Xbox 360 pad.
- 2026-12-02: **Steam Input with the virtual pad: Stray** (Steam Input, the real controller off). Steam's
  ignore list for the game (`SDL_GAMECONTROLLER_IGNORE_DEVICES`) is not the pads present at the launch but
  every controller model Steam knows, several hundred IDs, and it **includes 0x045e/0x028e**, the virtual
  pad's: so in a Steam Input game the game never reads the pad directly, whenever the pad appears, and no
  press can arrive twice. Steam itself takes the pad as a real controller and feeds its own virtual pad
  (28de:11ff) from it: one A on the title screen chose "START GAME" (one step, "SELECT SAVE"), and after
  the helper was restarted during the game (the pad gone and made again), one B went back one screen (no
  Quit prompt, which a second B would have opened), still with a single Steam pad. **So the pad does not
  have to exist before Steam launches a game**: the helper can be started by `game-run.sh` with the game,
  as planned. Steam's layout for the game should apply to the virtual pad as to a real one (not checked:
  no remapped game tried).
- 2026-12-02: **8.1 in `game-run.sh`.** A game whose `utdeck-env` has `UTDECK_TOUCH_CONTROLS=1` (off by
  default; no switch in the app until 8.3, and the app keeps keys it does not show) gets the helper:
  `utdeck-input.py run --parent <game-run.sh> --log <the run's .log>` (lines "input: ..."), started next to
  the pause and keep-awake helpers, killed right after the game ends so the pad goes with it, and ending by
  itself if `game-run.sh` dies. Only for such games, because for the others the pad would be a second
  controller, which a game may take as its first. The helper is in `runtime-push.sh`'s and `home-files.sh`'s
  lists. Pushed to the Ace 5 (the maintainer's OK); Celeste's `utdeck-env` (new, it had none) holds the key
  for the rumble test.
- 2026-12-02: **the phone kept vibrating** in the first rumble test in a game (Celeste, a few menu presses
  sent through the pad); the helper was stopped and a 1 ms `vibrate` cut what hfd-service still ran
  (lessons-learned). Fixed: hfd-service is asked only for 120 ms pieces while an effect plays above the
  threshold, a stop or a zero strength cuts the motor with a 1 ms `vibrate`, an effect with no news from
  the game for 5 s stops (`UTDECK_RUMBLE_CAP_S`; SDL sends a lasting rumble again every 2 s), and each start
  and stop is logged ("input: ... rumble: on (strength N of 65535)", "rumble: off"). Checked without a
  game the way SDL rumbles (a 65 s effect played, then given zero strength a second later): the log said
  on, then off a second later, and the motor ran about one second (the maintainer). Put in place for games.
  Also seen in that run: `game-run.sh`'s pad check (`padlayout`) ran before the helper had made the pad,
  so the run log listed no pad: to order in 8.1.
- 2026-12-02: **rumble from a game, after the fix**: Celeste driven through the pad into a level; a menu press
  and a dash each gave one short buzz and nothing longer (the maintainer), logged as "rumble: on (strength
  26214 of 65535)" and "(strength 9830 ...)", each off within the same second. When the game was closed
  the pad went at once ("virtual pad down", the same second as the game's end). The 5 s cap's line now
  shows only for an effect still above the threshold (it had also named a silent one).
- 2026-12-02: **the helper starts before the controllers are looked at**, and `game-run.sh` waits for the pad
  (up to 2 s), so a game that looks for controllers only once at its start finds it: in Celeste's next run
  the log reads "input: ... virtual pad up" before `padlayout: "Xbox 360 Controller" ... SDL's layout fits`.
  **8.1 done** on the Ace 5: the pad (buttons, D-pad, sticks; triggers not pressed in a game yet), Steam
  Input games through Steam's own pad, rumble to the motor, the helper's life tied to the game's. Left on
  the phone: the test folder `utdeck-probe/input` (the first copy, the SDL-style rumble test, its log) and
  Celeste's `utdeck-env` with `UTDECK_TOUCH_CONTROLS=1`.
- 2026-12-02: **8.2 planned** (the section below); answers: menu changes kept for the game, the panel a third
  of the width on the left.
- 2026-12-02: **check 1 (Home during a game), Celeste through Steam, a genuine DualSense over Bluetooth** (a
  first try with another pad stopped: it has no PS button). The press reached the pad's event node
  (`BTN_MODE`) and Steam: while it was held, Steam switched the pad to its Guide chord layout (`chord_ps4.vdf`,
  Steam's layout for Guide plus another button) and back on release, and its log reads "Guide button sent
  to JS" (to its hidden interface). Nothing showed on screen and Celeste went on normally. What this means
  for the grab: see "Found in check 1" above. Stray still to try.
- 2026-12-02: **the DualSense's touchpad shrank the game's picture.** Touching it during Celeste left the game
  as a smaller window over the wallpaper (the maintainer's screenshot). The touchpad is its own input node,
  which udev marks as an external touchpad (`ID_INPUT_TOUCHPAD=1`), so Lomiri moves its pointer with it.
  Lomiri's usage mode is `Staged` (phone), so it is not the switch to desktop mode. **Not a problem:** it
  happens only while the pointer sits in the screen's bottom right corner (Lomiri's corner action), and
  everything is normal again once the pointer leaves it (the maintainer). Left as it is.
- 2026-12-02: **check 3 (UTDeck to the front during a game) failed.** `lomiri-app-launch
  utdeck.alphaliu01_utdeck_0.3.74.2x` with Celeste in front: Celeste stayed in front and nothing changed (the
  maintainer), and the game was not paused. On the session bus (D-Bus, where apps and Lomiri talk) the
  request went through: the tool found UTDeck already running in its own unit, Lomiri answered its resume
  request, and the tool then sent a focus request that Lomiri never acted on or answered. The tool itself
  waits for an answer, so it hangs until stopped. In Lomiri's interface code (`Shell.qml`) an app's focus
  request only does something when that app is already the main one; the window path (`Stage.qml`) logged
  nothing. So "Back to the library" cannot rely on `lomiri-app-launch`.
- 2026-12-02: **found on the way: Lomiri writes a warning per game frame.** During every game since at least
  2026-11-30, Lomiri's log gets "mirserver: TODO: wl_subsurface.visiblity not implemented" once per frame
  (3600 a minute at 60 fps), so the log system works on every frame of every game; the journal holds
  530 MB. Not part of 8.2: parked as its own item (who sends it, Wine's Wayland window or the overlay, and
  whether to avoid it in UTDeck's Wine or silence it in the port).
- 2026-12-02: **8.2 parked** at the maintainer's request to fix that log line first (checks 1 and 3 done; the
  Wine-side hold of the pads and check 4 still open). The line comes from Mir and is fixed in the port:
  port item P12 in `stage6-port-items-for-giuliac-ut.md`.
- 2026-12-02: **P12 fixed in the port and live-tested** (Lomiri logged 0 lines in 20 s of Celeste, 1200 before);
  in the port's next image. 8.2 can resume.
- 2026-12-02: **8.2 resumed; checks 2 and 4 settled by reading Wine** (see "The hold" and "Check 4" above): the
  pads are held in UTDeck's winebus, and "Quit the game" uses Wine's `taskkill` without `/f`. Check 1's
  note about Steam's pad corrected (Steam Input was off for Celeste).
- 2026-12-02: **8.2 step 1 (the helper's menu) built** in `utdeck-input.py` (`run --menu`, the `menu` command,
  `menu-watch`; without the new options it makes only the pad, as `game-run.sh` asks today) and tried on the
  PC through its commands, then on the Ace 5 with a genuine DualSense over Bluetooth during Celeste, as a
  second, menu-only helper (its files in a separate folder) and `menu-watch` for the text: Home opened and
  closed it, the D-pad moved and changed values (the overlay's value went frame rate, frame time, frame
  rate), B closed it, the hold marker went once the pad was at rest, and taking the DualSense's event node
  gave no error. Celeste still reacted while the menu was open (the maintainer), as expected before the
  Wine patch: it reads the DualSense's raw node too (patch 0028). The left stick first seemed dead (the
  maintainer had pressed it in, L3); with `UTDECK_MENU_DEBUG=1` (every move event logged) it moved the
  menu at 206 of 255, but a second, weaker push did not reach the 60 % line, so a push now counts from
  50 % and lasts until the stick is back under 30 %. Nothing is drawn yet (step 2).
  With that, three gentle pushes (each to 192 of 255) moved three lines, B closed, the hold went, and
  nothing felt stuck in Celeste afterwards (the maintainer). **Step 1 done.**
- 2026-12-03: **8.2 step 2 (the drawing) built: MangoHud patch 0007** (`tools/mangohud-build/patches/`). A new
  file, `utdeck_menu.cpp`, looks at `UTDECK_MENU_FILE` once a picture (one `stat`, read again only when it
  changed) and, while the file exists, draws the game dimmed and a panel on the left third (wider on a narrow
  picture): the game's name, the lines with the selected one on a blue bar and its value as `< 60 fps >`, and
  the hint line. Drawn on ImGui's foreground list (over the HUD). The text is a 26th of the picture's height
  (smaller if the widest line would not fit), from its own 48-pixel copy of MangoHud's font, added to the
  font atlas only for a game with the menu, so it stays sharp at 1264 pixels. MangoHud skips its whole
  drawing pass when the HUD is hidden (`no_display`), and its frame count, which gates the pass, then stays
  at 0: both let the menu through. No new build warnings.
- 2026-12-03: **the drawing on the Ace 5, run 1** (Celeste through Steam, the full overlay, a genuine DualSense;
  the new `libMangoHud.so` in the runtime, the one before kept as `utdeck-probe/input/libMangoHud.so.0006`;
  `UTDECK_MENU_FILE` in Celeste's `utdeck-env` and a menu-only helper, `utdeck-menutest`, with its files in a
  separate folder, standing in for `game-run.sh`). PS opened the panel, the D-pad moved the bar and changed
  values (logged only: no hook yet), B closed it; the text sharp, everything fitted (the maintainer's
  screenshot: a 926-pixel panel at 2780x1264). Celeste still took the pad's input, as expected before the
  winebus patch. One flaw: the panel was 93 % opaque and the full HUD showed faintly through it; now opaque.
- 2026-12-03: **run 2: the drawing with the HUD hidden** (Celeste with the overlay off and a 60 fps limit, so
  MangoHud loaded with `no_display=1`): no overlay before the menu, the opaque panel while open, nothing left
  after B (the maintainer). Celeste's test lines taken out again; the new `libMangoHud.so` stays in the runtime
  (it changes nothing for a game without the menu). **Step 2 done.**
- 2026-12-03: **8.2 step 3 (`game-run.sh` and the items) built**, not yet on the phone:
  - `game-run.sh` turns the menu on for every game where the ARM64 MangoHud is there (not an install script,
    not yet a Steam Linux game, whose x86-64 MangoHud runs in Steam's container; `UTDECK_MENU=0` turns it
    off for a game): it exports `UTDECK_MENU_FILE`, loads MangoHud for every such game (hidden when the
    overlay and the limit are off), and starts the helper with `--menu` (plus `--pad` where touch controls
    are on). The helper gets the run's values as they were taken (limit, overlay, the level held), the
    game's name (Steam's manifest, or the game's `game.conf`), the port's level names, and the frame
    limits to offer (the display service's modes, worked out as the app does).
  - the run's state file `$B.menu` holds what a change needs: the pid that holds the port's services, the
    display request and the performance hold to replace, the hold's clock ceilings, and the game's
    `utdeck-env`.
  - **`menu-action.sh`** (the helper's hook) carries out each change: a frame limit through a new display
    request, then the old one released (the newest wins, so the panel never drops back in between) and
    MangoHud's settings written again with the exact cap; the overlay by writing MangoHud's settings again
    (it rereads them); a performance level through a new hold with the same ceilings, then the old one
    released; Quit through Wine's `taskkill` without `/f` for the game's programs (SIGTERM for a native one),
    Force quit through `wineserver -k` (SIGKILL). Each change is kept in the game's `utdeck-env` (replaced
    in place, as the app's page writes it) and logged ("menu: ..."). Tried on the PC with a fake run: the
    settings file keeps its comments and other lines, bad values are refused and logged.
  - MangoHud's settings are now written by `overlay-conf.sh`, shared by `game-run.sh` and the hook (the same
    text as before).
  - Known gaps: an OpenGL game started without a limit keeps its own vsync when the menu sets one
    (`vblank_mode=0` is set only at the start); the level is kept as `UTDECK_THERMAL_LEVEL`, which the game's
    page shows among the advanced lines; the game still gets the controllers while the menu is open until
    the winebus patch (step 4).
- 2026-12-03: **step 3's first test on the Ace 5 (Celeste, a DualSense): the game ended at the first frame limit
  change.** The menu opened with the right values ("Celeste", Off, Full, Default), and the hook did its part
  (display requests 2-5 for 24, 28, 30 and 40, each replacing the last, the panel at 60 Hz for 30 and back at
  120 Hz for 40), but the game had stopped presenting at the first change: MangoHud reads a changed settings
  file on its watcher's thread and replaces the frame limiter and the overlay's lines there, while the game's
  thread uses them (lessons-learned). Two changes:
  - **MangoHud patch 0008**: the watcher only marks the file as changed; the presenting thread reads it at the
    start of its next frame (Vulkan's before_present, OpenGL's imgui_render).
  - **Left/Right pick, A applies** (the maintainer: stepping through the values applied each one, switching the
    panel's mode on the way to 30). A picked value is drawn in amber with the hint "A: apply"; moving to
    another line or closing the menu drops it. Tried on the PC through the helper's commands: three steps
    right, then A, gave a single "fps 30".
  The menu's 40 stayed in Celeste's `utdeck-env` (`UTDECK_FPS_LIMIT=40`), as the hook keeps each change.
- 2026-12-03: **with patch 0008 and the apply button, on the Ace 5** (the new `libMangoHud.so` and helper pushed;
  Celeste, a DualSense):
  - **Frame limit**: 40 (the value kept from the crashed run) to 30 with Left and A: display request 7 replaced
    request 6, the panel at 60 Hz, the game kept running at 30. The kept value started the next run at 30.
  - **Overlay**: full to frame rate ended the game the first time, but cleanly ("exit 0", no error), at the moment
    of the A press: Celeste still reads the pad while the menu is open, and the presses of both menu visits had
    walked Celeste's own main menu down to Exit, which the A chose. Not MangoHud: the same reread had just
    survived the limit change. In the next run, frame rate to frame time worked (the maintainer).
  - **Performance level**: gpu with A: hold 3 at level 4 replaced hold 2 (level 1), and the service ended hold 3
    with the game ("thermal level now 4").
  - **The apply button**: "nice" (the maintainer).
  - **Quit the game** not shown to work yet: the run ended without the menu's quit line (the last menu visit
    logged no "quit ask"), so again through Celeste's own menu. To try once the game no longer gets the pad.
  - Steam's install script for Celeste ran without the menu, as meant (`UTDECK_SETUP_RUN`).
  Celeste's `utdeck-env` now holds what the menu set: `UTDECK_FPS_LIMIT=30`, `UTDECK_OVERLAY=frametime`,
  `UTDECK_THERMAL_LEVEL=4` (kept, the maintainer's choice).
- 2026-12-03: **8.2 step 4 (the hold in Wine) built: Wine patch 0034** (Proton's base: 0030), "winebus: hold the
  controllers while UTDeck's in-game menu is open". While `$UTDECK_MENU_FILE.hold` exists,
  `bus_event_queue_input_report()` keeps each device's newest report instead of queueing it (SDL, evdev and
  hidraw alike); once the file is gone, the bus's own loop queues each kept report, so the game sees the pad
  as it is then; a newer report replaces the kept one, a removed device loses it. One `stat` at most every
  4 ms. The evdev bus waited with no timeout, so while reports are kept it wakes every 20 ms (a pad at rest
  sends nothing); the SDL bus already wakes every 10 ms. Built into the default runtime (`winebus.so` with the
  hold, no new warnings).
  The helper now takes the event nodes (`EVIOCGRAB`) only for a native program (`UTDECK_NATIVE=1`): for a
  Windows game the grab would hide the Home button's release from Wine's SDL reader (the press comes before
  the menu opens), and the game would see Home held afterwards; Wine holds everything there instead.
- 2026-12-03: **the hold on the Ace 5** (the new `winebus.so` in the runtime, the one before kept as
  `utdeck-probe/input/winebus.so.before-0034`; the new helper; Celeste through Steam, a genuine DualSense, whose
  raw node Celeste reads): the log reads "the controllers held by Wine, not taken while it is open". Celeste
  ignored every press made in the menu, and the pad worked normally after it closed (the maintainer). In the
  same run: frame limit 60 (display request 10 replacing 9), overlay full, performance level 3 (hold 2 replacing
  hold 1), each with A, and **Quit the game** (A, A): "taskkill /im Celeste.exe", and the game was gone within
  7 s with "exit 0". Proton's base built with its copy of the patch (0030), not yet tried on the phone.
  **8.2 done** for Windows games with a controller: every item works during a game, and the game gets none of
  the menu's input. Left for later: "Back to the library" (check 3: `lomiri-app-launch` cannot bring UTDeck
  to the front during a game), opening the menu by touch (8.3), Steam Linux games (their x86-64 MangoHud
  needs patches 0007 and 0008 in the x86 system, and `UTDECK_MENU_FILE` reaching Steam's container), a
  native program's Quit (SIGTERM, not tried yet), and Force quit (not needed so far). To reach users: a
  runtime release (Wine patch 0034 / 0030, MangoHud 0007 and 0008) and an app update (the new
  `menu-action.sh` and `overlay-conf.sh`, the new `game-run.sh` and helper).

## 8.2 in detail: the in-game menu (planned 2026-12-02)

**What it is:** the controller's Home button (Xbox Guide, PlayStation PS, Nintendo Home) opens a menu drawn
over the game; the game keeps running but gets no controller input until the menu closes. Opening it by
touch (the small button that shows after a tap) comes with 8.3, since it needs Wine's touch routing.

**The split: a thin drawing part, the logic in the helper.** The helper (`utdeck-input.py`, which then runs
with every game, not only those with touch controls; the virtual pad stays tied to
`UTDECK_TOUCH_CONTROLS=1`) owns the menu: which items, which is selected, what each does. It writes what to
show into a small file in memory (`$XDG_RUNTIME_DIR/utdeck-input/menu`, replaced whole on each change; its
path reaches the game as `UTDECK_MENU_FILE`). UTDeck's MangoHud only draws that file: a new patch reads it
when it changes (a `stat` per frame, about a microsecond) and draws a panel on the left of the picture
(about a third of the width, the game dimmed behind it):
the game's name, the items with the selected one marked and each value on the right, and a line of hints.
So the menu's behaviour can change without rebuilding MangoHud, and the patch stays small.

What that needs in MangoHud and `game-run.sh` (read 2026-12-02):
- MangoHud skips its whole drawing pass when the overlay is off (`no_display`, `vulkan.cpp` lines 509 and
  842): the patch draws while the menu is open even then.
- `game-run.sh` loads MangoHud only when the overlay or a frame limit is on: with the menu it is loaded
  for every game (with `no_display=1` when the overlay is off; it then only hooks the frame and draws
  nothing until the menu opens).
- MangoHud rereads its settings when the file changes (`notify.cpp`, inotify), so the frame limit and the
  overlay can change during a game by rewriting the run's `overlay.conf`.

**Input while the menu is open.** The helper reads every controller's event node (phablet is in
`android_input`), sees Home, and then takes all of them for itself (`EVIOCGRAB`: the real pads, Steam's
virtual pad, UTDeck's own), so the game, Wine's SDL and Steam's copy get nothing. It reads the menu's
moves from them: up and down (D-pad or stick) to choose, left and right to change a value, A to do, B or
Home to close. It lets go only once every button is up, so the game never sees a button stuck down. If the
helper dies, the kernel ends its grabs with it. Known gap: a PlayStation or Nintendo pad also read through
its raw node by a game (Wine patch 0028, `UTDECK_PAD_NATIVE`) is not held by the grab.

**Found in check 1 (2026-12-02): the grab alone cannot hold a Steam game's input.** Steam reads the DualSense
through its raw HID node (`/dev/hidraw0`, which Steam may open thanks to the node's access list), not through its
event node, so a grab does not stop Steam. (A first note here said Steam's own pad is not a kernel device;
corrected the same day: Steam Input was simply off for Celeste, whose Steam log loads the `empty.vdf`
override, so Steam made no pad. When Steam Input serves a game, its pad, 28de:11ff, is a uinput device
that winebus reads through SDL; Wine patch 0029.)

**The hold, decided by reading Wine (2026-12-02): in UTDeck's winebus.** Every controller of a Windows
game reaches the game through winebus (the Wine part that turns SDL, evdev and hidraw pads into Windows
ones), and all three backends hand each new report to one function, `bus_event_queue_input_report()`
(`dlls/winebus.sys/unixlib.c`). A new Wine patch drops the reports there while the helper says the menu
is open (a marker file next to `UTDECK_MENU_FILE`, looked at with a `stat` at most every few
milliseconds), keeps the last dropped report of each device, and queues it when the menu closes, so the
game sees the pad as it is then and no button stays down. This covers Steam Input's pad (through SDL),
the Xbox 360 copy of a PlayStation pad, the raw pad of patch 0028 (`UTDECK_PAD_NATIVE`), which the grab
could not hold, and UTDeck's own pad. Not covered: a stick or trigger already held when the menu opens
stays held in the game until it closes (a neutral report would need each backend's layout; later, if it
matters), and native Linux games, which do not use winebus (for those, the grab of the event nodes,
where Steam Input is off). The helper still grabs the event nodes while the menu is open, so Lomiri
and the helper's own pad see nothing either.

**Check 4 (2026-12-02), by reading Wine:** Lomiri's close reaches a Wine game as `xdg_toplevel.close`, and
winewayland posts `WM_SYSCOMMAND SC_CLOSE` to that window (patch 0019's path), which the standard window
handling turns into `WM_CLOSE`. From outside, Wine's own `taskkill` without `/f` (`programs/taskkill`)
posts `WM_CLOSE` to every top-level window of the process: the same request without the system command,
to hidden windows too. So "Quit the game" runs `taskkill /im <game>.exe` with the game's Wine and prefix
(no new patch), and offers "Force quit" (what `game-run.sh` does at a game's end) if the game is still
there after 10 s. To try in a game when the item is built.


**The items (proposed):**

| Item | What it does |
| --- | --- |
| Resume | closes the menu |
| Frame limit | the same choices as the game's settings page (the display's from the port's `DisplayTiming1`, or the fixed list), applied at once through `overlay.conf` |
| Overlay | off, fps, frame time, full, applied at once |
| Performance level | the port's five thermal levels (`Performance1`), applied at once by a new hold for the game, with the game's clock ceilings (`game-run.sh` writes its hold's values into the run's files for the helper) |
| Back to the library | UTDeck's app to the front (`lomiri-app-launch`); the game is paused there by the pause UTDeck has |
| Quit the game | after a second A to confirm: the game is asked to close (as Lomiri's close does), and if it is still there after 10 s, the item offers "Force quit" (what `game-run.sh` does at a game's end) |

**Before building, on the Ace 5:**
1. What the Home button does today during a game: whether hidden Steam reacts to it (its overlay or Big
   Picture on its invisible screen, which could take Steam Input's focus away from the game), and whether
   Lomiri or Bluetooth do anything. In Celeste and in Stray (Steam Input).
2. That `EVIOCGRAB` works on the pads' nodes while Wine and Steam have them open, and that nothing is stuck
   after letting go.
3. That `lomiri-app-launch` brings UTDeck's app to the front while a game runs.
4. How to ask a Windows game to close the way Lomiri's close does (patch 0019's path) from outside Lomiri.

**Order of work:** the checks above; the helper's menu with its file and the grab, tried with a text dump
of the file (no drawing); the MangoHud patch; `game-run.sh` (the helper and MangoHud for every game, the
run's values for the helper); then each item in a game.

**Questions for the maintainer** (answered 2026-12-02):
1. Changes made in the menu: kept for the game (written to its settings, as its page does), or for this
   run only? **Answer: kept**, so the page shows what the menu set.
2. The look: a panel in the middle, the game dimmed behind it, about a third of the width? **Answer: a
   third of the width, but on the left** (the game dimmed behind it).
- 2026-12-02: the menu helper (`utdeck-input.py`, step 1) now skips Steam's virtual pad (`28de:11ff`),
  which it would have taken as a second controller and grabbed with the real one; found through the
  app's repeated-actions problem ([stage4.8-controller-ui.md](stage4.8-controller-ui.md)). Pushed to the Ace 5 the same day.

## 8.3 in detail: touch controls (planned 2026-12-03)

**What it is:** for a game whose page has "Touch controls" on, an on-screen gamepad drawn over the game; a finger
on a control works that control of UTDeck's virtual pad (8.1), which the game reads like a real Xbox 360
controller (through Steam's own pad in a Steam Input game, as 8.1 showed). Fingers elsewhere behave as today.
The menu (8.2) opens from the layout's menu button and can be used by touch. Windows games only (the routing is
in Wine); native and Linux programs keep their own touch handling (the maintainer's answer 5).

```mermaid
flowchart LR
    finger["finger down"] --> wine["Wine's Wayland driver<br/>(new patch: hit test on the layout)"]
    wine -->|"on a control: down / move / up<br/>(datagram socket)"| helper["utdeck-input"]
    wine -->|"elsewhere"| mouse["the mouse, as today<br/>(patches 0002, 0025)"]
    helper -->|uinput| pad["UTDeck virtual pad"] --> game["the game (SDL, winebus)"]
    helper -->|"pressed state file"| mh["UTDeck's MangoHud<br/>(new patch: draws the layout)"]
    layout[("layout file")] --> wine
    layout --> helper
    layout --> mh
```

**The parts:**
- **The layout file** (`touch-default.layout` next to `game-run.sh`; per game later, 8.4): one control a line,
  `NAME SHAPE CX CY SIZE [LABEL]`, the centre as fractions of the picture's width and height and the size as a
  fraction of its height, so one layout fits any screen. Names: `ls` `rs` (sticks), `dpad`, `a` `b` `x` `y`,
  `lb` `rb` `lt` `rt`, `start` `back`, `menu`. Read by three programs (Wine in C, MangoHud in C++, the helper in
  Python), so a plain line format, not JSON. `game-run.sh` gives its path as `UTDECK_TOUCH_LAYOUT`.
- **Wine (new winewayland patch)**: at a finger's down, the driver looks the point up in the layout (fractions
  of the window's surface, which is the whole screen for a game). On a control, the finger belongs to that
  control until it lifts: its down, moves and up go to the helper as small datagrams on
  `$XDG_RUNTIME_DIR/utdeck-input/touch` (no answer awaited, so no added wait in Wine), and never to the mouse.
  Anywhere else, the finger is the mouse as today. While the menu's hold file exists, every finger goes to the
  helper (the menu by touch), none to the game.
- **The helper**: buttons are down while their finger is; a stick's tilt is the finger's offset from where it
  landed, over the stick's radius (a "floating" stick, see the questions); the D-pad takes the direction of the
  finger from its centre (8 ways, sliding allowed); triggers are pressed fully. It writes what is pressed (and
  each stick's knob) into `$XDG_RUNTIME_DIR/utdeck-input/touch-state`, replaced on change, for the drawing.
- **MangoHud (new patch)**: draws the layout (rings and knobs for the sticks, a cross for the D-pad, round
  buttons with their letters, rounded ones for the shoulders), translucent, brighter where pressed, under the
  menu. One `stat` a picture for each file, as for the menu.
- **The menu by touch**: the layout's `menu` button opens it. In the menu: a tap on a line selects it, a tap on
  the selected line does it (as A: applies a picked value, Quit asks to confirm), a tap on the left or right part
  of a value picks the previous or next one, a tap outside the panel closes the menu. MangoHud knows where it drew
  each line, so it writes the rows' places next to the menu file (`menu.geom`), and the helper looks taps up there.
- **The app**: a "Touch controls" switch on a Windows game's page (`UTDECK_TOUCH_CONTROLS=1`, the key 8.1 already
  uses); not shown for Linux games.

**The default layout** (landscape; the corners and edges kept clear for Lomiri's edge swipes):

```
  [LT] [LB]               [ = ]               [RB] [RT]
                      [BACK]  [START]
                                                   (Y)
       [D-pad]                                  (X)   (B)
                                                   (A)
          ( L )                            ( R )
```

**To check before building, on the Ace 5:**
1. A second finger reaches Wine while the first is held (multi-touch through Lomiri and Mir to `wl_touch`), with
   its own id, during a game.
2. How far from each edge a touch is still the game's and not Lomiri's swipe (the layout's margin).
3. The time from a finger's down to the virtual pad's event (the kernel's timestamps on both), to see that the
   path through Wine, the socket and uinput adds no visible delay.

**Order of work:** the checks; the layout file and the helper's side (tried with `send` commands, as 8.1); the
Wine patch; the MangoHud patch; the app's switch; the menu by touch; then a gamepad game played by touch only.

**The maintainer's answers (2026-12-03):**
1. **A finger outside every control stays the mouse**; since the trackpad mode is planned (8.5), the in-game menu
   gets a line that switches it between touch (the mouse goes where the finger is) and trackpad (it moves by the
   finger's motion). The line comes with 8.5; 8.3 leaves room for it.
2. **Floating sticks**: a stick's centre is where the finger lands inside its area.
3. **The controls are always visible while they are on**, and they can be turned on and off during the game: a
   "Touch controls" line in the menu (On, Off, applied with A like the others, and kept for the game). When off,
   nothing is drawn and every finger is the mouse. So Wine and MangoHud follow a marker the helper keeps
   (`$XDG_RUNTIME_DIR/utdeck-input/touch.on`): Wine looks for it at each finger's down (one `stat`), MangoHud
   once a picture. The virtual pad stays while the game runs, so turning the controls on again needs no new pad.
4. **No vibration on presses**; only the game's own rumble reaches the motor.

**8.3 status:**
- 2026-12-03: **check 2 (the edges), by reading Lomiri**: its edge swipes take `edge-drag-width` grid units (2,
  `gsettings com.lomiri.Shell`), and a grid unit is 24 pixels on the Ace 5 (`GRID_UNIT_PX`): 48 pixels from the
  side, 1.7 % of the width. The default layout keeps its controls at least 4 % from every edge.
- 2026-12-03: **check 1 (several fingers), with a test window** (`tools/ut-probe/touchtest.qml`, run with Qt's
  Mir client: the phone's Qt has no Wayland plugin, and Xwayland, started by Lomiri on demand, did not start for a
  window opened from outside its app launcher): **10 fingers at once**, each with its own id, through Lomiri and
  Mir to a client. Mir's own last step to Wayland's `wl_touch` (what Wine gets) is checked in the first Wine test,
  where the driver logs each finger.
- 2026-12-03: **the touch controls built** (not yet on the phone):
  - **the layout file** `tools/ut-probe/touch-default.layout`: the default Xbox-style pad, one control a line
    (`NAME SHAPE CX CY SIZE [LABEL]`), with the rule for where a finger counts as on each shape written in it,
    so Wine, MangoHud and the helper agree;
  - **the helper** (`utdeck-input.py`, class `Touch`): the datagram socket `utdeck-input/touch`, the fingers to
    the virtual pad (buttons, full triggers, floating sticks with full tilt at half their size, the D-pad in 8
    directions), the menu button opening the menu, the drawing's state file at most 60 times a second, and the
    `touch.on` marker. Tried on the PC with a stand-in pad: A, half and clamped stick tilts, D-pad up and
    up-right, the right trigger, cancel, the menu button, and no files left after closing;
  - **Wine patch 0035** (Proton's base: 0031), "winewayland: send fingers on UTDeck's touch controls to UTDeck's
    input helper": the hit test at a finger's down (the surface's size is the driver's `content_width` and
    `content_height`, the whole screen for a game in fill mode), its moves and up to the helper, never to the
    mouse; every finger to the helper while the menu holds the input. Built into the default runtime, no new
    warnings;
  - **MangoHud patch 0009**: draws the layout (round buttons, pills, the D-pad's cross, ring and knob for each
    stick, the ring following the finger's landing point), translucent, brighter where pressed, under the menu,
    also with the HUD hidden;
  - **`game-run.sh`**: a Windows game with `UTDECK_TOUCH_CONTROLS=1` gets `UTDECK_TOUCH_LAYOUT` and
    `UTDECK_TOUCH_SOCKET` (for Wine, MangoHud and the helper) and MangoHud loaded; "touch controls: on" in the log.
- 2026-12-03: **first touch test on the Ace 5** (the new `winewayland.so`, the one before kept as
  `utdeck-probe/input/winewayland.so.before-0035`; MangoHud 0001-0009; Celeste with `UTDECK_TOUCH_CONTROLS=1`):
  the controls were drawn as planned, and A, the D-pad, the left stick, X and the menu button all worked by
  touch (the maintainer's screenshots). Found:
  - **the menu could not be closed by touch** (planned next, see below);
  - **Celeste ignored the real controller**: the virtual pad, made at the game's start, came before the DualSense,
    and Celeste reads only its first gamepad (the risk 8.1 noted). The maintainer's choice: **the touch controls
    step aside for a real controller**: while one is connected, the virtual pad is removed and nothing is drawn;
    when the last one goes, they come back (after 1 s). With a controller connected at the start, the pad is not
    made at all (`pad.aside` tells `game-run.sh` not to wait for it);
  - the full overlay covers LT at the top left: **left as it is** (the maintainer), since every control will be
    movable in 8.4's edit mode, as in UTDeck's Dolphin port;
  - Celeste shows keyboard prompts, likely from taps outside the controls (the mouse): harmless.
- 2026-12-03: **the menu by touch, built** (tried on the PC with stand-ins):
  - MangoHud (patch 0009) writes where it drew the panel and each line next to the menu file (`menu.geom`);
    the helper looks taps up there: a tap selects a line (Resume and Quit are done at once), on the selected
    line the value's left or right half picks the previous or next value and the label applies it, a tap
    outside the panel closes the menu; Quit's confirmation reads "A or tap again";
  - a **"Touch controls" line** (On, Off), applied with A or a tap like the others, kept for the game
    (`UTDECK_TOUCH_CONTROLS`, through `menu-action.sh`); Off removes the pad and the drawing, as a controller does;
  - **the menu button after a tap** (the maintainer's answer 3 of 2026-12-02): every Windows game with the menu
    now gets the layout and the socket; with the controls off, aside or absent, a tap shows the layout's "="
    for 3 s (that tap still reaches the game, as the mouse), and a tap on it opens the menu (Wine patch 0035,
    the helper, MangoHud). Wine and MangoHud rebuilt, no new warnings.
- 2026-12-03: **the menu by touch on the Ace 5** (Celeste, the DualSense off): the menu opened with "=", values
  changed and applied by taps, a tap outside closed it; Touch controls Off hid the controls, a tap showed "=" for
  3 s, a tap on it opened the menu, and On brought them back (the maintainer).
  **A real controller during the game**: the controls stepped aside (hidden, the virtual pad removed) and the
  PS button and the menu worked, but **Celeste ignored the DualSense**: XInput keeps each controller in the slot
  it got, so the DualSense stayed player 2 after the virtual pad (player 1) left (lessons-learned). Fixed by
  **Wine patch 0036** (Proton's base: 0032), "xinput: keep the controllers in the lowest slots".
- 2026-12-03: **0036 first version: no move** (Celeste with Wine's XInput trace and a test delay before the controls
  step aside, `UTDECK_TOUCH_ASIDE_DELAY=3`, which forces the usual order: XInput sees the real pad first): the
  DualSense opened in slot 1 and stayed there. XInput drops a vanished controller when its next read fails, and
  the removal notice, where the move was hooked, then finds nothing (lessons-learned). A run without the delay had
  passed only because the helper happened to remove the virtual pad first. The move now runs after every wake-up of
  XInput's update thread.
- 2026-12-03: **0036 fixed, on the Ace 5** (same test): the trace reads "moving ... from index 1 to 0" right after
  "the touch controls step aside, virtual pad down", the DualSense opened at index 0, and **Celeste followed the
  DualSense** (the maintainer). The run ended with the DualSense still on, so the controls' return after the
  controller leaves was tried on the PC only. Celeste's test lines (the trace, the delay) taken out again.
- 2026-12-03: **the app's switch** (app 0.3.78): "Touch controls" among a game's switches (`UTDECK_TOUCH_CONTROLS`,
  no line when off), hidden for a Linux game (Wine sorts the fingers); the in-game menu's line changes the same
  key. The click carries the new phone files (`menu-action.sh`, `overlay-conf.sh`, `touch-default.layout`, the
  new `game-run.sh` and helper). Built with no warnings, not yet installed.
- 2026-12-03: **the exit test: BeamNG.drive by touch** (its launcher by taps as the mouse, then driving with the
  touch pad; the maintainer). A first run had no controls: the switch had not been saved for BeamNG, which had no
  `utdeck-env` yet; saved from the page, the app made the file (`UTDECK_TOUCH_CONTROLS=1`). The second run started
  with the DualSense on: "virtual pad not made: a controller is connected", the controls aside; when the DualSense
  went (17:01:30), "the touch controls are back, virtual pad up" one second later, so the return path now works on
  the phone too. BeamNG then ran by touch for eight minutes and quit cleanly ("exit 0"). **8.3 done** for Windows
  games: the stage's exit (a game with a mouse launcher and a gamepad in game, played with touch only) is met.
  Left: Proton's base with its copies of the patches (Wine 0031 and 0032, built, not tried on the phone); Linux
  games (L16, port item P16); moving and resizing the controls (8.4); the trackpad line in the menu (8.5).

## 8.4: editing the controls (planned and built 2026-12-03)

After the Dolphin port's overlay customization (its stage 3.3b: Edit Layout, Adjust Controls, Toggle Controls,
Reset). **The maintainer's answers:** one size for all controls (as Dolphin's scale), and hiding a control by a tap
in edit mode.
- **The menu** gets, with touch controls: "Edit the controls" (closes the menu and starts the edit mode), "Controls
  size" (50-150 %) and "Controls opacity" (25-100 %), applied with A or a tap like the other lines.
- **The edit mode**: the game gets no input meanwhile (the menu's hold stays: Wine sends every finger to the
  helper, winebus keeps the pads' reports). A drag moves a control (its centre kept 3 % from the sides and 5 %
  from the top and bottom); a tap hides or shows it (the menu button only moves, so the menu stays reachable by
  touch); "Reset" puts the default positions back and shows every control (size and opacity stay); "Done" ends it.
  MangoHud (patch 0009) draws every control with its area over a light dimming, the hidden ones faint and crossed
  out, the dragged one where the finger has it; it reads the layout every picture while editing.
- **Kept per game** in `utdeck-touch.conf` next to the game's `utdeck-env` (`scale=`, `opacity=`, `pos=NAME CX CY`,
  `hide=NAME`). The helper writes the game's working layout (the default with the edits, `@opacity X` first) as
  `utdeck-input/touch.layout`, which Wine and MangoHud read (`UTDECK_TOUCH_LAYOUT`); the helper reads the default
  (`UTDECK_TOUCH_DEFAULT`) and the edits (`UTDECK_TOUCH_CONF`). Wine needed no change: in edit mode it sends every
  finger to the helper as for the menu, and it reads the layout again when the file changes.
- Tried on the PC with stand-ins: the menu line starts the edit mode with the input held; a drag moved A and was
  saved; a tap hid LT (kept in the layout while editing, gone after Done); a tap on the menu button did nothing;
  Done let the input go; size 120 % scaled every control; Reset put A back and kept the size. MangoHud built with
  no new warnings.
- 2026-12-03: **the edit mode on the Ace 5** (Celeste; the new MangoHud, helper and `game-run.sh` pushed): the size
  (120, 100, 130, 100 %) and opacity (25, 100 %) changed from the menu; in edit mode the left stick was moved, RB
  hidden and shown again across two visits, Reset and Done used; the maintainer: every item works. Celeste's
  `utdeck-touch.conf` holds what was last set (the defaults, after a Reset). Not shown in this run's logs: the
  edits kept across a restart (one game run; the restart's log line would read "with this game's edits").
  **8.4 done**, that check left for the next game played by touch.
- 2026-12-03: **stage 8 paused** at the maintainer's request after 8.4 (8.5 is a new feature); stage 7.5 resumes with
  L12, now that the port has done P15. Found while reading P15, for later: **the touch controls' hit test and
  their drawing can disagree when the game's picture does not cover the whole surface.** MangoHud draws the
  controls into the game's own picture (its swapchain), while Wine (patch 0035) looks a finger up against the
  whole surface (`content_width` x `content_height`). The two agree when the picture fills the surface (Celeste,
  BeamNG, any game at the screen's own size), but not for a Windows game in a smaller mode that Wine's fill shows
  with bars (`UTDECK_FILL`, "Fit"): a control would be drawn inside the picture and looked up on the whole
  screen. Fix when it is met: Wine maps the point into the client area's rectangle (`fill_dst`, as
  `pointer_handle_motion_internal` already does) and uses the client area's size.
- 2026-12-03: **the menu's Quit with Need for Speed: Most Wanted (Proton's base, release test of
  `proton11.0-20261203.2`): the game closed, the run did not.** The quit sent `taskkill` to the game's programs: EA's
  launcher and app got the close (the game, `NFS13.exe`, went down with them, so taskkill no longer found it), but
  `steam.exe` (the run's first process) kept waiting on EA's background programs (`EABackgroundService.exe`,
  `OriginLegacyCompatibility.exe`), which never quit, so UTDeck kept the game as running ("stuck forever", the
  maintainer); Force quit was offered after 10 s, but as a second step after the game was already gone. Ended by
  hand (`wineserver -k`). Fixed in `menu-action.sh`: after the polite close, the processes that drew the game's
  frames (one frame-time file each) are watched; once all have ended and the run has not, the rest of the prefix is
  ended 2 s later and logged. A game that asks before closing keeps its drawing process, so it is never cut off.
  Tried on the PC with stand-ins; pushed.
- 2026-12-03: **the Quit fix works** (Need for Speed: Most Wanted again, Proton's base): at 21:02:49 the quit sent the
  close to EA's launcher and app; then "quit: the game's drawing processes ended (60312), the rest of its prefix ended
  too (wineserver -k)", and the run ended ("exit 0"), UTDeck back at its library (the maintainer: "quit cleanly").

## 8.5: the trackpad (planned 2026-12-06)

**What it is:** a per-game choice for how a finger that is the mouse (not on a touch control, not on the menu) moves
the Windows cursor. **Direct** is what UTDeck does today (patches 0002 and 0025): the cursor jumps to the finger and
the left button is held while it is down. **Trackpad** works like a laptop's touchpad: the cursor moves by the
finger's motion and stays where it is when the finger lifts, so a finger can be lifted and put down again to keep
turning a camera. Windows games only (the fingers are sorted in Wine). The maintainer's tests: a mouse already works
in games, at least through the DualSense's touchpad (Lomiri moves a real pointer with it); this step is the touch
screen as a trackpad.

**The maintainer's answers (2026-12-06):**
1. **The laptop gestures:** a slide moves the cursor; a tap is a left click; a tap and then a touch that slides is a
   drag with the left button held (two taps are a double click); a two-finger tap is a right click; a two-finger
   slide is the mouse wheel.
2. **UTDeck draws a cursor** in trackpad mode (a touch screen gives Lomiri no pointer, so it shows none), only while
   the game shows its own cursor: hidden during mouse-look.
3. **The exit test: Stray** (mouse-look), after UTDeck's `kbmtest.exe` (it counts raw mouse moves).

**The parts:**
- **Wine (a new winewayland patch, Proton's base too):** in trackpad mode a mouse finger's motion becomes relative
  mouse moves (`MOUSEEVENTF_MOVE` without `ABSOLUTE`, as Wine's own relative pointer code sends) with the same
  motion as raw input, so games that turn their camera with `WM_INPUT` turn, with no stop at the screen's edge
  (patch 0026's raw motion from absolute positions stops there). The moves are gathered and sent at each touch
  frame. The gestures above are decided here. After each move the driver sends the cursor's place (fractions of
  the game window's client area, which is the game's picture) and whether the game shows a cursor to the helper
  (`p FX FY V`), and a change of the cursor's visibility (`WAYLAND_SetCursor` with no cursor: hidden) as `v V`.
  The mode and speed come from a marker the helper keeps, `utdeck-input/touch.trackpad` (its text: the speed), read
  at each finger's down, so the menu changes them during a game.
- **The helper:** the marker; two menu lines for every Windows game with the menu, "Touch as mouse" (Direct,
  Trackpad) and "Trackpad speed" (50-300 %), kept for the game (`UTDECK_TOUCH_MOUSE`, `UTDECK_TRACKPAD_SPEED`);
  the cursor's place into the drawing's state file (`cursor=FX FY`) while trackpad mode is on and the game shows
  a cursor.
- **MangoHud (a new patch):** draws the cursor, an arrow, from the state file.
- **The app:** "Touch as mouse" on a Windows game's page.

**Speed:** at 100 % a slide across the whole screen moves the cursor across the whole game screen (the finger's
motion in the game window's pixels). No acceleration at first: a camera then turns by the same amount for the
same slide, which is easier to aim with.

**8.5 status:**
- 2026-12-06: **built** (not yet on the phone):
  - **Wine patch 0037** (Proton's base: 0033), "winewayland: the touch screen as a trackpad, for UTDeck": the
    gestures, relative moves with their raw motion sent at each touch frame (marked `MOUSEEVENTF_MOVE_NOCOALESCE`:
    win32u otherwise keeps relative moves back until a flush, which only direct mode sends), the cursor's place
    and visibility to the helper. Proton's copy differs where its older Wine does: no raw motion to pass (its
    wineserver makes it from the move) and no motion held back. Both built with no new warnings.
  - **The helper:** the marker `touch.trackpad`, the menu's "Touch as mouse" and "Trackpad speed" (50-300 %) lines,
    the cursor in the state file; `menu-action.sh` keeps both choices in the game's `utdeck-env`. Tried on the PC with
    the messages Wine sends: the marker holds the speed and goes in direct mode, the cursor line is there only in
    trackpad mode with the game's cursor shown, nothing is left after closing.
  - **MangoHud patch 0010**, the cursor: an arrow from the state file, over the touch controls; built with no new
    warnings.
  - **The app (0.3.85):** "Touch as a trackpad" on a Windows game's page.
- 2026-12-06: **tried on the Ace 5 with kbmtest:**
  - The trackpad works: slides move the cursor from where it was, taps click, a quick second tap double-clicks,
    two fingers scroll, and the game gets raw motion (about 127 raw moves a second, as cursor moves).
  - The first run showed no cursor, no menu button and no touch controls: kbmtest drew with GDI, so MangoHud (a
    Vulkan layer) never loaded. kbmtest now shows its picture through Direct3D 11 (`gdi` on its command line for
    the old way). A game that draws only with GDI has none of UTDeck's drawn parts: an open limit.
  - The drawn cursor was three times the Windows arrow's size and stayed behind when the DualSense's touchpad (a
    real mouse, whose cursor the compositor draws) moved the cursor. Now: the Windows arrow's shape at the
    compositor's size, filled as five listed triangles (ImGui's concave fill filled the notches), and Wine's "r"
    message removes it when a real pointer moves. Checked on the phone: the two cursors look the same, and only one
    shows (app 0.3.86).
  - With 11 lines the menu ran off the bottom of the picture. The touch lines now have their own page ("Touch
    settings >": the on-screen controls, editing, size, opacity, touch as mouse, trackpad speed, Back; B returns to
    the main page, Home closes the menu), and MangoHud patch 0011 makes the text smaller when lines would not fit
    (app 0.3.87). Checked on the phone: both pages fit, Back and B return, Home closes.
- 2026-12-06: **the exit test, Stray** (Windows build, Steam): with "Touch as mouse" on Trackpad, sliding a finger
  turns the camera (the maintainer). The menu's "Touch as mouse" switched between Direct and Trackpad during the
  game and was kept for it; the touch controls stepped aside while the DualSense was connected and came back when it
  left. **8.5 done** for Windows games on the default base. Left: Proton's base has patch 0033 built but not yet
  on the phone (it comes with the next runtime release); GDI-only games get no drawn parts (above); the trackpad's
  speed is set only in the in-game menu, not on the game's page in the app.

## 8.6: keys on screen (planned 2026-12-06)

**What it is:** keyboard keys for games played by touch. **Single keys** as buttons of the touch layout, for what a
controller does not cover (a map key, a quick save), and a **full on-screen keyboard** opened from the in-game menu,
for the rare text field (a save's name, a chat line). The keys are typed through a **uinput keyboard** (a virtual
keyboard the helper makes in the kernel, as it makes the virtual pad), so Lomiri sends them to the game's window as
from a real keyboard and every kind of program gets them.

**The maintainer's answers (2026-12-06):**
1. **Key buttons are added in the edit mode:** an "Add a key" button there opens the on-screen keyboard; the key
   tapped becomes a new button in the middle of the picture, then moved, resized or hidden like the other controls.
2. **The keyboard is laptop-like:** letters, digits, Esc, Tab, Enter, Backspace, Shift, Ctrl, Alt, Space, the
   arrows, and a row of F1-F12.
3. **It shows over the bottom half of the picture**, the game visible above it (the text field being typed into).

**First, on the phone (the open checks from "To check before building"):**
- whether Lomiri gives a uinput keyboard's keys to the focused game window (kbmtest shows every key it gets);
- whether Lomiri hides its own on-screen keyboard in other apps while a uinput keyboard exists (if it does, the
  helper makes the keyboard only while the game is in front, or only while a key is down).

**The parts (to be detailed after the checks):**
- **The layout:** a key button is a control named `key:KEY` (a Linux key name, e.g. `key:F5`), round or pill, with
  its label; Wine routes a finger on it as on any control, MangoHud draws it, the helper presses the key while the
  finger is down. Kept with the game's layout edits.
- **The helper:** the uinput keyboard; the keyboard's state (shown, Shift and Ctrl and Alt held) for MangoHud; while
  it is shown every finger goes to it (as with the menu); the edit mode's "Add a key".
- **MangoHud:** the keyboard drawn over the bottom half, the pressed key marked, and the keys' places written for
  the helper's taps (as the menu's `.geom`).
- **The menu:** a "Keyboard" line (on the main page) that opens it.

**The exit test:** a game's extra key played from a screen button, and a name typed into a game.

**8.6 status:**
- 2026-12-06: planned (this section).
- 2026-12-06: **the two checks on the Ace 5**, with a probe that made a uinput keyboard ("UTDeck virtual keyboard",
  bus virtual) and typed `utdeck`, F5 and Enter 8 s later, kbmtest in front:
  1. **Lomiri gives its keys to the game window:** kbmtest got every key as WM_KEYDOWN and WM_KEYUP with the right
     virtual key and scan codes, WM_CHAR for the letters and Enter, and raw input. No Wine change is needed.
  2. **While a keyboard exists, Lomiri hides its own on-screen keyboard everywhere** (a text field in another app
     brought none up; a keyboard icon showed in the top bar) and shows it again once the keyboard is gone. So the
     helper makes the uinput keyboard **only while the game is in front** (Wine's focus file, patch 0015) **and a key
     can be typed** (the layout has a key button, the on-screen keyboard is shown, or the edit mode is choosing a
     key), and removes it otherwise.
- 2026-12-06: **built** (not yet on the phone), no Wine change:
  - **The helper:** "UTDeck virtual keyboard" (uinput, the 78 keys below), made and removed by that rule; key buttons
    (`key:NAME` pills, kept in the game's `utdeck-touch.conf` as `key=NAME`, at most 16); the on-screen keyboard
    (6 rows of 15 units: Esc F1-F12 Del; the digits row with Backspace; Tab to backslash; Ctrl to Enter; Shift to
    Shift and Up; Alt, Space, Hide and the arrows) between 4 % and 96 % of the width and 50 % and 95.5 % of the
    height. A key is down while its finger is; Shift, Ctrl and Alt are tapped first and held with the next key; Hide
    closes it. The menu's main page has a "Keyboard" line; the edit mode has "Add key" (the next key tapped becomes
    a button, above the middle) and a tap on a key button removes it; Reset removes them all. Tried on the PC with
    a stand-in device: the keyboard types (h, i, Shift+1), the device is there only while the keyboard shows and
    goes when the game leaves the front, and an added F5 button types F5.
  - **MangoHud patch 0012:** the keyboard drawn from the helper's lines, the edit mode's three buttons.
  - **The app 0.3.88** (it carries the helper; on the phone as 0.3.90, with the app's self-recovery).
- 2026-12-06: **tried on the Ace 5 with kbmtest** (the maintainer): the keyboard types, an F5 button added with Add
  key types F5, and Lomiri's own keyboard comes up in Messages while the game runs (the log: the virtual keyboard up
  when the keyboard shows, down when it hides). One change asked: the keyboard was always opaque; it now follows the
  controls' opacity ("Controls opacity", the layout's `@opacity`; patch 0012).
- 2026-12-06: the opacity checked on the phone, and **the exit test, Stray** (the maintainer): the game responds to
  the on-screen keyboard's keys correctly. **8.6 done** for Windows games. Left: key buttons step aside with the
  touch controls while a controller is connected (keeping them on screen then needs a Wine change: its routing
  only looks at the layout while the controls are on); Linux games have no touch layout, so no key buttons, but
  the keyboard device would serve them once they have the menu.

## Linux games: the menu and the touch controls (L16, before 8.7; planned 2026-12-06)

**What it is:** Steam's Linux games (x86-64 under FEX in Steam's container, through `utdeck-linux`) had no in-game
menu and no touch controls (stage 7.5's L16); the maintainer put this before 8.7. Own ARM64 Linux programs already
have the menu (the runtime's ARM64 MangoHud loads in them).

**The maintainer's answers (2026-12-06):** the touches through **the port's Xwayland (P16)**, the clean way (fingers
on a control never reach the game), not a UTDeck-only stopgap; the menu for **all Linux games**.

**The steps:**
1. **The menu** (UTDeck only): `game-run.sh` turns it on for a Steam Linux game when the x86 system's MangoHud has
   it; `utdeck-linux` shows the helper's folder (`$XDG_RUNTIME_DIR/utdeck-input`) to the container, writable
   (MangoHud writes the menu's `.geom` there); the x86-64 MangoHud built with patches 0001-0012. Opened with the
   controller's Home button (no touch routing yet).
2. **P16 in the port** (giuliac-ut): Xwayland sends fingers on a control to the helper, as UTDeck's Wine does.
3. **Touch controls for Linux games** (UTDeck): the layout and socket for them, the app's switch shown, the menu
   by touch.

**Status:**
- 2026-12-06: step 1 built (not yet on the phone): `game-run.sh` (the menu for `MACH=chain` when the x86 MangoHud has
  `UTDECK_MENU_FILE`, else a log line), `utdeck-linux` (the folder shown read-write), the x86-64 MangoHud with
  0001-0012 (no new warnings), the app 0.3.91. To watch: a game that reads the controller only through Steam
  Input (Desk Job, L4) may still get the presses made in the menu, since Steam reads the pad's hidraw node, which
  the helper's grab does not hold.
- 2026-12-06: **step 1 on the Ace 5, Desk Job** (the DualSense): the menu opens with Home and shows the game's name;
  the overlay changed from it (fps, full) inside the container. Desk Job ended twice with "exit 0" right around the
  menu (once while it was open, once a second after B closed it), with no "menu: quit": not crashes, most likely
  the presses made in the menu reaching Desk Job's own menu through Steam Input. Fix (app 0.3.92, not yet on the
  phone): `utdeck-steamfocus.py` moves Steam's focus to a window of no game while the menu's hold file exists, so
  Steam sends the controller to no game, and gives it back when the hold goes (after the pad is at rest). This
  serves Windows games that read the pad only through Steam Input as well (Tales of Arise).
- 2026-12-06: **0.3.92 on the Ace 5: Desk Job still reacted.** The focus moved at once (16:45:08), but Steam's
  controller log shows its desktop layout (app 413080) only at 16:45:13, 5 s later (at 16:45:08 it had even gone back
  to Desk Job's layout after its own Guide-button chord, app 443510); the fps change made at 16:45:12 fell in those
  5 s. Moving the focus back was acted on at once. So now (app 0.3.93, not yet on the phone) the game's window on
  Steam's display is destroyed while the menu holds the input (a window that goes is acted on at once, stage 6.1's
  measurement) and a new one made when the hold goes.
- 2026-12-06: **0.3.93: Steam switched at once, Desk Job still followed the presses.** The open device files during a
  run showed why: Steam and the game itself (its SDL, under FEX) both had the DualSense's raw node `/dev/hidraw1`
  open (readable by the phablet user through udev's access rule; the BETOP T6's is root's only). Steam's
  `SDL_GAMECONTROLLER_IGNORE_DEVICES` (which lists the DualSense) hides it from SDL's game controllers, not from SDL's
  HIDAPI reading. With `SDL_JOYSTICK_HIDAPI_PS5=0` and `_PS4=0` in Desk Job's `UTDECK_LINUX_ENV` (a test): the game
  read the pad through `/dev/input/event11` instead, did not follow the menu's presses any more, and still took
  the pad through Steam Input (the maintainer). Made the default (app 0.3.95): `utdeck-linux` sets
  `SDL_JOYSTICK_HIDAPI=0` for a game Steam Input serves, unless the game sets it. The D-pad still moved 2-3 lines,
  so L4 is not the game's own SDL. Also in 0.3.94: a pad's Home may be KEY_MENU or KEY_HOMEPAGE (no BTN_MODE).
- 2026-12-06: **step 1 done** (0.3.95 on the Ace 5, Desk Job, the DualSense): the menu opens with Home, its changes
  apply, and the game takes none of its presses (`utdeck-linux.log`: "SDL's HIDAPI off in the game"). The BETOP T6
  in its Bluetooth mode sends no guide button at all (Back BTN_TL, Menu BTN_TR, Fn+Back nothing): left as it is (the
  maintainer); such a pad gets the menu by touch with step 3. **For step 2 (P16):** the running Desk Job had the touch
  panel's event node (`/dev/input/event6`) open as well as the pad's: its SDL opens event nodes itself, so sorting
  the fingers in Xwayland may not be all; what the game does with that node is to check while building P16.
- 2026-12-06: **step 2 done in the port** (giuliac-ut `1acafbc`, `xwayland-0007`, Xwayland `66163a00...` in the image on
  the Ace 5; see `stage6-port-items-for-giuliac-ut.md`, P16, "Done in the port"). It needs nothing set from UTDeck: it
  finds the helper by the fixed names the helper already keeps (`touch`, `touch.on`, `touch.layout`, `menu.hold` in
  `$XDG_RUNTIME_DIR/utdeck-input/`). **Changed from the ask (the maintainer's choice):** fingers are looked up on the
  whole screen, bars included, as in Wine; for a game picture with bars (a 16:9 mode) MangoHud's drawing, inside the
  picture, and the lookup then disagree, in Wine and X11 alike, until UTDeck draws the controls outside the picture
  (open; Desk Job's 1576x720 is screen-shaped, so not for this test).
- 2026-12-06: **step 3 built** (app 0.3.96, not yet on the phone): `game-run.sh` gives a Steam Linux game the layout
  and the socket (the menu by touch) where `/usr/bin/Xwayland` has P16 and the x86 MangoHud draws the controls,
  else a log line saying which is missing; the virtual pad only then; the app's "Touch controls" switch shown for
  Linux games (the trackpad's stays hidden: it is Wine's), and the menu's "Touch as mouse" and trackpad speed lines
  left out for them. To check live: Steam Input passing the virtual pad on (as for Windows games), and whether the
  game's own SDL reading the touch panel's event node gives it the fingers on the controls anyway.
- 2026-12-06: **0.3.96 on the Ace 5, Desk Job by touch:** Xwayland read the layout ("UTDeck touch controls: 14"), the
  controls drew and worked, the menu opened from its button; but a tap on a control also acted in the game, and
  the menu could not be used by touch (it closed within a second, three times). Cause: the game's SDL, without udev
  in Steam's container, takes the touch panel for a joystick (it declares BTN_0-BTN_8) and reads it directly (see
  lessons-learned). Fix (app 0.3.97, not yet on the phone): `utdeck-linux` hides every touch screen from the game's
  SDL (an empty controller mapping for its GUID, its ids on `SDL_GAMECONTROLLER_IGNORE_DEVICES`;
  `UTDECK_TOUCHSCREEN_HIDE=0` turns it off for a game); the helper now logs why the menu closed.
- 2026-12-06: **step 3 done, and with it L16** (0.3.97 on the Ace 5, Desk Job, the maintainer): `utdeck-linux` hid the
  touch panel ("touch screen hidden from the game's SDL: touchpanel"); taps on the controls no longer act in the game,
  the sticks and buttons drive it (Steam took the virtual pad and served Desk Job with it), and the menu opens from
  its touch button and answers taps (log: "menu: closed (a tap outside it, at 0.46, 0.60)"). Open, for later: the
  controls' drawing against their places for a game picture with bars (above), and a pad without a guide button
  (the T6) now has the menu by touch.
- 2026-12-06: **the controls over the whole screen for a scaled Linux game** (the maintainer: the controls must be
  drawn where P16 looks them up, bars included, and Linux games' controls were drawn at the picture's resolution,
  540 lines, while Windows games' are sharp over a low-resolution picture). Why: MangoHud draws into the image the
  game presents, and the scaling (with the bars) came after it, in the port's Xwayland (P17); in Windows games
  UTDeck's Wine scales before the layer (its patch 0006 makes the host swapchain window-sized), so MangoHud already
  drew over the whole screen there. Fix: **MangoHud patch 0013** does the scaling for a picture smaller than its
  window (the window's size from the surface's `maxImageExtent`, which Mesa 0013 keeps while `currentExtent` is
  undefined): the swapchain at the window's size, the game's own images at its size, each present copied in
  (linear, black around it, `fit`), then the overlay over the whole window. `utdeck-linux` sets
  `UTDECK_LAYER_SCALE=fit` for X11 games with `UTDECK_X11_ANY_EXTENT` (a game's `UTDECK_LAYER_SCALE` or `UTDECK_SCALE`
  wins; `off` leaves it to Xwayland). Built for both MangoHuds (x86-64 `023806d0...`, ARM64 `a30948ce...`, no
  warning), app 0.3.98; not yet on the phone. A game that switches the X screen to a 16:9 mode (P15) is not
  covered: its window itself is 16:9, so the layer has no larger window to draw in.
- 2026-12-06: **0.3.98 with only the x86-64 MangoHud on the phone: nothing changed** (Desk Job at 1280x720: the
  controls inside the picture, blurry, off their places; Xwayland still scaled, "presented 1280x720 to 2247x1264 at
  266,0"; no line from the layer). Desk Job runs with FEX's Vulkan thunk, so its Vulkan calls go to the phone's
  ARM64 loader and the layer that draws is the runtime's ARM64 MangoHud, not the x86 system's. The ARM64 build of
  0013 goes into the runtime next.
- 2026-12-06: **done: the ARM64 MangoHud 0013 in the runtime** (`a30948ce...`), Desk Job at 1280x720 (the maintainer):
  the controls sharp, drawn where they work, on the bars too, all working. Log: "the game's 1280x720 picture scaled
  by the layer to 2247x1264 at 266,0 of the 2780x1264 window (fit)", Mesa's swapchain at the window's size
  (2780x1264), no scaling line from Xwayland, the menu answering taps; no GPU fault. Not measured yet: the power
  and frame rate against Xwayland's scaling (same work, moved into the game's own GPU queue). Both MangoHud builds
  go out with the next runtime and x86 system releases.

## 8.7 Steam Input, way B (done 2026-12-06)

**Found when 8.7 began: way B was already built.** Stage 4.4 (2026-11-28) made `utdeck-steamfocus.py`: a 1x1 window
on hidden Steam's screen with `STEAM_GAME` and a game process's `_NET_WM_PID`, focused while the game runs, so
Steam takes that game as the one in front and applies its controller layout; Wine patch 0029 then gives the game
Steam's virtual pad instead of the real ones (Proton's way), and `utdeck-compat` passes Steam's variables on.
Checked then with Stray (the virtual pad) and Tales of Arise (Steam Input's API); since L16 it also leaves
Steam's focus while UTDeck's menu is open. What 8.7 still owed was its own test: Ys IX, the game that showed the
problem first (stage 4.9, the Nothing Phone (1): Steam kept its desktop layout and the game got nothing).

**Ys IX on the Ace 5 (runtime `11.16-20261203.3`, app 0.3.100; the maintainer):**
- **The DualSense** (22:13): Steam focus at once ("app 1351630 is in front"); Steam saw the game's opt-in
  ("Opted-in Controller Mask for AppId 1351630: fffd"), warmed its layout and activated it ("Queueing activation
  for controller: 0 app: 1351630"), back to its desktop layout (413080) when the game ended; the game's only pad
  Steam's virtual one (`padlayout`: "Steam Virtual Gamepad"; `utdeck-compat`: "Steam's virtual controller is the
  game's, the real controllers Steam handles are left out"). Played in the menus and in play: no double presses,
  no repeats (the maintainer).
- **Touch only** (22:22, no controller connected): UTDeck's virtual pad taken by Steam ("Xbox 360 Controller") and
  served with Ys IX's layout; the menu opened by touch and held the input (Steam on its desktop layout while it was
  open, back to the game's after); everything normal (the maintainer).

**Not part of 8.7, for later if wanted:** changing the layout itself (community layouts, gyro as a mouse). Steam's
layout editor is in its hidden interface, so it would take UTDeck writing Steam's layout files and offering its
own picker.

## 8.8 Steam's own interface (planned 2026-12-06, way A chosen 2026-12-07, done 2026-12-08)

**What the maintainer asked (2026-12-06):** a separate Steam toggle on the library's main page, beside Settings,
usable at any moment, that shows Steam's own interface; worked by UTDeck's touch controls; Big Picture working too
(not the point of UTDeck, but it should work); during games Steam's web view frozen and its memory freed as today
(stage 5.3's reclaim); and Steam's interface drawn by the GPU, if that is not solved already.

**Where things stand:**
- Hidden Steam lives on UTDeck's own Xvfb (`:50`, a screen in memory, 1280x800) as a user service, started with
  `-silent`. Xvfb has no GPU path and never will, so Steam's web helper (`steamwebhelper`, the embedded Chromium
  that draws its interface) draws in software (llvmpipe). Shown once on Lomiri's Xwayland in stage 3S (M11,
  2026-11-19, before the port's X11 GPU work): 2-5 fps, the web helper at 220 % CPU, touches on the right half
  landing in the middle, Lomiri's keyboard not reaching it. Since then the port made X11 draw on the GPU (P7,
  Xwayland with DRI3 and zero-copy flips, items C and P13-P17), and UTDeck's Mesa has X11 (GLX and EGL through
  zink on Turnip): so **GPU drawing for Steam is not solved yet but is now possible**, only on an Xwayland (Lomiri's
  `:0` or one of UTDeck's own), never on Xvfb ([x11-with-the-gpu.md](x11-with-the-gpu.md), "Steam itself";
  [graphics-paths.md](graphics-paths.md), row 8 and G).
- UTDeck already shows pieces of Steam's screen inside the app by capturing Xvfb: Steam's dialogs before a start
  (stage 4.3, `DialogPage`) and the QR sign-in (stage 4.2). Both are pictures in software, fine for a dialog, too
  slow for the store or Big Picture.
- Steam focus (`utdeck-steamfocus.py`), the dialog capture and the launch handling all look at `:50`.

**The main question: where Steam lives.** A Steam's X display is fixed when it starts; its windows cannot move
from `:50` to another display. The ways:

| | A: Steam always on an Xwayland of UTDeck's own | B: Steam moved when the button is used | C: Xvfb kept, shown as a picture |
| --- | --- | --- | --- |
| How | a rootful Xwayland (`Xwayland :N -geometry 2780x1264`, the port's binary: DRI3, GPU), always running; its one window on Lomiri shown by the button and hidden or sent away otherwise | Steam restarted on a GPU Xwayland when the button is pressed, and back on `:50` after | the app captures `:50` and passes input back, as the dialog page does |
| GPU drawing | yes | yes | no (llvmpipe) |
| Cost | the Xwayland window must stay out of sight when not wanted (to find: whether Lomiri lets a window of UTDeck's be hidden and shown without closing; stage 3S found Lomiri pausing what is not in front) | a Steam restart each way (its start-up and sign-in check; no game while it happens) | slow, and fails the GPU wish |
| Steam focus, dialog capture | move to the new display (its focus window must not show) | as today while hidden | as today |

**Steps (proposed):**
1. **Measure first** (no UTDeck change): Steam started by hand on a GPU Xwayland, the port's binary, rootful at
   the screen's size, with UTDeck's ARM64 Mesa (zink on Turnip) for the web helper; desktop interface and Big
   Picture (`-gamepadui`). Numbers: frame rate, CPU, memory, power; whether Chromium accepts zink (it turns its GPU
   path off for some drivers; `chrome://gpu`'s answer through Steam's `-dev` console or the web helper's log);
   touch across the whole screen; Lomiri's keyboard (expected: no; Big Picture has Steam's own keyboard).
2. **Decide A or B** with the maintainer from those numbers and from how Lomiri treats that window (hide, show,
   pause).
3. **The button and the switching** in the app (beside Settings), the controller reaching it, and the touch
   controls over it: Steam's interface draws through zink, which is Vulkan, so UTDeck's MangoHud (a Vulkan layer)
   can draw the on-screen pad and the menu over it as over a game (to check: the layer loads into zink's Vulkan in
   the web helper's GPU process).
4. **Games after it**: Steam's web view frozen and its memory reclaimed while a game runs (stage 5.3, as today),
   Steam focus and the dialog capture on the new display, a game's start from the library and from Steam's own
   Play button.
5. **Big Picture**: started from the button's page or from Steam, fullscreen on the phone, worked by a controller
   and by the touch controls' pad.

**Exit test:** the store, a game's page and Big Picture used by touch and by controller at a smooth frame rate; then
a game started and played, with Steam's memory back down during it; then Steam's interface again after the game.

**Step 1, the measurement (2026-12-06, the Ace 5; the maintainer at the phone; `steam88.sh` in the session's
scratch folder, nothing kept on the phone).** Hidden Steam as a baseline: 5 % of one core, 722 MB, the phone at
1.70 W with the screen on.
- **A: Steam on Lomiri's Xwayland (`:0`), as Valve ships it.** Its web helper draws through ANGLE (Chromium's
  OpenGL layer, Steam's own `libGLESv2.so`) on the system's GLX: llvmpipe, five threads busy. 379 % of one core,
  4.44 W, 2.7 GB; about 2 fps (the maintainer). Its windows (main, an ad, chat) each full-screen under Lomiri's top bar.
- **B1: the same with Steam's own switches `-cef-use-vulkan -cef-force-gpu`** (found in Steam's binaries; editing
  Valve's `steamwebhelper.sh` does not work: Steam puts its own back when it starts). ANGLE on Vulkan, the GPU
  process on UTDeck's Turnip (`libvulkan_freedreno.so` from the runtime): **so Steam's interface can be drawn by
  the GPU with no change to Steam or Mesa.** 155 % of one core, 3.01 W, 2.0 GB; "much smoother, probably more
  than 60 fps" (the maintainer). Two faults, both from Lomiri's X11 window handling, not the GPU: the left third
  answered neither touch nor the DualSense's trackpad, and a scroll stopped part-way. Steam's windows were at
  x -758, y 530 on the (by then landscape) 2780x1264 X screen: placed while it was portrait and never moved, so
  points left of 758 or below about 730 in the window fell outside the X screen.
- **C: Steam inside an Xwayland of UTDeck's own** (`Xwayland :51 -geometry 2780x1264 -fullscreen`, the port's
  binary: rootful, with DRI3). Steam's windows at 0,0; the GPU process on Turnip; 67 % of one core, 1.9 GB. But
  the maintainer saw only Steam's chat window, and **20 s in, the kernel ran out of memory**: systemd logged adbd
  killed by the OOM killer, Android's Bluetooth service died with it ("bluebinder: Remote has died", then
  "Turning bluetooth off"), turning Bluetooth back on failed ("Authentication Failed"), and the DualSense was
  gone; the phone was restarted. Which process took the memory is not known (the kernel's log needs root;
  afterwards 7.5 GB were available and GPU memory per process was small). Candidates: round B1's Steam
  (about 2 GB) still ending while round C's started, or the rootful Xwayland, which also logged "missing
  viewport support in the compositor, ignoring fullscreen".

- **C again, after a restart of the phone** (the old Steam fully gone first; memory logged every second, with a
  stop below 1.5 GB available): memory steady at about 7.0 GB available, Steam's web helpers 1.7 GB, the Xwayland
  65-112 MB; **no spike**, so the out-of-memory kill most likely came from the two Steams overlapping. Touch and the
  DualSense's trackpad answer over the whole window (no dead area), a scroll follows the finger, Big Picture
  works and is smooth. Lomiri's top bar stays visible: Xwayland logs "missing viewport support in the compositor,
  ignoring fullscreen", so its window is a normal one under the bar.
- **What else C showed:**
  - **No window manager on the new X screen:** the window Steam opened last is on top (the Friends List hid the
    main window; Steam opens it again after it is closed). For the tests the main window was raised and the
    Friends List closed by hand (`WM_DELETE_WINDOW`). UTDeck needs a small window manager there, or to manage
    Steam's windows itself.
  - **Size:** Steam ran its interface at its own zoom (`--force-device-scale-factor=1.80`), small on a phone; it
    ignores the X screen's `Xft.dpi` and `STEAM_FORCE_DESKTOPUI_SCALING`. Steam's own setting works: Settings,
    Accessibility, "UI scale" (a slider, for the desktop interface; Big Picture shows its own slider at its
    default).
  - **Changing that scale crashes the web helper's GPU process** (ANGLE on Vulkan; "GPU process exited
    unexpectedly: exit_code=8704", three times, then Chromium falls back to compositing on the CPU: one thread at
    100 %, the GPU idle at 231 MHz, Big Picture at about 10 fps). Not a leak: after a restart of Steam with the
    saved scale, no crash, the GPU used again, smooth (the maintainer). So the scale is set once and Steam
    restarted after it; why ANGLE crashes on the change is open.
  - **A game started from Big Picture (Celeste) showed no window:** the first start ended at once, the second's
    Wine desktop process failed ("Application tried to create a window, but no driver could be loaded", "The
    explorer process failed to start"); its log also had "app: none (UTDeck not running)". To look at in step 4.
  - **Bluetooth took about half a core** (bluebinder, bluetoothd and a binder service) with the DualSense
    connected; not looked at yet.

**Step 1's answer (2026-12-06):** Steam's interface runs smooth on the GPU with no change to Steam or Mesa: Steam's
own switches `-cef-use-vulkan -cef-force-gpu` (ANGLE on Vulkan, on UTDeck's Turnip) and an Xwayland of UTDeck's own
(rootful, the port's binary) for correct window positions and touch. Still to find before choosing A or B: how
Lomiri treats that Xwayland's window (shown and hidden by UTDeck, kept as UTDeck's, paused or not), what
manages Steam's windows on it, and where Steam keeps the UI scale (so UTDeck can set it once).

**After that, the slowdown came back without a crash (2026-12-06, later):** the whole of Steam lagged again after
Big Picture was left. No new GPU process crash; the web view's GPU process was nearly idle. The browser process
(the web helper's main process) used 224 % of one core: five `llvmpipe-*` threads, so it was drawing with the
system's OpenGL (`libGLX_mesa`, `swrast_dri.so`) on the CPU. Before Big Picture the desktop window is drawn by
the GPU process (ANGLE on Vulkan); after it, Steam re-creates its desktop window and the browser process draws
it through GLX. Tried:
- `-cef-disable-browser-underlays` (a Steam option): no change (desktop and Big Picture smooth, the desktop slow
  again once Big Picture was left).
- `MESA_LOADER_DRIVER_OVERRIDE=zink` for the whole of Steam (UTDeck's `steam-run.sh` unsets it, stage 3S, so a
  test copy without that line): Steam's client then draws with zink on Turnip and runs (the stage 3S failure was
  on Xvfb, with no GPU path), but **Big Picture's window stayed black**, and the browser process still loaded
  `swrast_dri.so`: Valve's `steamwebhelper.sh` sets `LIBGL_KOPPER_DISABLE=true` ("to get store working
  properly"), and without kopper (zink's way to show its picture in a window) Mesa falls back to the CPU.

**Next:** zink with kopper in the browser process only, the client on the system's OpenGL: a small preload
library that, in `steamwebhelper` only, sets the override and drops `LIBGL_KOPPER_DISABLE` (Steam passes its
environment to the web helper but rewrites its start script). To watch: the store, which Valve's script note
says kopper breaks.

**Done that way (2026-12-06):** `libutdeck-webhelper-gl.so` (a few lines of C, built with the app's cross
compiler; in the session's scratch folder for now), loaded into Steam with `LD_PRELOAD` from a test copy of
`steam-run.sh`; in a process named `steamwebhelper` its constructor sets `MESA_LOADER_DRIVER_OVERRIDE=zink` and
drops `LIBGL_KOPPER_DISABLE`, before anything loads OpenGL. Result: Steam's client on the system's OpenGL as
before (`swrast_dri.so`, it only draws small windows), the browser process on zink with kopper on Turnip
(`zink_dri.so`, `libvulkan_freedreno.so`), no `llvmpipe` thread left. **The desktop window, the store, Big Picture
and the desktop after Big Picture all smooth** (the maintainer); Steam at 65 % of one core, the phone at 2.79 W,
1.8 GB of memory; no GPU process crash. **To watch:** the web helpers' GPU memory went from about 200 MB to 1.16 GB
(on this phone it comes out of RAM: 5.3 GB were left available).

**Step 1's recipe so far:** Steam on a rootful Xwayland of UTDeck's own (the port's binary, at the screen's size);
Steam started with `-cef-use-vulkan -cef-force-gpu` (the web view's pages on ANGLE on Vulkan); the web helper's own
OpenGL on zink with kopper through the preload library; Steam's UI scale set once in its Accessibility settings
and Steam restarted after it. Still open before A or B: Lomiri and that Xwayland's window (shown, hidden, kept as
UTDeck's; its top bar), what manages Steam's windows on it, where Steam keeps the UI scale, games started from
Steam's own interface, and the GPU memory over a longer session.

**The open questions (2026-12-06/07):**
- **Where Steam keeps the UI scale:** `DesktopUIScale` in Steam's `config/config.vdf` (next to `ScaleFactor`,
  `AutoScaleFactor`, `MinScaleFactor`, `MaxScaleFactor`; only the names read, nothing copied off the phone).
  UTDeck can set it while Steam is stopped, as it edits Steam's files already (stage 4.7).
- **Lomiri and the rootful Xwayland's window:** the port's Xwayland (23.2.6) names it `org.freedesktop.Xwayland`,
  so Lomiri makes it an app of its own, and its fullscreen needs `wp_viewporter` (top bar stays). Asked from the
  port as **P18** (`stage6-port-items-for-giuliac-ut.md`): the app id from an environment variable, fullscreen
  without a viewport at the output's size. Hiding needs nothing from the port (UTDeck's windows over it).
- **What keeps Steam's windows in order:** a small window manager of UTDeck's on that X screen (a newly mapped
  main window on top, Big Picture fullscreen, popups left alone); not built yet.
- **A measured: Steam always on the GPU X screen, with no window when hidden** (`-silent`, the switches and the
  preload library, the phone otherwise idle, after a minute). Steam's PSS 999 MB against hidden Steam's 1177 MB
  on Xvfb, but **813 MB of GPU memory**, all in the web helper's browser process (zink, from the preload library;
  the GPU process held 1 MB): about 950 MB less available (6393 against 7345 MB). On this phone GPU memory comes
  out of RAM. The kernel's GPU driver can reclaim a process's GPU memory when the process is marked "background"
  (`/sys/class/kgsl/kgsl/proc/PID/state`, "foreground" now; root only), which would need the port. Not known yet:
  what zink allocates there with no window, and whether it can be made smaller.
- **zink's 800 MB found (2026-12-07):** the browser process's GPU memory was 12 blocks of exactly 64 MB (768 MB),
  the rest small. 64 MB is a 4096x4096 RGBA image: zink in the system's Mesa 24.0.9 makes one "dummy surface"
  (the image it binds where nothing is bound) per OpenGL context at `MIN2(4096, maxImageDimension2D)`
  (`calc_max_dummy_fbo_size`, `zink_get_dummy_surface`), and Steam's browser process has 12 contexts. With llvmpipe
  such untouched images cost nothing (pages never written), on the GPU they are reserved whole. Not Steam's
  underlays (`-cef-disable-browser-underlays` changed nothing). Mesa 26 sizes the dummy surface to the framebuffer,
  256x256 when there is none. **With UTDeck's own Mesa 26.3 GLX in the web helper only** (its `libGLX_mesa` shipped
  as a glvnd vendor `libGLX_utdeck.so.0`, picked by the preload library with `__GLX_VENDOR_LIBRARY_NAME=utdeck` in
  `steamwebhelper` only; Steam's client stays on the system's OpenGL): Steam's GPU memory **42 MB with no window**
  (814 MB before), 168 MB with the main window open; 7584 MB available (hidden Steam on Xvfb: 7345). The desktop
  window smooth (the maintainer). **But Big Picture stays black** (its window mapped, full size, no GPU crash, no
  Mesa error; five 2780x1192 Vulkan swapchains logged in the session), as it did when Steam's client was on zink:
  the system's Mesa 24 zink in the web helper showed Big Picture, UTDeck's Mesa 26.3 does not yet. To find: where
  Big Picture's picture is lost with UTDeck's Mesa (its GLX calls, kopper on that window).
- **Big Picture's black window with UTDeck's Mesa is a GPU memory leak (2026-12-07):** from the moment Big Picture
  starts, the web helper's browser process allocates GPU images of exactly 12.64 MB (2780 x 1192 x 4: one picture of
  Big Picture's window) at about 9 a second and frees none: 6.2 GB in 65 s the first time (stopped by the memory
  watchdog at 1.6 GB available), then twice more under a 2 GB GPU limit added to the watchdog. Not a swapchain
  rebuilt (5 window-sized swapchains in the whole session), not Steam's XComposite workaround
  (`-cef-disable-xcomposite-workaround`: the same leak), and not X pixmaps: counted with the X-Resource extension
  every 2 s, the browser process's pixmaps stayed at 8 while its 12.64 MB blocks went from 5 to 134. So UTDeck's
  Mesa 26.3 (zink or kopper) allocates them internally; the system's Mesa 24.0.9 does not. **Next:** a diagnostic
  build of UTDeck's zink printing the call chain of an image allocation of that size, one Big Picture run under the
  watchdog.
- **The leak's call chain (2026-12-07, a diagnostic build of UTDeck's zink printing the call chain of each 12-14 MB
  allocation, resolved with the unstripped build):** 34 of 40 from Steam's web helper through
  `dri_set_tex_buffer2` (Mesa's `glXBindTexImageEXT`: an X pixmap bound as a texture, once a frame in Big Picture)
  -> `drisw_update_tex_buffer` (the software path: the pixmap read with `XGetImage` into a mapped texture) ->
  `zink_image_map` -> a window-sized staging image -> `zink_bo_create`. zink's unmap only queues the copy from the
  staging image into the texture, and frees the staging image once that work is done; a context that is never
  flushed piles them up and its texture never gets the picture: the leak and the black screen together.
  `drisw_update_tex_buffer` is the same in Mesa 24.0.9, 26.3.1 and upstream, and zink's unmap code barely
  differs, so what made Mesa 24 flush there is not traced. Tried next: a flush right after that copy
  (`pipe->flush` in `drisw_update_tex_buffer`, one line).
- **The flush fixes the leak, not the black window (2026-12-07):** with it the browser process kept 8 of those
  images (101 MB) through 20 s of Big Picture, Steam at 438 MB of GPU memory; Big Picture still black (the
  maintainer). A picture of UTDeck's X screen taken with `XGetImage` during it is black everywhere (every pixel 0):
  the picture never reaches the X server, so the loss is in the web helper's drawing with UTDeck's Mesa (reading
  the pixmap with `XGetImage` in `drisw_update_tex_buffer`, or the frame kopper hands to X), not in Lomiri or the
  port's Xwayland. The flush patch is worth keeping in UTDeck's Mesa whatever the cause (a context that binds a
  pixmap every frame and is not flushed otherwise leaks without it).
- **Both GLX steps work alone with UTDeck's Mesa (2026-12-07):** a small test program (`glx88`, on `:51`, no
  Steam) with two modes. *present* clears a 640x360 window to orange and presents it. *tfp* fills an X pixmap
  with blue from the X side, binds it as a texture (`glXBindTexImageEXT`, as Chromium does, bound and released
  every frame) and draws it into the window. Each frame it reads the window's centre twice: in GL before the
  present, and from the X server after it. Results, windows of depth 24 and 32 (32 = with an alpha channel):

  | | present | tfp |
  |---|---|---|
  | system Mesa 24.0.9 (zink) | right, in GL and in X | black: `kopper: could not create texture from pixmap (4)`, no GL error |
  | UTDeck's Mesa 26.3 (zink) | right, in GL and in X | right, in GL and in X |

  So neither step is broken in itself with UTDeck's Mesa, and the system's Mesa, with which Big Picture shows,
  cannot bind a pixmap at all (it tries DRI3, which fails, and leaves the texture black without telling the
  program). Big Picture's picture therefore does not come through a bound pixmap: the binds that leaked are a side
  path. What is black must be something the test does not do yet: the size (Big Picture's window is the whole
  screen), drawing from another thread, several contexts sharing textures, or a way of feeding the picture in that
  only Mesa 26 offers and Steam then picks.
- **Mesa 26 offers a wait for the screen's refresh that never returns on `:51` (2026-12-07):** the GLX extension
  lists of the two Mesas differ in three entries, all only in Mesa 26: `GLX_MESA_gl_interop`, and the two that
  time frames to the screen's refresh (vsync), `GLX_OML_sync_control` and `GLX_SGI_video_sync`. Chromium paces
  its drawing with these. A third glx88 mode (*sync*) calls them: on `:51`, with UTDeck's Mesa,
  `glXWaitVideoSyncSGI` ("wait for the next refresh") was still waiting after 5 s; on Lomiri's own X server (`:0`)
  it returns at once. Behind it, Mesa's kopper sends the X server a Present `NotifyMSC` request ("tell me when the
  refresh count reaches N"; MSC = that count) and waits for the answer with no time limit
  (`kopperGetSyncValues`, `src/gallium/frontends/dri/kopper.c`); the rootful Xwayland never answers the form
  with a divisor that this call uses. The system's Mesa 24 does not offer these extensions for zink, so Steam
  cannot call them there, which fits Big Picture showing with it. Not yet proven on Steam itself.
  A Mesa patch (a diagnostic build for now) limits that wait to about one refresh (17 ms): without an answer it
  logs once, `UTDeck: the X server did not answer a refresh count request (Present NotifyMSC) within 17 ms; going
  on with an estimate`, and returns the last known count plus one. With it, glx88's *sync* on `:51` waits 12-17
  ms per refresh instead of hanging; windows and bound pixmaps still come out right.
- **Not the cause of the black Big Picture (2026-12-07):** with that build Steam ran on `:51` (store fine, after
  `steam://open/main`: with `-silent` no window is shown until asked), Big Picture started (its sound) and stayed
  black, and the log line never appeared: Steam does not wait for the refresh. The patch stays worth keeping for
  other GLX programs on such an X server.
- **Big Picture is drawn in full, then lost in Steam's own window (2026-12-07):** while it was black, the X
  server's window-sized pixmaps were read from outside (`pix88.py`: every resource of a client that is at least
  1000 px wide and not a window, sampled with `GetImage`). Two clients hold depth-24 pixmaps with the complete Big
  Picture screen in them (saved as pictures: the library row, the clock, the button hints). The client that owns
  the visible Big Picture window holds depth-32 pixmaps (with an alpha channel), four at 2780x1192 and four at
  1280x800 (its swapchain images, the second set from the window's first size), all black, mostly with alpha 0:
  nothing drawn into them. The browser process was busy (a third of a core, zink's flush thread running), the GPU
  process idle. The earlier diagnostic backtraces put Steam's own libSDL3 (`glXMakeCurrent`) behind that window,
  not Chromium. glx88 binding the very pixmap Steam's picture is in (by its X id, into a depth-32 window like
  Steam's) with UTDeck's Mesa gets the right colours with full alpha, in GL and in X. So Mesa 26 can read and draw
  that picture; what SDL3 does differently in its window is not seen from outside, and needs a record of its GL
  calls.
- **Steam's compositor binds every frame and never draws: each bind takes 100 ms (2026-12-07):** apitrace
  (Ubuntu 24.04's arm64 build, unpacked into `utdeck-probe/apitrace`, its `glxtrace.so` preloaded into Steam) recorded
  the web helper's GL calls through 10 s of black Big Picture (874 MB). At start, SDL3 sets up a renderer for each of
  about 20 desktop windows (menus, popups) and tears the older one down: normal. Big Picture is Steam's own small
  compositor: a GL 4.3 core context on the Big Picture window, one shader (`tWindow`), one textured rectangle drawn
  with blending. It presented 4 frames at the window's first size (1280x800), empty. Then the window grew to
  2780x1192, Chromium's pixmap came (`glXCreatePixmap`, RGBA), and from there the compositor only binds and releases
  that pixmap, 409 times, with no draw and no present in between; no call hangs. Timed with glx88 on the same
  pixmap: one bind takes about 100 ms with UTDeck's Mesa. GLX on zink reads a bound pixmap with `XGetImage` through
  the X socket (the loader functions without MIT-SHM; the shared-memory path wants a System V shared memory texture,
  which zink's are not): 72-170 ms for 2780x1192, against 2-3 ms with MIT-SHM (shared memory between the X server
  and the program), timed from outside. Chromium makes frames faster than one per 100 ms, so the compositor is
  always one new frame behind and never gets to drawing. Mesa 24 does not copy: it takes the pixmap's GPU buffer
  through DRI3.
  A third Mesa patch (`src/glx/drisw_glx.c`): read the drawable with MIT-SHM into a shared memory block kept per
  drawable, then copy into the texture as before; without MIT-SHM, or if a read fails, the socket read as before.
  glx88's bind of Steam's Big Picture pixmap: 4-10 ms instead of about 100 (the first one 142 ms, setting the
  block up), same colours.
- **Big Picture shows, smooth, with UTDeck's Mesa (2026-12-07):** Steam restarted on `:51` with the three patches
  (the web helper's GLX and gallium from `input/gl88s`): Big Picture shows and is smooth (the maintainer). In it,
  over 10 s: the GPU 71-80 % busy, the web helper's processes 18 %, 35 % and 66 % of a core, Steam 8 %, the X
  server 10 %; the web helpers' GPU memory 688 MB (173 MB with only the store). The patches are now UTDeck's Mesa
  patches 0014 (the flush), 0015 (the refresh wait limited) and 0016 (MIT-SHM). Still open: the GPU's load in Big
  Picture (compare with the system's Mesa 24, and with Big Picture idle), and how UTDeck's GLX reaches the web
  helper in a release (today only the test preload library and `input/gl88s`; GLX stays out of the runtime's
  `gl/` folder because hidden Steam on Xvfb would fail with it).
- **Big Picture's cost: only while it moves (2026-12-07):** the 71-80 % above was while the maintainer scrolled.
  Left alone, Big Picture costs nearly nothing: over 10 s the GPU 0 % (79 % in the first second only), the web
  helpers 1 % of a core, Steam 7 %, the GPU at its lowest clock (231 MHz) throughout: Steam's compositor draws only
  when the picture changes.
- **The comparison with the system's Mesa 24 failed: Chromium's GPU process died (2026-12-07):** the same test on
  the system's Mesa 24 (the preload library only) was in single-digit fps in Big Picture (the maintainer).
  Steam's web log: `GPU process exited unexpectedly: exit_code=5` at 12:22:43, as Big Picture opened; a per-second log
  (`bplog88.sh`) shows the GPU 52-60 % busy before, then mostly 0 % with one web helper at a full core: Chromium
  drawing on the CPU. The web helpers held 926 MB of GPU memory right after Steam started (Mesa 24's placeholder
  images), against 173 MB with UTDeck's Mesa. Earlier today the same setup showed Big Picture smooth, so the crash
  does not come every time; one run more is the only way to compare the two Mesas' load. Not pursued: Mesa 24 is
  not what UTDeck ships.

**Decision (the maintainer, 2026-12-07): way A**, Steam always on a GPU X screen of UTDeck's own (a rootful Xwayland),
Xvfb dropped for it. The memory reason against A (813 MB of GPU memory with no window) went with UTDeck's Mesa (42 MB).

**Memory during games under A (2026-12-07, the Ace 5):** stage 5.3 frees Steam during a game. On this phone's kernel
(6.1) `/proc/PID/reclaim` does not exist, but `game-run.sh` first uses Steam's cgroup (`memory.reclaim`, kernels
from 5.19), and that works: in recent games Steam's group went from 206-3158 MB to 1-40 MB in RAM within 2 s.
Under A that stays as it is for Steam's ordinary memory. What reclaim does not reach is the GPU driver's memory
(KGSL's allocations, which on this phone come out of RAM; llvmpipe on Xvfb has none). So a game under A gets:
- about 50 MB less than today when Steam's interface was not shown (the web helper's 42 MB with no window, measured,
  and the X server's 8-25 MB of GPU memory; Xvfb's 59 MB, reclaimable today, is gone);
- possibly several hundred MB less when Steam's interface was open just before (173 MB with the store, 688 MB
  right after scrolling Big Picture), unless Chromium gives that back once its windows close: **not measured yet**.

What A needs so that games keep their memory: (1) UTDeck leaves Big Picture and closes Steam's windows when a game
starts, measured to bring the GPU memory back near 42 MB; (2) the X server in Steam's cgroup, so the existing
reclaim covers its RAM too; (3) optional, from the port: KGSL's own reclaim of a process marked background
(`/sys/class/kgsl/kgsl/proc/PID/state`, root only today), which would push out even those 42 MB.

**The release (way A), the pieces:**

| Piece | Where it ships | Work |
| --- | --- | --- |
| UTDeck's Mesa with 0014-0016 | the runtime | a runtime release (already due for the Wine and MangoHud patches) |
| zink's GLX as the glvnd vendor `libGLX_utdeck.so.0`, in the runtime's `gl/` | the runtime | one line in `build-runtime.sh`; nothing loads that name unless asked, so hidden Steam's path is safe |
| the preload library (in `steamwebhelper` only: zink with kopper, the `utdeck` GLX) | Steam's `utdeck-lib/`, next to UTDeck's SDL3 (`home-files.sh`) | its source and a build script in `tools/steam-build/` |
| `steam-run.sh` | the click | the preload, `__GLX`'s vendor and `-cef-use-vulkan -cef-force-gpu` when Steam runs on the GPU X screen, never on Xvfb |
| the rootful Xwayland, in Steam's cgroup | `steam-service.sh` (the click) | in place of Xvfb; P18 from the port (app id, fullscreen) |
| a small window manager, the dialog capture and Steam focus on the new display | the click | to build |

**Done (2026-12-07):** the preload library (`tools/steam-build/webhelper-gl.c`, built by `build-webhelper-gl.sh` into
`build/steam/`, carried by `home-files.sh` and `steam-push.sh` into Steam's `utdeck-lib/`), the runtime's
`gl/libGLX_utdeck.so.0` (`build-runtime.sh`), and `steam-run.sh`'s switch: with `UTDECK_STEAM_GPU=1` it loads the
library and adds `-cef-use-vulkan -cef-force-gpu`, keeping the system's GLX when the runtime has no
`libGLX_utdeck.so.0`; off by default, so hidden Steam on Xvfb is unchanged. Checked on the Ace 5 without Steam
(glx88 copied under the name `steamwebhelper`, on `:51`, only the library preloaded, Valve's
`LIBGL_KOPPER_DISABLE=true` set): zink on Turnip with Mesa 26.3.1, so UTDeck's GLX through the `utdeck` vendor;
the same program under its own name stays on the system's Mesa 24. Asked from the port: **P19**, KGSL's
per-process reclaim for Steam's processes during games (`stage6-port-items-for-giuliac-ut.md`).

**Does Chromium give its GPU memory back when Steam's window goes away? Partly (2026-12-07).** Steam on `:51` with
UTDeck's Mesa (`gl88s`), started with no window; Steam's GPU memory (KGSL, every Steam process and Xwayland `:51`,
`gpumem88.sh` in the session's scratch folder) at each step:

| Step | Steam's GPU memory | Of it: browser process, GPU process, Xwayland |
| --- | --- | --- |
| never shown, 1 min after start | 48 MB | 41, 1, 6 |
| the store open | 227-260 MB | 41, 178-211, 8 |
| the store's window unmapped from outside | 123 MB (within 5 s, steady for a minute) | 41, 74, 8 |
| Big Picture open, untouched / after the maintainer scrolled | 489 / 482 MB | 130, 313-334, 25-38 |
| Big Picture closed (`steam://close/bigpicture`): Steam shows its desktop window again | 400-490 MB | 201-224, 164-246, 32 |
| that window unmapped from outside | 239 MB (steady for 2 minutes) | 137, 70, 32 |
| that window shown again, then minimized as a window manager does | 297 MB (steady for 30 s) | 174, 78, 45 |

- **Chromium's GPU process gives back most of what a shown window costs** (to about 70-80 MB) within 5 s of the
  window going away. **The browser process does not:** 41 MB before Big Picture, 137-174 MB after it, minimized or
  not (after Big Picture it draws the desktop window itself through GLX, and Big Picture's compositor lives there).
  Nor does Xwayland (6 MB before, 32-45 MB after).
- So a game started after the store keeps about 75 MB less than with Steam never shown; after Big Picture, about
  250 MB less (297 against 48). P19 (KGSL's reclaim) would reach this memory; restarting the web helper when a game
  starts is the other way to try (not tested: Steam starts it again by itself, but its dialogs live there).
- **How a window may be put away:** Steam ignores the usual close request (`WM_DELETE_WINDOW`, the close button
  of a window manager): its window stays. Unmapping it from outside frees the memory but breaks it: Steam maps it
  again on `steam://open/main`, and it stays white (the maintainer: white under Lomiri's bar, scrolling did
  nothing); an Expose or a 1-pixel resize does not wake it. A window manager's minimize works: `WM_STATE` Iconic
  and `_NET_WM_STATE_HIDDEN`, then unmap; restore: `WM_STATE` Normal, no hidden state, map and raise, focus. After
  that restore, even the white window drew again (`xwmstate.py`, `xcentre.py`). So UTDeck's small window manager
  for `:51` minimizes and restores Steam's windows this way, never by a bare unmap.
- **Closing the rootful Xwayland's card ends it, and Steam with it:** the X server `:51` exited at 00:16:50
  (the black window's card closed from the app switcher, most likely) and the Steam on it two seconds later. Under
  A that card must not be closable on its own (P18's app id would make it part of UTDeck's card).

**P19 reaches Steam's GPU memory (2026-12-07).** The port's answer to P19 (giuliac-ut `696b37f`, `8d615f9`:
`Performance1` version 3 with `GpuBackground` and `GpuForeground`, and a kernel change so the GPU driver gives the
memory up at the call, not only when memory is nearly gone) was installed on the Ace 5 and tried on Steam's own
processes: after Big Picture, Steam's window minimized as a window manager does, then one `GpuBackground` of the
web helper's browser and GPU processes and Xwayland `:51`, held by a `sleep` as the game.
- 288 of the 312 MB were pushed out within 4 s (browser 192 of 217, GPU process 63 of 63, Xwayland 32 of 32) and
  stayed out for the whole 60 s: minimized Chromium does not draw.
- Free RAM rose about 165 MB (swap is zram: the pages stay in RAM, compressed).
- All back within 2 s of the game's end; the window, restored afterwards, looked normal and scrolled.
- Not reached: buffers shared between processes (`imported_mem`: 103, 107 and 330 MB in the three processes'
  counts, partly the same buffers), unchanged by minimizing.

So under A, during a game, Steam costs about 25 MB of GPU memory in RAM plus the compressed rest and the shared
buffers, against 48-297 MB without P19. Details and the table: `stage6-port-items-for-giuliac-ut.md`, P19,
"Checked in UTDeck". `game-run.sh` makes the call next to Steam's `memory.reclaim` (part of moving
`steam-service.sh` to the rootful Xwayland).

**`steam-service.sh` on the GPU screen (2026-12-07, written, not yet tried on the phone).**
- **The choice:** `UTDECK_STEAM_SCREEN`, `xvfb` (the default, `defaults.env`) or `gpu` (`user.env`, or the
  caller). The GPU screen is a rootful Xwayland at the panel's size (the first mode of the connected DRM
  connector, turned landscape; no phone's name), unit `utdeck-xwayland`, started with Chromium's zoom
  (`xwin.py --dpi`, 96 per 1x; `UTDECK_STEAM_SCALE`, default 2) and Steam started with `UTDECK_STEAM_GPU=1`
  and `STEAM_FORCE_DESKTOPUI_SCALING`. With no Xwayland, no Lomiri Wayland socket or no panel size, Xvfb as
  before.
- **The display number stays `:50`** for both, so the app's dialog capture, Steam focus, `steam-game.sh` and
  `xwin.py` need no change. `steam-service.sh xvfb` (the client's first update in setup) always starts Xvfb;
  `start` replaces one screen with the other only while no Steam runs.
- **Putting Steam's window away after a launch:** on the GPU screen `xwin.py --minimize` (a window manager's
  minimize, as measured above), on Xvfb the close request as before. `xwin.py --restore` is the reverse, for
  the button later. The app's own closing of Steam's window (`CloseLargeXWindows`, the close request) is not
  changed yet: part of the small window manager.
- **During a game (`game-run.sh`):** the X server's own group is reclaimed after Steam's (separate units, so
  Steam's group path, which `group-cpu.py` and the small-cores move use, is unchanged); the X server moves to
  the small cores with Steam; then `GpuBackground` of Steam's processes and the X server that have GPU memory,
  with the script's pid as the game, its id kept in the game's log folder and `GpuForeground` called as soon
  as the game ends. Logged as "steam gpu memory: X of Y MB pushed out". Skipped where the port offers no
  `Performance1` version 3.
- **Why not the default yet:** the Xwayland's window shows on Lomiri as soon as Steam starts, as an app of its
  own, and closing its card ends Steam. The port's Xwayland has to start hidden and be shown and hidden on
  UTDeck's request: asked as P18's addition (2026-12-07, `stage6-port-items-for-giuliac-ut.md`, P18,
  "Addition").
- **P18 done in the port (2026-12-07, Xwayland `590527b3...`, on the Ace 5 with the image):** the GPU screen now
  starts hidden (`XWAYLAND_HIDDEN=1`), as UTDeck's window (`XWAYLAND_APP_ID`), fullscreen with no top bar when
  shown, shown and hidden through the root window's `_XWAYLAND_SHOWN` (`xwin.py --shown 1|0`), and a swiped
  card only hides it. `steam-service.sh` uses it, with `-noreset` (a reset when Steam restarts would drop the
  zoom). Found by the port: Present on a rootful screen runs on the X server's own 60 Hz clock, so Steam's
  windows have to be minimized inside the screen whenever it is hidden, or they keep drawing. Left before the
  GPU screen can be the default: the runtime with Mesa 0014-0016 and its GLX, and the app's Steam button.
- **Runtime 11.16-20261207 (2026-12-07):** the 20261206 build (Wine with every patch to 0037) with its `gpu` and
  `overlay` parts rebuilt: Mesa 26.3.1 with 0014-0016 and `gl/libGLX_utdeck.so.0`, byte for byte the files that
  made Big Picture smooth in the test (`libgallium` `78a5c2d3...`, GLX `f3a5af8b...`), and MangoHud with 0010-0013
  (the file already on the Ace 5 by hand, `a30948ce...`); Turnip unchanged. Installed on the Ace 5 with
  `runtime-push.sh` (20261203.3 kept for going back), and `steam-push.sh` with the preload library (`cbe03f15...`,
  from 72e5490), `steam-service.sh` and `xwin.py`. Hidden Steam stays on Xvfb by default.

**The GPU screen's first real run (2026-12-07, the Ace 5, the maintainer at the phone).** Hidden Steam started with
`UTDECK_STEAM_SCREEN=gpu steam-service.sh start` (for this start only; `user.env` unchanged):
- **Start:** Xwayland `:50` at 2780x1264 (the panel's mode, found by `steam-service.sh`), "the rootful window
  starts hidden"; nothing appeared on Lomiri (the maintainer). Steam's web helper loaded UTDeck's GLX
  (`libGLX_utdeck`) through the preload library.
- **Shown** (`xwin.py :50 --shown 1`, then `steam://open/main`): fullscreen, no top bar, touch over the whole
  window and smooth scrolling (the maintainer). It is UTDeck's window, but a card of its own next to the
  library's: Lomiri's app switcher shows one card per window, and the library stays shown. The Steam button
  has to decide whether to hide the library while Steam is shown, as UTDeck does for games.
- **Hidden** (`--minimize`, then `--shown 0`): the card gone (the maintainer), Steam running, its GPU memory 46 MB.
  Shown again with `--restore`: the store drew and scrolled normally.
- **The card swiped away:** "the rootful window hidden (closed by the compositor)", the X server, Steam and
  UTDeck's app still running, Steam signed in. Steam's window stayed mapped inside the hidden screen: UTDeck has
  to watch `_XWAYLAND_SHOWN` going to 0 and minimize Steam's windows itself, or a window that keeps drawing
  would go on at 60 frames a second (the port's finding).
- **A game (Celeste, started from UTDeck):** its log has "steam cores: 16 of hidden Steam's processes and its X
  screen on cpu 0,1", "steam memory: Steam's group (utdeck-steam.service) 2039 MB -> 52 MB in RAM", "its
  screen's group (utdeck-xwayland.service) 33 MB -> 2 MB in RAM", "steam gpu memory: 53 of 53 MB pushed out, in
  3 of Steam's processes", and at the end "steam gpu memory: back in"; afterwards all three processes in KGSL's
  "foreground" with nothing pushed out. Steam focus worked on the GPU screen (the game got its controller
  layout), and the game ran as before.

Left for the GPU screen to become the default: the app's Steam button (show and hide, minimize and restore
Steam's windows, react to a swiped card, the library's own window), the app's closing of Steam's window after a
launch (`CloseLargeXWindows`) as a minimize, and the dialog capture and QR sign-in checked on this screen.

**The Steam button (2026-12-07, app 0.3.101, written, not yet on the phone).**
- **Where:** the library's header, beside Settings (`stock_store` icon, "Steam"), shown only while hidden Steam runs
  on the GPU screen (`SteamScreen.available`: display `:50` has P18's `_XWAYLAND_SHOWN`).
- **Show** (`SteamScreen::show`): `_XWAYLAND_SHOWN` 1, then Steam's minimized windows restored; with none (Steam
  started with `-silent` has shown nothing yet), Steam asked for `steam://open/main`.
- **Away again**, Steam's windows always minimized first, then the screen hidden:
  - going back to the library: its window becomes active (its card in the app switcher), except in the 2 s after
    a show, when Lomiri moves the focus itself;
  - a game in front (also one started from Steam's own Play button): with the library's own hiding in
    `Main.qml`'s `follow()`;
  - the card swiped away: Xwayland hides the screen itself; the app sees `_XWAYLAND_SHOWN` 0 within a second
    and minimizes Steam's windows, which would otherwise go on drawing at 60 Hz unseen;
  - the app ending: its destructor.
- **The library window stays shown** while Steam is (two cards): qtmir stops an app 1 s after its own process
  has no window, and the screen's X server is not the app's process (games avoid that by joining the app with
  `DESKTOP_FILE_HINT`, which a screen started before the app cannot).
- **`CloseLargeXWindows`** (the app putting Steam's window away after a launch or a dialog) minimizes on the GPU
  screen instead of the close request Steam ignores there.
- Not yet: the controller (no button opens Steam; inside Steam the pad works through Steam Input's desktop
  layout), and the Settings switch for `UTDECK_STEAM_SCREEN` (today `user.env` by hand).

**Big Picture on the CPU after Steam started on the GPU screen (2026-12-07, found while trying the button).**
The maintainer: Steam's window accelerated, Big Picture not, and the window accelerated again after leaving Big
Picture. Steam's web log: at Steam's start (16:52:36) Chromium's GPU process exited three times within 5 s on
`vkCreateSwapchainKHR() failed: -3`, and Steam turned GPU drawing off for the session ("Applying workarounds due to
GPU process restarts", "Disabling GPU acceleration: Disabled/CrashCount"). Xwayland's journal at the same second:
"glamor hybris: refusing a 476x466 client buffer: pitch 2048 and 958464 bytes, the driver needs pitch 3072 and
1433600 bytes" (four times). Mesa's X11 swapchain makes each image's pixmap with DRI3 `PixmapFromBuffers`, and a
refusal there fails the swapchain (`VK_ERROR_INITIALIZATION_FAILED`).
- **The driver's row rule, measured:** the port's Xwayland asks the vendor's gralloc for the pitch of each buffer's
  size and refuses another (P7: the vendor's driver takes the pitch from its own rule, not from the buffer). That
  rule was written down as "the width padded to 64 pixels", Turnip's own for linear images. A probe through
  libhybris (`pitch-probe.py` in the session's scratch folder: `eglHybrisCreateNativeBuffer` with Xwayland's usage,
  BGRA_8888, every width from 1 to 3000) found 320 widths that differ: when the padded width is a multiple of 512
  pixels, the driver adds 256.

  | Widths | 64-pixel rule | Driver |
  | --- | --- | --- |
  | 449-512 | 512 | 768 |
  | 961-1024 | 1024 | 1280 |
  | 1473-1536 | 1536 | 1792 |
  | 1985-2048 | 2048 | 2304 |
  | 2497-2560 | 2560 | 2816 |

  So any X11 window of such a width failed on the GPU (a game windowed at 1024x768 too). The earlier tests on `:51`
  passed by luck: no window of Steam's had such a width.
- **Fix, Mesa patch 0017** (`vulkan/wsi/x11`, KGSL builds without libdrm, Xwayland only): when the X server offers
  only the LINEAR layout, a 32-bit swapchain image gets an explicit layout with the driver's row length (padded to
  64 pixels, plus 256 when that is a multiple of 512); Turnip accepts any row length that is a multiple of 256
  bytes. The image's size stays Turnip's (row length times height, in whole pages), which is what the driver needs.
  No comment in Mesa's code (Mesa's rule for AI-written code); the reasons are here.
- **Checked on the Ace 5 (runtime 11.16-20261207.2, only `libvulkan_freedreno.so` changed, `eae9d44a...`):**
  vkcube on the hidden GPU screen at 1024x512, 500x500, 476x466 and 2048x300 ran with no error and Xwayland refused
  nothing; 1024x512 and 500x500 had failed before in the same place (`demo_prepare_buffers: Assertion '!err'`,
  earlier logs in `utdeck-probe/input/`, unexplained then). The screen read back during the 1024x512 run shows the
  cube right, no shear. Steam restarted on the GPU screen kept GPU drawing on (no swapchain error, no GPU process
  exit; Steam had saved nothing about the earlier switch-off).

**Big Picture on the GPU: smooth (2026-12-07, the maintainer), and a fix to the Steam button (app 0.3.102).** Leaving
Steam with Exit in Big Picture ended hidden Steam while its GPU screen ran on; the button then asked Steam's own
binary for a window, which with no Steam running started a new client from the app, without `steam-run.sh`'s
environment ("Fatal error: failed to load steamui.so"). 0.3.102: `SteamScreen` checks that Steam's client runs
(a process of the user named `steam`); if not, the button starts hidden Steam with `steam-service.sh ready` on the GPU
screen ("Starting Steam..." on the library's status line) and shows Steam once it has signed in; a screen left shown
when Steam ends is hidden. (lessons-learned.md, "The Steam button started a broken second Steam".)

**The Settings switch (app 0.3.103, 2026-12-07).** Opening UTDeck after that test put Steam back on Xvfb: the app
starts hidden Steam when it is not running, with the saved setting, and `UTDECK_STEAM_SCREEN=gpu` had only been given
to single starts. The Settings page now has "Steam's own interface" (under "Free Steam's memory during games"):
saved in `user.env` as `UTDECK_STEAM_SCREEN=gpu` (no line at the default, `xvfb`; the page rewrites `user.env`
whole, so a line added by hand would not last), offered only where `/usr/bin/Xwayland` knows `_XWAYLAND_SHOWN`
(P18), and changeable only while no game runs. A change restarts a running hidden Steam (`steam-service.sh stop`,
then `start`), which puts it on the screen chosen; with Steam stopped, its next start follows the setting.

**The button test passed, and Celeste from Big Picture (2026-12-07, app 0.3.103).** After `steam-service.sh` took
`WAYLAND_DISPLAY` as a full path (lessons-learned.md), the switch put Steam on the GPU screen and the button showed.
The maintainer: the button opens Steam, going back to the library's card puts it away, a swiped card hides it, a
game from Steam's Play button gets it out of the way. Celeste started from Big Picture: one card in the app switcher
(the game), Steam told the game is in front, Steam's group 1166 MB -> 352 MB in RAM, its X server 51 MB -> 17 MB,
"steam gpu memory: 356 of 368 MB pushed out" and still out during the game, Big Picture minimized and the screen
hidden. At the end: "steam gpu memory: back in", the small cores given back. Two things to change:
- the game ended back in the library, not in Big Picture where it was started (a Steam Deck goes back to Big
  Picture);
- Steam put Big Picture up again by itself inside the hidden screen (2 % of a core and an idle GPU while nothing
  changes, but its GPU memory held, and anything moving would draw unseen).

**App 0.3.104:** `SteamScreen` minimizes any large window of Steam's mapped on a hidden screen at each poll (not
while the app waits on a Steam dialog, which Steam may draw in its main window: `keepWindows`, from
`steamLaunch.waitingForUser`), so a hidden screen has nothing drawing; a swiped card falls under the same rule. A
game that comes to the front while Steam's screen is shown hides it (`hideForGame`) and brings it back over the
library when it ends (`gameEnded`); a game started from the library still returns to the library. The app's
self-check after a game (quit if Lomiri has not made the library active within 6 s) counts Steam's screen shown as
the app's window.

**0.3.104 on the Ace 5, then 0.3.105 (2026-12-07).** The maintainer: Steam opens from the button, going back to the
library's card puts it away; Celeste from Big Picture ended in the library again, but with Steam's card there and
working. The journal: the library window was shown at 18:21:07.325, Steam's screen 20 ms later, and Lomiri made the
library active at 07.510, over Steam (the library's own `requestActivate`). 0.3.105 brings Steam's screen back only
once the library is active again (at most 3 s later), the order the button uses, where Steam comes up in front.

**0.3.105 checked (2026-12-07):** Celeste started from Big Picture ended back in Big Picture (the maintainer); the
journal: the library active at 18:26:40.883, Steam's screen shown 6 ms later, the library inactive at .029. During
the game 333 of 333 MB of Steam's GPU memory was pushed out, "back in" at its end.

**What is left in 8.8 (planned 2026-12-07, with the maintainer's three wishes first):**

| | Step | What it needs |
| --- | --- | --- |
| A | **Big Picture by default** (the maintainer) | The button opens Big Picture (`steam://open/bigpicture`) unless a minimized Big Picture can be restored; "Exit Big Picture" in Steam's own menu goes back to the library (Steam's desktop window then mapped is minimized and the screen hidden) instead of showing the desktop window. Small, in `SteamScreen` |
| B | **Dialogs on the GPU screen** (the maintainer: agreements and installs, today pictures of Xvfb cut out in software) | While the app waits on a Steam dialog (`steamLaunch.waitingForUser`), show Steam's screen itself, with the dialog in front, instead of the captured picture: drawn by the GPU, at full sharpness, touched directly, also when Steam draws the dialog inside Big Picture. Back to where it was when the wait ends. To measure first: where Steam draws each kind (its own window, its main window, inside Big Picture), and whether the capture works on the GPU screen at all (`XGetImage` there reads through the GPU). The QR sign-in (stage 4.2) and the first update (stage 4.2, on Xvfb) are checked with it |
| C | **A controller button for Steam** (the maintainer) | The free buttons in the library are Guide, LS and RS. Guide is the natural one (the Steam Deck's Steam button), but Steam reads the pad itself and by default opens Big Picture on Guide, inside the hidden screen. To measure first what Guide does today with the library in front. Then either UTDeck takes Guide (and Steam's own Guide handling is left alone or turned off), or Steam's own Guide is let through and UTDeck shows the screen when Big Picture comes up while the library is in front. Also: the way back from Steam to the library with only a controller (Big Picture's menu, "Exit Big Picture", after A) |
| D | **Typing** | Lomiri's on-screen keyboard and a rootful Xwayland: whether it reaches Steam's text fields (store search, chat); Big Picture has Steam's own keyboard |
| E | **The GPU screen as the default** | `UTDECK_STEAM_SCREEN=gpu` in `defaults.env`, with `steam-service.sh` also checking that the Xwayland is the port's (it knows `_XWAYLAND_SHOWN`, as the app does), so a port without P18 stays on Xvfb; the first-time setup on the GPU screen; the 8.8 exit test (store, a game's page and Big Picture by touch and controller, a game with Steam's memory down, Steam again after it) |
| F | **Releases and notes** | Runtime 11.16-20261207.2 (Mesa 0014-0017) and the app published for users; tell the port its "64 pixels" pitch rule is incomplete (the driver adds 256 at multiples of 512); `x11-with-the-gpu.md` and `graphics-paths.md` brought up to date; the 8.8 test files in `utdeck-probe/input/` removed from the phone |

Order: A (small, and B and C behave differently with Big Picture as the default), then B, C, D, E, F.

**A, Big Picture by default (app 0.3.106, 2026-12-07, written).** Big Picture's window is told from Steam's desktop
window by its `_NET_WM_NAME` ("Steam Big Picture Mode", class `steamwebhelper`) or, for a Steam in another language,
by covering the whole screen (Big Picture 2780x1264, the desktop window 2780x1200 every time it was seen). The
button restores a minimized Big Picture or asks Steam for `steam://open/bigpicture`, and minimizes any desktop
window that is mapped. While the screen is shown, Big Picture gone after it had come up (Steam's own "Exit Big
Picture", which maps the desktop window instead) means back to the library: Steam's windows minimized, the screen
hidden. Not while a Steam dialog is waited on.

**A checked (2026-12-07, 0.3.106, the maintainer):** the button brought back the minimized Big Picture where it was
left (Celeste's page), "Exit Big Picture" went back to the library with no Steam card left, and the next tap opened
Big Picture anew through Steam.

**The button with Steam's switch off (app 0.3.107, 2026-12-07).** With "Run Steam in the background" off, Steam and
(since `steam-service.sh stop` ends it too) its GPU screen are stopped, so the button was gone. It is now offered
whenever "Steam's own interface" is on and Steam is installed (`SteamScreen` reads `UTDECK_STEAM_SCREEN` from
`user.env`, else `defaults.env`, at each poll); a tap then starts Steam and its screen (`steam-service.sh ready`,
"Starting Steam..."), or restarts a Steam that runs on Xvfb, and shows Big Picture once Steam has signed in. Steam's
screen shown counts as Steam in use, as a game does (`Setup.steamInUse`): with the switch off Steam is not stopped
under it, and is stopped 45 s after it is put away. The switch's text says so ("A Steam game, or the library's
Steam button, still starts Steam while it is used").

**0.3.107 on the Ace 5 (2026-12-07):** with the background switch turned off, Steam stopped at 18:55:48 and the
button stayed; a tap started Steam and its GPU screen at 18:56:05 (Steam signed in by itself, so quickly) and
showed Big Picture at 18:56:12; back to the library at 18:56:30. The stop 45 s later was not seen: the maintainer
turned the background switch on again within that time, and Steam then rightly stays.
Repeated with the switch left off: Steam stopped at 18:58:49, the button started it at 18:59:08, Big Picture at
18:59:15, back to the library at 18:59:32, and Steam and its screen stopped by themselves at 19:00:21 (the 45 s,
then Steam's own shutdown).

**B, measured: an install from UTDeck's Steam library page (2026-12-07, 0.3.107).** A window watcher on `:50`
(`winwatch.py` in the session's scratch folder: every window of Steam's, its size, map state, minimized or not, name,
and `_XWAYLAND_SHOWN`, every 0.5 s) and Steam's console log (only its `steam://` lines): Steam started on the GPU
screen at 19:10:47; the maintainer opened Big Picture with the button (19:10:54, `steam://open/bigpicture`) and left
it (19:11:12), and the rule of A put Steam's desktop window, which Steam brings up in its place, away; the install
request reached Steam at 19:11:33 (`steam://install/...`). Steam drew its install dialog inside its desktop window
(no window of its own came), which was minimized, so the dialog page's capture showed black (the maintainer: "the
usual text but a completely black area"). Capturing the GPU screen itself works (the vkcube grab of 0017's check).

**B, built (app 0.3.108):** on the GPU screen the dialog page shows no picture: it brings up Steam's screen with
Steam's desktop window (restored; Big Picture when there is no desktop window, as when Steam draws the question
inside it), where the question is answered by touch, drawn by the GPU; its "Show Steam's screen" button (or A on a
controller) brings it back after going to the library. While Steam is asked something (`SteamGames.asking`:
`steam-game.sh` runs, then the dialog's wait), Steam's windows stay mapped and hiding the screen only hides it, so
SteamLaunch's capture (kept for noticing that the question is gone) still sees it. When the wait ends the page
closes and Steam's screen goes away again (unless it was shown before). A game started after an agreement answered
this way returns to the library, not to Steam. On Xvfb the page is as before. (Also: `SetupPage.qml`'s picture of
Steam's screen had the id `steamScreen`, which hid the app-wide object of that name inside the page; renamed
`steamPicture`.)

**B on the Ace 5 (0.3.108), and a fix (0.3.109, 2026-12-07).** The maintainer: the install's dialog came up on
Steam's screen, and "Show Steam's screen" brought it back after going to the library; choosing Install closed the
page by itself, Cancel did not. The watcher: Steam's install dialog is a window of its own ("Install"), 1080x960 at
the GPU screen's 2x. Every size rule in UTDeck that tells Steam's main window from a dialog (at least 1000x500, made
for Xvfb at 1x) took it for a main window: the capture's check looked for the question's box in it, and after Cancel
in Steam's store window, whose page passed for a box, so the wait never ended; and in the earlier attempt
(19:22:41) the app had minimized the Install window itself, as it would any large window on a hidden screen
(`steam-service.sh`'s minimize after a launch would do the same to a large agreement). Fix: Steam's main window
on the GPU screen is at least 90 % of the screen's width and 70 % of its height (`SteamMainWindowSize`, in the app
and in `xwin.py`; Xvfb keeps 1000x500); and once a question came in a window of its own, the wait ends when that
window is gone, whatever Steam's main window shows.
0.3.109 on the Ace 5: Steam's screen shown with the Install window at 19:33:13, Cancel at about 19:33:15 (the window
gone), the page closed and the screen hidden with Steam's window minimized at 19:33:17.5, the library active again.

**C, the controller button (2026-12-07).** Measured first, Steam running on the hidden GPU screen with the library in
front: each Guide press only switched the pad to Steam's "guide button chord" layout (`chord_ps4.vdf`, app 443510)
while held and back to the desktop layout (app 413080, an empty one, `empty.vdf`); nothing on Steam's screen (the
watcher), nothing seen (the maintainer). So UTDeck takes Guide in the library, as F4 (app 0.3.110): it shows Steam
as the header's button does, and the library's button hints name it ("Guide: Steam", "PS: Steam", "Home: Steam")
while the button is offered. Inside Big Picture, Guide stays Steam's (its own Steam menu, with "Exit Big Picture",
which returns to the library since A), as on a Steam Deck.
0.3.110 on the Ace 5, controller only (the maintainer: all three steps passed): Guide in the library opened Big
Picture at 19:40:44 (`steam://open/bigpicture`); Guide in Big Picture, "Exit Big Picture", back in the library at
19:41:16; Guide again (19:41:21), Celeste started from Big Picture with the pad, its window in front at 19:41:43
(the screen hidden), and back in Big Picture at 19:42:00 when it ended. (Too short a game for Steam's memory to be
pushed out: that waits for 20 s with the game in front.)

**D, typing (2026-12-07):** Big Picture's own keyboard works on the GPU screen (the maintainer; no error in the
journal, no buffer refused, Steam's GPU drawing still on). Lomiri's keyboard in Steam's desktop window was not tried:
that window now comes up only for Steam's dialogs (installs, agreements), which need no typing (the maintainer: the
desktop window has no other use here). The one place left where it matters is Steam's sign-in window, which the app
handles with its own sign-in (QR code, typing through X as the fallback): checked with E.

**E, point 1: the GPU screen as the default (app 0.3.111, 2026-12-07, written).** `defaults.env` says
`UTDECK_STEAM_SCREEN=gpu`. `steam-service.sh` uses the GPU screen only where it works, else Xvfb as before: the
phone's Xwayland knows `_XWAYLAND_SHOWN` (the port's P18: without it its window would show at once), the runtime has
`gl/libGLX_utdeck.so.0` (without it Steam's web helper would draw with the system's Mesa 24: the Big Picture crash
and 768 MB of placeholder images), and Lomiri's Wayland socket and the panel's size are there. The app offers the
Steam button on the same conditions (a tap where `steam-service.sh` would pick Xvfb restarted Steam there on every
tap). The Settings switch shows on by default; a user's own "off" goes to `user.env` as `xvfb`.
0.3.111 on the Ace 5: the app put the new `defaults.env` (`gpu`) and `steam-service.sh` in place; the switch off
restarted Steam on Xvfb (20:02:43), on again on the GPU screen (20:02:57, started hidden), and `user.env` then had no
`UTDECK_STEAM_SCREEN` line left: the GPU screen came from the default.

**E, the longer game (2026-12-07, 0.3.111, Steam on the GPU screen by default):** Big Picture opened and used, then
Celeste started from it and played (its window in front from 20:11:40 to 20:13:28). Its log: Steam told the game is
in front; "steam cores: 16 of hidden Steam's processes and its X screen on cpu 0,1"; "Steam's group
(utdeck-steam.service) 1642 MB -> 222 MB in RAM, swap 0 -> 705 MB, in 1 s"; "its screen's group
(utdeck-xwayland.service) 54 MB -> 19 MB in RAM"; "steam gpu memory: 241 of 241 MB pushed out, in 3 of Steam's
processes"; at the end "back in", the small cores given back, and back in Big Picture at 20:13:28 (the journal).
Afterwards all three of Steam's GPU processes in "foreground", nothing left pushed out.

**E, signing in on the GPU screen (2026-12-07, 0.3.111):** the maintainer signed out in Big Picture's menu (20:17:56:
Steam restarted, its screen hid as Steam ended), Steam's "Sign in to Steam" window (1400x880, below the main-window
size there, so left mapped) came up on the hidden screen at 20:17:59, UTDeck's QR page showed its code, the Steam app
on another phone signed it in (20:18:32), and Big Picture worked again afterwards. One gap: the library's "Steam is
signed out" notice came only after the app was restarted. The app read the setup's steps (`utdeck-setup.sh check`,
the "signin" step among them) at its start, in Settings and on the starting page; a sign-out could only happen
outside the app before 8.8. App 0.3.112 checks again in the background (about 0.4 s, not waited for) each time the
library comes back to the front.

**F, releases (2026-12-08):** runtime 11.16-20261207.2 published as a pre-release (`runtime-11.16-20261207.2`, the
download checked against its SHA-256), and app 0.3.113 as the latest release (`v0.3.113-alpha`, the same code as
0.3.112 with `runtimes.list` naming the new runtime, so phones see its update). Both tagged at 65d8348. The two GPU
documents (`x11-with-the-gpu.md`, `graphics-paths.md`) brought up to date, and the port's "64 pixels" row rule
corrected in UTDeck's copy of its notes (the note for giuliac-ut handed over).
The phone cleaned up afterwards (the maintainer's OK): the 8.8 test files in `utdeck-probe/input/` (the Mesa test
builds, the measuring scripts and their logs, the window watcher, the row-length probe, Valve's backed-up
`steamwebhelper.sh`) and `utdeck-probe/apitrace/`, plus the earlier stages' backups of files hand-installed into the
removed runtime 20261203.3 (all in runtime 11.16-20261207.2 now); app 0.3.113 installed.

**8.8 done (2026-12-08).** Steam's own interface runs on the GPU by default where the port allows it, and the exit
test is met: Big Picture and Steam's dialogs by touch and by controller, smooth; a game started from Big Picture with
Steam's memory (RAM and GPU) out of its way and back after it; Steam again after the game. Left open, for when they
come up: an agreement before a game's first start, answered on the GPU screen (the install dialog's path, expected
to work the same); the port correcting its own notes on the row rule.

