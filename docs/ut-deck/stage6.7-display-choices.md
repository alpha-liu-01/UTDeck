# Stage 6.7: the display choices in the app

Roadmap items F9 and F10 ([stage6-roadmap.md](stage6-roadmap.md)): the app's frame rate limits and
resolutions were stone's and the Nothing Phone (1)'s. Started 2026-11-30, on the OnePlus Ace 5, while
the maintainer works on the port's P1.

## Terms used here

- *Even limit* = a frame rate limit that divides one of the panel's refresh rates, so every picture
  stays on the screen for the same number of refreshes (45 fps on a 90 Hz panel: two each). An uneven
  one (28 on a 60/90/120 Hz panel) shows some pictures longer than others, which looks like stutter.
- *The display service* = the port's `io.github.alphaliu01.utdeck.DisplayTiming1` (D-Bus, system bus):
  its `Modes` property lists the panel's refresh rates, and `RequestCap` switches the panel to the
  lowest mode a limit divides while the game runs (`game-run.sh` uses it since stage 5.2).

## What was there

| | The app | On the Ace 5 |
|---|---|---|
| Frame rate limits | off, 28, 30, 40, 45, 48, 60, a fixed list (each divides a rate some phone's panel offers: 144/5, 60/2, 120/3, 90/2, 144/3, 60) | the service's modes: 60.0897, 90.1315, 120.179 Hz; 90 and 120 not offered, 28 and 48 fit none of them |
| Resolutions | native, 1200x540, 1600x720, 1920x864, 2000x900, a fixed list for a 2400x1080 panel | the panel is 2780x1264 (1264x2780 in its own portrait), so Wine's screen-shaped modes are other sizes and the app's four are not among them |

Wine patch 0008 adds the screen-shaped modes: the heights 540, 720, 864 and 900, each as wide as the
panel's shape makes it, rounded down to a multiple of 8, below the panel's height and wider than 16:9.
`setmode.exe` (`utdeck-compat`) can only set a mode Wine has:

| Panel | 540 | 720 | 864 | 900 |
|---|---|---|---|---|
| 2400x1080 (stone, the Nothing Phone (1)) | 1200x540 | 1600x720 | 1920x864 | 2000x900 |
| 2780x1264 (the Ace 5) | 1184x540 | 1576x720 | 1896x864 | 1976x900 |

## The change

- `GameSettings::fpsLimitChoices()`: reads the service's `Modes` (Qt's D-Bus, now linked: `Qt6::DBus`;
  1 s at most, none without the service). With them: every whole rate one of the modes divides within
  1 % (the service's own test), down to 24 fps, and the old list's others, marked uneven. On the Ace 5:
  24, 28 (uneven), 30, 40, 45, 48 (uneven), 60, 90, 120. Without the service: the old list, unmarked.
- `GameSettings::resolutionChoices()`: native, then patch 0008's sizes computed the same way from Qt's
  screen (its size times its pixel ratio, the longer side across); where that is not a plausible panel
  (shorter side under 600), the old 2400x1080 list. On stone and the Nothing Phone (1) the formula gives
  the old list itself.
- Both settings pages (the game's and Settings) build their lists from these; a limit or a resolution
  stored before and not in the list is added to it, so opening and saving a page does not drop it. The
  note under the limit explains even limits where the service is there, the old note elsewhere.
- A stored limit is any whole number from 15 to 240 or `off` (the app's check and `game-run.sh`'s, which
  took only the old seven before).
- App 0.3.69.

## Checked on the Ace 5 (2026-11-30)

App 0.3.69 installed, the new `game-run.sh` pushed. The maintainer, on a game's settings page:

- Resolution: native, 1184x540, 1576x720, 1896x864, 1976x900: Qt reads the panel's real size under
  Lomiri (so the 2400x1080 fallback was not used), and the sizes are Wine's.
- Frame rate limit: the service's list as above, 28 and 48 marked uneven.

Wine's side, `setmode.exe` in a test prefix (`prefix-utdeck-gfx`, landscape, as `utdeck-compat` runs
it): 1184x540, 1576x720, 1896x864 and 1976x900 each "set and stored" at 120 Hz; the old list's
1600x720 "no 1600x720 mode (current 2780x1264)". So before this stage a resolution chosen in the app
did nothing on this phone. The prefix set back to native.

The limits 90 and 120 end to end (the service switching the panel, the limiter holding the exact
rate) were measured in stage 6.3 with `gltest` (F12: 90 and 120 reached exactly under a limit); the
app now offers them and `game-run.sh` takes them.

Left: on stone, the lists as before (no service there: the old limits, unmarked; its 2400x1080 panel
gives the old resolutions), checked at its next connection.
