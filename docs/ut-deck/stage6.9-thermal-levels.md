# Stage 6.9: a thermal balance level per game

Roadmap item F13 ([stage6-roadmap.md](stage6-roadmap.md)). Started 2026-11-30, on the OnePlus Ace 5, moved
before 6.6 the same day (the maintainer): in every run since 6.3 the thermal rules set the frame rate from
minute 2 or 3, so which part of the chip gives way when the phone is hot matters more than where UTDeck's
threads run.

## Terms used here

- *Thermal balance level* = the port's choice of which parts slow down first when the phone is hot. The
  temperature limits are the same at every level (on the Ace 5: 55 °C, then 62 °C on `skin-msm-therm`);
  a level only changes the order. On the Ace 5: 1 cpu-max (the GPU and the A720s first, the X4 last,
  the boot's rules), 2 cpu, 3 balanced, 4 gpu, 5 gpu-max (the GPU last, not below 680 MHz).
- *The vendor's clock caps* = limits the vendor's start-up script puts on the A520s and A720s (1.8 of 2.27
  GHz, 2.7 of 3.15 and 2.96 GHz on the Ace 5); Android's performance service lifts them while a game is
  in front, and nothing did on Ubuntu Touch until the port's P1.
- *The hold* = a request to the port's `io.github.alphaliu01.utdeck.Performance1` service (D-Bus, system
  bus): the caps lifted and a level set for as long as the requesting process runs; the newest hold
  wins; after the last one, the vendor's caps and the port's default come back. Details in
  [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P1.

## Step 1: `game-run.sh` holds the service

`tools/ut-probe/game-run.sh`, after the display request: where the phone offers `Performance1`, the script
calls `Hold(level, its own pid)`; it waits for the game, so the hold lasts as long as the game (and the
programs the game hands over to). `UTDECK_THERMAL_LEVEL`, from the game's settings or the user's: 0 or
unset = the port's default, 1-5 = a level, `off` = no hold (the vendor's caps and the boot's rules, for
comparisons). Steam's install scripts (`UTDECK_SETUP_RUN=1`) get no hold. The log says
`performance: held (hold N), thermal level L name, the clock caps lifted`, or why the hold was refused; a
phone without the service gets nothing and no line.

Checked before the push: the script's syntax (`sh -n`), and the parsing against the phone's own answers
(`Levels` is `a(us) 5 1 "cpu-max" 2 "cpu" 3 "balanced" 4 "gpu" 5 "gpu-max"`; the service is activatable).

### Checked on the Ace 5 (2026-11-30)

`game-run.sh` pushed (the maintainer's OK), Stray set to `UTDECK_THERMAL_LEVEL=4` in its `utdeck-env` (the
file before kept as `utdeck-env.before-6.9`):

- The log: `performance: held (hold 1), thermal level 4 gpu, the clock caps lifted`; the service: `Level`
  4, `Boosting` true. The phone was already past 55 °C (skin 61 °C 3 minutes in), and thermal-engine
  stepped the A520s, both A720 clusters and the X4 down together every 5 s while the GPU stayed at 903
  MHz: level 4's rules. When Stray closed: the hold ended, level 1 back, the lock released.
- **But the caps were not lifted.** `sched_fmax_cap` read the vendor's `1804800 2707200 2707200
  2147483647` whenever it was read in the game, while the service still held its perf lock.
- A hold from a shell (the maintainer's OK; `Hold(1, a sleep process)`, level 1, so thermal-engine is not
  restarted; the caps read every 1 s, then every 0.2 s): the caps lifted at once, and back to the
  vendor's after 6.2 s and 9.4 s, the service still holding the lock both times. So neither the level
  switch nor a fixed timeout.
- Why: Android's container runs in a pid namespace of its own (its init is pid 1 inside, 1856 outside;
  the perf HAL 839 inside, 3453 outside). The service passes the HAL its own thread and process id, as the
  vendor's client does, but 48611 does not exist inside the container. The HAL checks its clients
  (`/proc/%s/status` in `libqti-perfd.so`, with "Client %u does not exist, remove lock (handle=%d)
  associated with client") and drops the lock at its next check. The port's earlier tests (15 s and 10
  s) read the caps before or near that check.

This was the port's to fix (its P1, a second follow-up in
[stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md)); UTDeck's call is right as it
is. Fixed the same day in image `7c8a38d7...`: for each lock the service starts a keeper process inside
the container, whose pid there is the lock's client.

### Checked again on image `7c8a38d7...` (2026-11-30)

Stray at level 4 (the first run of step 2 below): the log said `held (hold 1), thermal level 4 gpu`, and
`tools/ut-probe/caps-watch.sh` (the caps, the skin and the level once a second) read the caps lifted
(`2147483647` on all four clusters and the partial halt cap) in all 562 samples, from 11:46:17 to the
end at 11:56:25. Afterwards: level 1, `Boosting` false, the vendor's caps. The first minute was not
sampled: Steam started a short `game-run.sh` of its own (6 s) before the game, and the first version of
the sampler stopped when that one ended; the sampler now waits for the next. Step 1 is done.

## Plan

Replanned 2026-11-30 after Stray's and Tales of Arise's levels (the measurements below; the reasons and
the maintainer's answers in [stage6-roadmap.md](stage6-roadmap.md), 6.9 and "Answers from the maintainer
(2026-11-30, after Stray's and Tales of Arise's levels)").

What the runs showed: at a skin limit the phone can spend about a fixed power, and a level only decides
who loses it. The thermal engine steps every device down from the top once per 5 s, so the mix it lands
on follows the step counts (the GPU 12 steps, the CPUs about 30) and the order, not what the game needs:
Stray at level 4 ended with the X4 at its floor and the A720s at 499 MHz while the GPU had room; Tales of
Arise at level 1 with the X4 at 3.3 GHz and the A720s at 499 MHz while two of its threads needed fast
cores. Both games use 2-2.5 cores in all, no thread a full one.

1. Done: the hold in a real game (step 1 above).
2. Done: the levels for Stray (1, 4, 3; level 4 best) and Tales of Arise (1, 2; level 2 best, at 62 °C).
   Level 3 for Tales of Arise and Ys IX's levels are dropped for now: the next steps change what a
   level has to do.
3. **A power reading**: the phone's whole draw, from the USB input (`usb/current_now` and
   `voltage_now`) and the battery (`battery/current_now`, positive while it discharges, and
   `voltage_now`), in the `.sensors` log, so each setting gets a power number in a few minutes, without
   waiting for the heat. Done 2026-11-30: `game-run.sh`'s sampler adds `in_mW` (the charger input),
   `bat_mW` (what the battery gives, negative while it charges) and `power_mW` (their sum: the phone's
   whole draw, the charger's loss included); the sign of the battery's current is learnt from the first
   sample that can only be a discharge (corrected after the first run, step 4 below). The battery's voltage does move (4167 then 4225 mV). Checked on
   the phone with the sampler alone, idle with the screen off: in 2145-2159 mW, the battery taking
   1816-1913 mW, the phone 239-329 mW. Pushed (the maintainer's OK), `game-run.sh` `57d34d42...`.
4. **Frame caps and the boost**, no port change: Stray at 30 fps (60 Hz) at level 4 and Tales of Arise at
   45 fps (90 Hz) at level 2, each with the boost at 1024, 512 and 0. With a cap a core is idle part of
   each frame, and a floor of 1024 still runs it at its ceiling while it works; a smaller floor lets the
   governor choose a lower, cheaper clock.
   Stray done (step 4 below): the boost at 1024 and at 0 drew the same power at the same full clocks, so
   the governor, not the boost, runs them at the top; 512 is skipped. Tales of Arise at 45 fps waits for a
   clock profile (step 6), which is where the power is saved.
5. **The port** (giuliac-ut, the maintainer): the skin stages at 62/66 °C with a guard on the battery's
   temperature (below the vendor's 53 °C charging threshold, with a margin); and a clock profile in
   `Hold`: ceilings for the X4, cpu2-4, cpu5-6, the A520s and the GPU through the kernel's user limits
   (`scaling_max_freq`, the GPU's `devfreq/max_freq`), the same files the level-switch bridge writes,
   each a value of the device's own table.
   Done in the port the same day (image `23d2818b...`; the port's own account in
   [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P1): stage 1 at 62 °C
   (released below 60), stage 2 at 66 °C (below 63), the battery guard at 50 °C (below 48) on every device
   at every level, level 1 (the boot's) included; `Performance1` version 2 with `HoldProfile(u level,
   a(su) ceilings, u pid) -> (u id, a(su) set)` and the properties `Tables` and `Ceilings`. Checked from
   UTDeck after the image's boot (read-only): `Version` 2, `Level` 1, `Ceilings` empty, every user limit
   at the top of its table, the vendor's caps; `Tables` lists the four policies and the GPU in kHz (the
   X4's 35 entries with its boost clocks to 3302400, the GPU's 12 from 231000 to 903000); the engine's
   active rules are the new level 1 (four at 62 °C, the X4 at 66 °C with its 2496 MHz floor, five on the
   `battery` zone at 50 °C), and the `battery` zone reads the battery's own temperature (33300 against
   the charger's 333); each of the four other level files has 10 sections, its floors as before and the
   five battery rules. **The runs above were at 55/62 °C**, so runs from here on are compared with each
   other, not with them.
6. **Clock profiles in UTDeck**: `game-run.sh` asks for the game's profile with its level; Stray and Tales
   of Arise measured with a profile and their cap (for example Stray: 30 fps, the X4 2.5 GHz, cpu2-4 2.0
   GHz, the GPU 500 MHz), against the same cap without one; then Ys IX.
   `game-run.sh` done 2026-11-30: `UTDECK_CLOCKS` in the game's `utdeck-env`, device:kHz pairs separated
   by commas (the devices and clocks of the service's `Tables`), for example
   `UTDECK_CLOCKS=policy7:1939200,policy2:1920000,gpu:578000`. With it the hold is a `HoldProfile`, and
   the log says what the port set (`performance: clock ceilings (kHz) ...`); a malformed pair is logged
   and left out, and a port without `HoldProfile` gets a plain hold and a log line. The app's page keeps
   the line (its advanced box) when it saves. Tested on the PC with a stand-in `busctl` (a profile, a
   port without it, none, malformed pairs), then live on the phone for 2 s with five ceilings: the port
   set all five as asked (`scaling_max_freq` and the GPU's `max_freq` at those values), and at the
   release `Ceilings` was empty, `Level` 1 and every limit at the top of its table. Pushed (the
   maintainer's OK), `game-run.sh` `7e6e729a...`.
7. **The setting in the app**: the frame cap, the level and the profile as one choice on the game's
   settings page, each game's default the one that measured best.
   Designed 2026-12-01: see the order's step 5 below.

Replanned again 2026-11-30 after Stray's profile run (step 6 below; the maintainer's OK the same day).
With a profile the 62 °C rules never acted, so the clocks the game gets are the profile's, and the level
is only the safety net underneath. What changes:
- **The level leaves the game's choice.** The app's setting (step 7) is the frame cap and the profile;
  the level stays fixed underneath.
- **A shipped profile is not written in one phone's kHz** (the stage's rule: never by phone name; other
  ports have other tables, stone has no `Performance1`). The maintainer's recipe described by role and
  share of each device's own table (`Tables`): the biggest core and the larger middle cluster at about
  60 % of their top clock (the Ace 5: the X4 1939 of 3302 MHz, 59 %; cpu2-4 1920 of 3149 MHz, 61 %),
  the other clusters near the bottom of theirs (cpu5-6 1075, the A520s 672 MHz), the GPU at about 64 % of
  its top (578 of 903 MHz). `game-run.sh` works the ceilings out from `Tables`, each rounded down to an
  entry; `UTDECK_CLOCKS` stays as a game's exact override.
- **The boost is off whenever a profile is set**: under a ceiling a floor of 1024 only pins the cores at
  the ceiling while the cap leaves them idle part of each frame. 6.6's step 3 (the floor's size) mostly
  drops out.
- **6.6's step 2 (the game off the small cores) may matter more**: with the A520s capped at 672 MHz a game
  thread landing there runs slower than before (`dxvk-cs` did in an earlier Stray run); checked with
  `thread-load.py` in the next profile run.
  Checked (2026-12-01): under the recipe the game's threads spent 2-5 % of one core on the A520s in play
  in Stray (out of about 282 %; 28 % only while loading shaders), 2 % in Tales of Arise, 4 % in Ys IX.
  The scheduler keeps them off already, so 6.6's step 2 is dropped (the maintainer; stage6-roadmap.md, "6.6 and
  6.8 reviewed").
- **The app needs per-game defaults**: today it has only the global `defaults.env`, so step 7 adds a small
  table of each game's measured cap and profile.
- **One game is not yet "games"**: Tales of Arise (two threads that needed fast cores) and Ys IX are
  still measured with the recipe before it becomes the default.

The order from here:
1. Stray as in step 6 without the profile (30 fps, level 4, boost off, `kmsg-watch.sh` running), about 10
   minutes at the usual spot: do the GPU's `AHB bus error` lines come without a profile too? Both profile
   runs had them, and no run without one was logged. Until this is known the profile is not made a
   default.
2. Stray at the usual spot with the profile and the GPU one step higher (629 MHz): the usual spot was at
   the profile's edge (the GPU 90 %, the X4 89 % busy, 14 seconds with a long frame in minute 3), with
   about 10 °C of room under the 62 °C rules.
3. The relative profile in `game-run.sh`.
   Done 2026-11-30: `UTDECK_CLOCKS=auto`, alone or with pairs that replace its
   value for their device (`auto,gpu:680000`). The ceilings come from the service's `Tables` and each
   policy's `cpu_capacity`, by role: the biggest core at 60 % of its top clock, the next largest cluster
   at the same clock ("a similar clock", the maintainer's words), the smallest cores at 30 %, any cluster
   in between at 37 %, the GPU at 70 %, each rounded down to an entry of its own table. On the Ace 5's
   tables it gives exactly the measured profile (policy7 1939200, policy2 1920000, policy5 1075200, policy0
   672000, gpu 629000); with no `Tables` (the service's version 1) it is left out and logged. Tested with
   a stand-in `busctl` on the Ace 5's real tables and core sizes, on made-up two- and three-cluster
   layouts, with overrides, a malformed pair and a missing core size. The fractions are fitted to one
   phone and one game; other phones' values are a starting point, measured before they become a default.
   Pushed (the maintainer's OK), `game-run.sh` `41a4b1d4...`, then checked live for 2 s with the script's
   own hold code: the log gave the five values above, the port set them all (`scaling_max_freq` and the
   GPU's `max_freq`, its `Ceilings` property the same), level 4; at the release every limit was back at
   the top of its table, `Ceilings` empty and the level 1.
   Stray's `utdeck-env` on the Ace 5 then set to `UTDECK_CLOCKS=auto` (the same ceilings as the explicit
   line it replaced), so its next run tests `auto` end to end.
4. Tales of Arise at 45 fps with the recipe, then Ys IX.
   Set up 2026-11-30 (the maintainer's OK): Tales of Arise's `utdeck-env` on the Ace 5 was only
   `UTDECK_THERMAL_LEVEL=2`, which left the boost at the global default (`defaults.env`: 1024); now
   `UTDECK_THERMAL_LEVEL=2`, `UTDECK_FPS_LIMIT=45`, `UTDECK_BOOST=0`, `UTDECK_CLOCKS=auto`. With
   `thread-load.py` running, to see whether its two busy threads land on the A520s, capped at 672 MHz.
   Ys IX set up 2026-12-01 (the maintainer: 45 fps): it had no `utdeck-env`; now
   `UTDECK_THERMAL_LEVEL=4`, `UTDECK_FPS_LIMIT=45`, `UTDECK_BOOST=0`, `UTDECK_CLOCKS=auto`. Level 4 (gpu)
   as for Stray, since its baseline (stage 6.1) ended held by the GPU and the A720s; under the profile the
   level is only the safety net.
5. The setting in the app (step 7) with per-game defaults.
   Designed 2026-12-01 with the maintainer (the four answers below, all yes). Measured recommendations so
   far, all at the usual spot on the Ace 5: Stray 30 fps, `auto`, level 4 (4.5 W in play, 30 fps for 21
   minutes at its heaviest spot); Tales of Arise 45 fps, `auto`, level 2 (4.2 W, steady); Ys IX 40 fps,
   `auto` with the X4 at 70 % of its top, level 4 (6.1-6.2 W, steady 40 in a 3.5-minute run cut short by
   the game's own crash).

   **Today** (read 2026-12-01): a game's `utdeck-env` is written by the game's page
   (`GameSettingsPage.qml`, `GameSettings.cpp`), which knows 12 settings, each with its own control, and
   writes no line for a setting at its default, so a newer `defaults.env` still reaches the game; every
   other line is kept as typed in the page's advanced box (`UTDECK_THERMAL_LEVEL` and `UTDECK_CLOCKS`
   survive there, unknown to the page). `game-run.sh` takes each setting from the first of: the game's
   file, `user.env` (the Settings page, `UTDECK_*` names only), `defaults.env`. The boost is a switch
   (on = 1024, off = 0), so another value (512) shows as on and is lost at the next save.

   **The design:**
   1. **Recommendations shipped with UTDeck**: a file `game-defaults.env` next to `defaults.env`,
      installed and replaced the same way, one line per game, its `game-run.sh` label first and its
      settings after it, for example
      `steam-1332010 UTDECK_FPS_LIMIT=30 UTDECK_CLOCKS=auto UTDECK_THERMAL_LEVEL=4`. `game-run.sh` reads it
      after the game's own file and **before** `user.env`: a game's measured recommendation wins over the
      Settings page's frame cap for all games (the maintainer's answer 1), and the game's page shows it.
   2. **Clock overrides by role**: `auto,big:70` = the biggest core at 70 % of its top clock, rounded down
      to its table, with the roles `auto` already uses (`big` the biggest core, `mid` the next largest
      cluster, the recipe's three medium cores, `other` any cluster between it and the smallest, `little`
      the smallest, `gpu`), so a recommendation means the same on any phone (the stage's rule, never by
      phone name; answer 3). On the Ace 5 `big:70` gives 2304000, Ys IX's measured
      value. Exact `device:kHz` pairs stay allowed in a game's own file.
   3. **Only where they were measured**: a recommendation's lines apply only where the port offers
      `Performance1` version 2 with `Tables` (today the Ace 5); elsewhere the game runs as before (answer
      4). A frame cap measured at 90 or 120 Hz (Tales of Arise's 45) would not divide stone's 60 Hz panel.
   4. **The game's page** (answer 2):
      - the frame cap gets "Recommended (N)" as its first choice where the game has one;
      - a new "Performance" choice: Recommended (the measured profile, its values shown), Balanced
        (`auto`), Full speed (no profile, as before stage 6.9), Custom (the `UTDECK_CLOCKS` text);
      - the level is not shown: fixed underneath, from the recommendation or the port's default;
      - "Recommended" writes no line, so a better recommendation in a later UTDeck reaches the game;
        every other choice writes its line;
      - the boost is kept as its number (the bug above fixed), shown as off while a profile is set, and
        `game-run.sh` turns it off under a profile unless the game's own file sets it.
   5. **The phone's hand-made files**: Stray's, Tales of Arise's and Ys IX's `utdeck-env` on the Ace 5 hold
      these values by hand; once the recommendations ship, those lines come out (the maintainer's OK at
      that moment) so the games follow them.

   **Done in `game-run.sh`** (2026-12-01, tested on the PC, pushed with the maintainer's OK: `game-run.sh`
   `6b78adb5...`, `game-defaults.env` `44025ced...`; recommended values a game's own settings override
   are logged too): `game-defaults.env` (the
   three games' lines, each with what decided it) read between the game's own settings and `user.env`,
   only where `Performance1` reports version 2 and has `Tables`, not for Steam's setup runs, and logged as
   `recommended for this game: ...`; the roles in `UTDECK_CLOCKS` (`big`, `mid`, `other`, `little`: 1-100 %;
   `gpu`: 1-100 % or kHz; a bad value logged and left out; roles without `auto` logged and left out); the
   boost set to 0 under a clock profile when its value came from `defaults.env` or `user.env`, kept when
   the game's file or its recommendation sets it. `runtime-push.sh` and the app's `home-files.sh` install
   the new file. Tested with a stand-in `busctl` and the Ace 5's real tables and core sizes: Ys IX's
   line gives the X4 2304000 and the rest as `auto`, Stray's the measured profile; a game's own
   `UTDECK_FPS_LIMIT` and `UTDECK_BOOST` win over its recommendation; the Settings page's 60 fps loses
   to a recommendation but applies to a game without one and on a phone without the service (version 1
   or none); every role at its percentage rounded down to its table.
   Checked on the phone with Stray (01:33): its log said `recommended for this game: (the game's own
   settings instead of: UTDECK_FPS_LIMIT=30 UTDECK_CLOCKS=auto UTDECK_THERMAL_LEVEL=4)`, so the service
   check passed and the line was found; the hand-made file's values ran as before (30 fps at 60 Hz, the
   five ceilings, level 4).

   **Done in the app** (2026-12-01, version 0.3.70, installed on the Ace 5 with the maintainer's OK, its click
   carrying `game-defaults.env` and this `game-run.sh`): `GameSettings` reads the
   game's line of `game-defaults.env` (the same label as `game-run.sh`) where the port offers clock
   profiles (`Performance1` version 2 with a clock table, read over D-Bus), and gives the page
   `recommended`, `performanceService`, `performance` (`""`, `auto`, `off`, `custom`) with `clocks`, and
   the boost's number (`boostValue`, written back as it was when the switch stays on). Two values the page
   now writes and `game-run.sh` understands from `cd805e3e...` on (pushed): `UTDECK_FPS_LIMIT=settings` (the cap
   in Settings over the recommendation's) and `UTDECK_CLOCKS=off` (Full speed over the recommendation's
   profile); tested on the PC (Ys IX: with `settings` the Settings page's 60 fps and its profile; with `off`
   its 40 fps, no ceilings, the boost back). The page: the frame cap's first choice "Recommended (N fps)"
   where the game has one (then "As in Settings (N)" second), a Performance choice (Recommended with the
   profile in words, Balanced, Full speed, Custom with its text field; only where the port offers
   profiles), and the CPU boost's row hidden while a profile applies. `qmllint` finds no errors.
   Checked on the phone by the maintainer (2026-12-01): Stray's page (its own 30 fps, Balanced, no boost
   row), Ys IX's (Custom with `auto,big:70`, 40 fps), a game without a recommendation ("As in Settings"
   first, "Full speed (the default)", the boost row), the boost row coming and going with the
   Performance choice: all as designed. Celeste saved without a change: it had no `utdeck-env`, and the
   save wrote an empty one (as every version of the page does), so it runs as before.
   Then (the maintainer's OK) the hand-made lines came out of the three games' files on the Ace 5
   (`UTDECK_THERMAL_LEVEL`, `UTDECK_FPS_LIMIT`, `UTDECK_BOOST`, `UTDECK_CLOCKS`; copies in the phone's
   `/tmp/utdeck-env-<appid>.before-step5`): Stray keeps only `HODLL=libwow64fex.dll`, Tales of Arise's
   and Ys IX's are empty. They now follow `game-defaults.env`. Step 5 done.

   **Order of the work**: `game-run.sh` first (`game-defaults.env` and where it is read, the role
   overrides in `auto`, the boost off under a profile), tested on the PC with stand-ins and on the phone;
   then the app (`load`/`save` with the recommendation and where each value comes from, the page's two
   choices, the boost's number); then the phone's files.

Every run records the battery's temperature at its start and its end, and runs are compared only with
runs that started close to it.

Measuring conditions (the maintainer, 2026-11-30): the phone on a PC's USB 3 port, no fast charging, the
same in every run. Read on the phone the same day: the port gives it 500 mA (`input_current_limit`), and
during the games the battery discharged about 850 mA, so the phone runs mostly on its battery. The
port's 55 and 62 °C were kept for the runs below; the maintainer has since allowed 62/66 °C (only the
device's safety counts, not the hand), with a guard on the battery (plan, step 5).

Known from the port: a level switch on a hot phone reset the throttling for up to about a minute (the
port's P1 follow-up). Fixed in image `7c8a38d7...`: each throttled device is held at its limit through
the kernel's user limit until the engine is back there. Each measurement starts cool anyway.

## Step 2: the measurements

### Stray, level 4 (2026-11-30)

Image `7c8a38d7...`. Skin 30.8 °C before the start, the phone on the PC's USB 3 port, the usual spot,
standing still, 1280x720, DXVK's limiter at 120, the boost as it is (`uclamp.min` max on the game's
scope). 10.5 minutes from 11:45:19. Per minute of the game's run, from its `.frames` (once a second) and
`.sensors` (every 2 s, each clock as current/allowed maximum, MHz, means over the minute):

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | A520s | GPU: busy, clock/allowed | Skin °C |
|---|---|---|---|---|---|---|---|
| 0 | 64.2, 20.9 (loading) | 9 | 90 %, 3279/3279 | 3116/3148 | 1878/2265 | 44 %, 496/903 | 44 |
| 1 | 42.2, 40.7 | 0 | 91 %, 2958/2968 | 2807/2807 | 1421/1654 | 91 %, 903/903 | 58 |
| 2 | 38.8, 31.2 | 0 | 98 %, 2274/2274 | 1961/1961 | 508/508 | 86 %, 889/903 | 61 |
| 3 | 26.7, 20.8 | 26 | 99 %, 2158/2158 | 918/918 | 397/397 | 76 %, 669/903 | 57 |
| 4 | 26.4, 20.7 | 25 | 99 %, 2186/2186 | 749/749 | 475/475 | 75 %, 621/903 | 55 |
| 6 | 24.1, 20.7 | 46 | 99 %, 2154/2154 | 578/578 | 430/430 | 72 %, 591/903 | 55 |
| 8 | 22.6, 19.5 | 58 | 99 %, 2126/2126 | 527/527 | 387/387 | 71 %, 561/903 | 55 |
| 9 | 21.8, 16.1 | 58 | 99 %, 2116/2116 | 507/507 | 371/371 | 71 %, 539/903 | 55 |

(Minutes 5 and 7 lie between their neighbours; minute 10 includes closing the game.)

What it says:
- **Level 4 did what it says.** The skin passed 55 °C about a minute in, peaked near 61 °C in minute 2
  and then sat at 55 °C; it never reached 62 °C, so the GPU's rule never acted and its allowed maximum
  stayed 903 MHz for the whole run. The A520s and A720s gave way (the A720s down to about 500 MHz), the
  X4 down to its floor (2112 MHz, its middle step).
- **Stray turned from GPU-bound to CPU-bound.** From minute 3 the GPU was 70-76 % busy below its allowed
  maximum (not the limit), while the X4 was 99 % busy at its floor and the A720s at the bottom of their
  range. The frame rate followed the CPU clocks down, 42 fps in minute 1 to 22 in minute 9, and the
  long frames grew with the A720s' fall (0 seconds with a frame over 50 ms in minutes 1-2, 58 a minute by
  minute 8).
- Against the port's P3 run at level 1 without the hold (14-21 fps from about 2 minutes on, the GPU at
  its allowed 231-366 MHz): better, but that run had the caps in place, so level 1 with the hold is the
  real comparison (next).
- So for Stray the balance point lies between the GPU and the CPU, not at the GPU end. Read from the
  port's rule files on the phone: level 5 has the same 55 °C rules as level 4 but without the X4's floor
  (the GPU's 680 MHz floor is in its 62 °C rule, never reached here), so in this run it could only have
  lowered the X4 further. Level 3 puts all five devices on the 55 °C rule, with no floors, so the GPU,
  which has room here, takes part of the cut; whether that leaves the CPU more is what its run would
  show. The maintainer chose levels 1, 4 and 3 for Stray (instead of 1, 4 and 5).

### Stray, level 3 (2026-11-30)

The same conditions, started 12:10:30 with the skin at 47 °C, 25 minutes after the level 4 run (the
maintainer: cooling to 31 °C takes an hour, and every run ends in the same steady state at 55 °C). The
caps lifted in all 755 samples. `tools/ut-probe/thread-load.py` measured the game's threads for 10 s
every minute from 12:14.

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Skin °C |
|---|---|---|---|---|---|---|---|
| 1 | 24.2, 13.9 | 72 %, 2816/2816 | 2622/2644 | 1918/2451 | 1286/1365 | 95 %, 450/450 | 57 |
| 2 | 20.2, 13.7 | 70 %, 2676/2676 | 2477/2499 | 1747/2307 | 1107/1114 | 96 %, 357/357 | 55 |
| 3 | 19.2, 13.9 | 68 %, 2659/2659 | 2517/2572 | 1603/2287 | 1077/1081 | 96 %, 338/338 | 55 |
| 5 | 18.4, 13.8 | 68 %, 2480/2480 | 2386/2425 | 1456/2085 | 747/751 | 96 %, 314/314 | 55 |
| 7 | 17.1, 13.6 | 69 %, 2351/2378 | 2154/2192 | 1368/1720 | 437/437 | 96 %, 286/286 | 55 |
| 9 | 18.8, 13.3 | 75 %, 2241/2241 | 1818/1822 | 1211/1502 | 492/492 | 95 %, 320/322 | 55 |
| 11 | 18.8, 13.6 | 82 %, 2054/2054 | 1520/1542 | 1086/1224 | 506/506 | 95 %, 330/330 | 55 |

Minutes 5-9: 17.9 fps against level 4's 23.4. (The count of seconds with a frame over 50 ms does not
compare here: at 18 fps the mean frame is already 55 ms.)

The game's threads (12:15 to 12:23, % of one core):

| Thread | Share of a core | Where |
|---|---|---|
| RenderThread (Unreal's) | 43-65 % | about three quarters on the X4 |
| the game thread | 18-34 % | X4 and cpu2-4 |
| the audio mixer | 18-25 % | X4 and cpu2-4 |
| `dxvk-cs` (DXVK's command thread) | 14-28 % | mostly cpu2-4 |
| wineserver | 10-12 % | |
| 4 task threads, 2 `wine_sechost` threads, `dxvk-queue` | 4-9 % each | |
| all of the game's threads | 168-254 % | X4 79-94, cpu2-4 67-125, cpu5-6 11-46, A520s 0-2 |

What it says:
- **"Balanced" in steps is not balanced in clocks.** Every device steps once per 5 s, but the GPU's
  table has 12 steps and the CPUs' about 30: after 2 minutes the GPU had lost 60 % of its clock (903 to
  357 MHz) and the X4 19 %. From then on Stray was held by the GPU (95-96 % busy at its allowed maximum,
  about 300 MHz), while the X4 was 68-75 % busy and cpu2-4 still at 2.2-2.5 GHz.
- The CPU was still stepping down at minute 11 (the X4 2054, cpu2-4 1520 MHz) without changing the frame
  rate: the GPU set it.
- **No thread fills a core.** The busiest, Unreal's RenderThread, used half to two thirds of one; the
  game uses about 2-2.5 cores in all, mostly the X4 and cpu2-4 (cpu5-6 a little, the A520s almost
  nothing). Its threads hand work to each other every frame, so the frame time depends on the clocks of
  several cores, not of one: what the X4 alone cannot do, as level 4's run showed when the A720s fell.
- Between the two runs: level 4 left the GPU room and starved cpu2-4 (500 MHz); level 3 kept cpu2-4 and
  starved the GPU (300 MHz). Both held the skin at 55 °C, so both spent about the same power, split
  differently. Stray's best split lies between them: cpu2-4 around 2 GHz and the GPU around 500 MHz
  (at 539 MHz and 71 % busy level 4 gave 22 fps, so about 30 fps at 100 %, if the CPU keeps up). Whether
  55 °C allows both at once is not known: neither run had them together.
- **The boost spends part of that power.** UTDeck's floor of 1024 on every game thread keeps each core
  that runs one at its allowed maximum (the clocks above read current = allowed), though no thread needs
  a full core. A smaller floor would let the governor choose lower clocks and leave more of the power to
  the GPU (6.6's step 3).

### Stray, level 4 with half the boost (2026-11-30)

The same, with `UTDECK_BOOST=512` in the game's `utdeck-env` (the log: `uclamp.min 50.00` on the game's
scope, effective 512), started 12:28:10 right after the level 3 run (skin 46 °C, battery 41 °C). The caps
lifted in all 697 samples.

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|
| 1 | 37.3, 32.3 | 71 %, 2335/2751 | 2531/2580 | 2325/2382 | 1007/1251 | 92 %, 758/760 | 62 | 42 |
| 2 | 34.5, 27.2 | 92 %, 2089/2156 | 1616/1616 | 1295/1295 | 381/381 | 89 %, 733/740 | 62 | 43 |
| 3 | 23.5, 20.2 | 98 %, 2112/2112 | 582/582 | 507/507 | 364/364 | 72 %, 611/903 | 60 | 43 |
| 5-11 | 22.5-23.0, 19.7-20.9 | 99 %, 2112/2112 | 499/499 | 499/499 | 364/364 | 70-71 %, 567-588/903 | 58-59 | 44-45 |

Minutes 5-9: 22.9 fps (level 4 with the full boost: 23.4). The game's threads: 300-360 % of a core in all
(level 3: 170-250 %), RenderThread 82-84 %, cpu2-4 140-160 %, cpu5-6 70-115 %: the same work at 499 MHz
takes a larger share of each core.

What it says:
- **Half the boost changed nothing once throttled.** From minute 4 every CPU cluster was at the bottom
  of its table or at its floor (the A720s at 499 MHz, their lowest; the A520s at 364; the X4 at 2112),
  so there was no clock left for the boost to raise or lower. It can only matter in the first 2-3
  minutes (here the X4 ran below its allowed maximum then: 2335 of 2751 MHz), and those are not
  comparable: this run started warmer and passed 62 °C in minute 1, so the GPU's rule acted then.
- **Level 4 ran out of things to cut.** With every CPU at its lowest or its floor, the 55 °C rules had
  nothing left, and the GPU's rule acts only at 62 °C: the skin settled at 58-59 °C instead of 55 °C.
  In the first level 4 run (from a cool phone, battery 29-40 °C) it held 55 °C, with cpu2-4 at 500-580
  MHz, also near their lowest. So the power 55 °C allows is about level 4's steady state, and on a
  warmer phone a little less.
- **Back-to-back runs are not the same run.** The battery went 29 to 40 °C in the first run and 41 to 45
  °C in this one (charging at 0.9 A the whole time); the steady skin followed (55 against 58-59 °C). The
  frame rate came out the same only because the CPU sat at its lowest in both.
- **For a floor-based level (the maintainer's idea: cpu2-4 at about 2 GHz, the X4 a little lower, the GPU
  at about 540 MHz fully busy):** level 4's steady state is about all that 55 °C allows, and the idea
  needs more than it (cpu2-4 at 2 GHz instead of 0.5) and more than level 3's (whose GPU sat at 300
  MHz). So it would most likely run the skin up to 62 °C and leave the result to the 62 °C rule. A level
  between levels 3 and 4 (cpu2-4 and the GPU each held part way, the cpu5-6 A720s and the A520s cut
  first, since the game hardly uses them) is what fits in 55 °C, and might give a few fps over level 4,
  not 30.

### Stray, level 1 with the hold (2026-11-30)

The same, the boost back to 1024, started 12:50:15 (skin 47 °C, battery 39 °C). The caps lifted in all
742 samples.

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Skin °C |
|---|---|---|---|---|---|---|---|
| 1 | 21.4, 13.5 | 64 %, 3269/3269 | 2480/2561 | 1559/2366 | 910/1216 | 95 %, 399/399 | 57 |
| 2 | 17.0, 13.4 | 60 %, 3286/3286 | 1961/2243 | 1268/2009 | 609/657 | 95 %, 298/298 | 55 |
| 3 | 14.8, 13.5 | 59 %, 3217/3292 | 1504/1849 | 1131/1535 | 397/397 | 95 %, 250/250 | 55 |
| 5-11 | 13.8, 13.3-13.5 | 65-72 %, 3232-3258/3258 | 499/499 | 499/499 | 364/364 | 95 %, 231/231 | 56-59 |

Minutes 5-9: 13.8 fps. The game's threads: 125-170 % of a core, RenderThread 34-36 %.

Level 1 cuts the GPU and the A720s at 55 °C and keeps the X4 for 62 °C, which the skin never reached. So
the X4 ran at its full 3.3 GHz, 65-72 % busy, while the GPU sat at its lowest step (231 MHz, 95 % busy)
and held the game at 13.8 fps; with nothing left for the 55 °C rules to cut, the skin crept to 58-59 °C.
The same as the port's P3 run at level 1 without the hold (14-21 fps): for a game held by the GPU, the
lifted caps do not help, and the X4's clock is spent for nothing.

### Stray: the four runs side by side

| Run | Battery at the start | fps, minutes 5-9 | Steady skin | What held the game |
|---|---|---|---|---|
| level 4 | 29 °C | **23.4** | 55 °C | the CPU: the A720s at their lowest, the X4 at its 2112 MHz floor |
| level 3 | 36 °C | 17.9 | 55 °C | the GPU at about 300 MHz |
| level 4, boost 512 | 41 °C | 22.9 | 58-59 °C | the CPU, as above |
| level 1 | 39 °C | 13.8 | 56-59 °C | the GPU at 231 MHz |

Level 4 is Stray's best: 1.7 times level 1's frame rate, at the same skin limits. It is set in Stray's
`utdeck-env` until the app has the setting (step 3).

### Tales of Arise, level 1 with the hold (2026-11-30)

Its first `utdeck-env` (only `UTDECK_THERMAL_LEVEL=1`), the boost at 1024, 1280x720, the maintainer's usual
spot, started 13:08:17 right after Stray's runs (skin 51 °C, battery 43 °C). The caps lifted in all 636
samples.

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|
| 1 | 58.1, 27.9 | 85 %, 3246/3246 | 2494/2494 | 1951/2288 | 935/1099 | 69 %, 247/355 | 58 | 43 |
| 2 | 56.4, 44.5 | 88 %, 3244/3244 | 1495/1495 | 1134/1170 | 367/367 | 83 %, 231/231 | 60 | 44 |
| 3 | 48.4, 43.7 | 96 %, 3244/3244 | 541/541 | 499/499 | 364/364 | 70 %, 231/231 | 60 | 44 |
| 5-9 | 47.2-47.8, 38.9-41.8 | 96 %, 3214-3244/3244 | 499/499 | 499/499 | 364/364 | 67-68 %, 231/231 | 60-62 | 45-46 |
| 10 | 50.4, 42.4 | 96 %, 3160/3160 | 499/499 | 499/499 | 364/364 | 69 %, 231/231 | 62 | 46 |

Minutes 5-9: 47.5 fps, 36 of 297 seconds with a frame over 50 ms. The game's threads: 220-245 % of a
core in all; the game's main thread 53 % and RenderThread 51 %, each split about half on the X4 and half
on the A720s (at 499 MHz there), a task thread and `dxvk-cs` about 20 % each, mostly on the X4. The X4
(96 % busy) carried 83-104 % of a core of the game's work, cpu2-4 80-108 %, cpu5-6 19-55 %.

What it says:
- **Held by the CPU, not the GPU:** the GPU at its lowest step (231 MHz) was only 67-70 % busy, so
  Tales of Arise needs little GPU at 720p, and level 1's cut of it cost nothing.
- **More than one fast core is needed.** Two threads (the main thread and RenderThread) each need about
  half a core, and with a task thread and `dxvk-cs` they share the one X4; whenever the scheduler moves
  one of them to an A720, it runs there at 499 MHz, about a sixth of the X4's clock. So the A720s'
  clock matters here too: the maintainer's idea (cpu2-4 held at about 2 GHz) fits Tales of Arise better
  than Stray, and the GPU's unused power is where that clock could come from.
- **Not steady yet, and hot.** With everything but the X4 at its lowest, the 55 °C rules had nothing left
  to cut; the skin climbed to 62 °C at minute 9, where level 1's X4 rule starts (3160 MHz in minute 10,
  down to its 2496 MHz floor later). The battery reached 46 °C (charging at 0.9 A).

### Tales of Arise, level 2 (2026-11-30)

The same, started 13:32:03 after a 10-minute pause (skin 46 °C, battery 38 °C). The caps lifted in all
754 samples. No UTDeck frame limit: 60 fps is the game's own cap.

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|
| 1 | 59.9, 57.1 | 79 %, 3211/3244 | 3148/3148 | 2332/2956 | 1260/1844 | 62 %, 303/689 | 56 | 38 |
| 3 | 59.9, 58.2 | 71 %, 3244/3244 | 3148/3148 | 2774/2956 | 364/364 | 84 %, 231/231 | 60 | 40 |
| 5 | 59.8, 58.0 | 71 %, 3219/3231 | 3116/3119 | 2792/2930 | 364/364 | 85 %, 231/231 | 62 | 43 |
| 7 | 59.8, 57.8 | 82 %, 2700/2700 | 2524/2524 | 2319/2332 | 364/364 | 84 %, 231/231 | 62 | 44 |
| 9 | 59.7, 57.9 | 84 %, 2578/2578 | 2382/2398 | 2161/2205 | 364/364 | 84 %, 231/231 | 62 | 46 |
| 11 | 59.4, 53.0 | 84 %, 2398/2398 | 2328/2328 | 2280/2280 | 364/364 | 84 %, 231/231 | 62 | 46 |

Minutes 5-9: 59.8 fps (level 1: 47.5), 1 of 298 seconds with a frame over 50 ms (level 1: 36). The
game's threads: 213-263 % of a core; the main thread 75 % (three quarters of it on the X4), RenderThread
51 % (mostly on cpu2-4, now at 2.3-3.1 GHz).

What it says:
- **Level 2 is far better for Tales of Arise:** at its 60 fps cap for the whole run, with almost no long
  frames, where level 1 gave 47.5 fps. The GPU (cut to its lowest step at 55 °C) was 84 % busy there and
  still enough; the A720s kept their clock, and RenderThread ran on them at full speed instead of
  sharing the X4.
- **But it runs at 62 °C.** Level 2 keeps the A720s and the X4 until 62 °C: the skin reached 62 °C at
  minute 5 and stayed there, while that rule stepped the X4 and cpu2-4 down (3244 to 2398 MHz and 3148
  to 2328 MHz by minute 11). They had not yet reached their floors (2112 and 2188.8 MHz), so the run
  does not show whether 60 fps holds at them. The battery reached 46 °C.
- The 62 °C stage is within the port's limits, but it is the hotter of the two, and the maintainer
  finds the phone already hotter than on Android: whether a game may live at 62 °C is the maintainer's
  call. A lower frame cap (45 fps on 90 Hz, an even cap) would need less of the CPU and might keep the
  skin nearer 55 °C at the same level.

## Step 4: frame caps and the boost (stages at 62/66 °C)

### Stray, 30 fps, level 4, boost 1024 (2026-11-30)

Image `23d2818b...` (the 62/66 °C stages and the battery guard), started 14:53:59 three minutes after a
reboot (skin 41 °C, battery 33 °C), `UTDECK_FPS_LIMIT=30`: the display service gave 30.0448 fps on the
60.09 Hz mode. The caps lifted in every sample but the first. The power is the phone's whole draw from the
new reading, corrected (below).

| Minute | fps (mean, lowest) | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 30.0, 30.0 | 68 %, 3246/3246 | 3106/3148 | 2124/2956 | 1100/2265 | 82 %, 635/903 | 9.9 | 55 | 34-35 |
| 3 | 30.1, 29.9 | 63 %, 3110/3244 | 3148/3148 | 2391/2956 | 1267/2265 | 82 %, 631/903 | 9.5 | 60 | 36-37 |
| 5 | 30.0, 29.9 | 72 %, 2732/2732 | 2559/2559 | 2088/2365 | 911/1212 | 82 %, 643/903 | 8.7 | 62 | 38-40 |
| 7 | 30.0, 29.9 | 81 %, 2298/2298 | 2133/2133 | 1525/1854 | 500/508 | 81 %, 649/903 | 7.7 | 62 | 41-42 |
| 8 | 30.0, 29.6 | 83 %, 2199/2199 | 1944/1944 | 1469/1633 | 496/500 | 81 %, 651/903 | 7.5 | 62 | 42-43 |
| 9 | 29.4, 25.5 | 91 %, 2133/2133 | 1270/1270 | 950/950 | 397/397 | 80 %, 646/903 | 7.3 | 62 | 43 |
| 10 | 27.2, 10.6 | 92 %, 2126/2222 | 725/725 | 626/723 | 487/538 | 68 %, 587/903 | 6.6 | 62 | 43-44 |

Minutes 5-9: 29.9 fps, 3 of 293 seconds with a frame over 50 ms, 7.8 W. The game's threads: 236-353 % of
a core (RenderThread 69 %, the game thread 35 %, `dxvk-cs` 30 %).

What it says:
- **The cap held 30 fps with no long frames for 9 minutes**, against 42 fps falling to 22 by minute 9
  uncapped at level 4 under the old 55/62 °C stages. It fell only when the 62 °C rule had stepped cpu2-4
  down to about 1.3 GHz (minute 9) and 0.7 GHz (minute 10). (An uncapped run at level 4 under the new
  stages is still to be done, for the same comparison under the same stages.)
- **The same 30 fps cost 9.9 W at full clocks and 7.5 W at the throttled ones** (minute 8: the X4 2.2 GHz,
  cpu2-4 1.9 GHz, the GPU 650 MHz): about 2.4 W, a quarter of the power, bought nothing. (This run put it
  down to the boost; the next run, with the boost off, drew the same 10 W at the same full clocks, so the
  governor alone picks them and only clock ceilings (step 6) take the 2.4 W away.)
- **The power the phone can hold at 62 °C** is below about 7 W: the skin sat at 62 °C from minute 4 while
  the power fell from 8.7 to 6.6 W, and the rule was still stepping.
- **The battery is the slower limit.** It warmed about 1 °C a minute (33 to 44 °C in 11 minutes), so in a
  longer session it reaches the guard's 50 °C at around minute 17 whatever the skin does. During the game
  it discharged 1.5-2 A beside the 500 mA from the PC's port. (The next, 33-minute run showed otherwise:
  the battery slowed down and levelled at 47 °C, below the guard.)

**The power reading's first run read the battery's sign backwards.** The sampler took the sign from the
battery's status at its start, and the status said "Charging" while the battery was already discharging
2003 mA as the game loaded; `bat_mW` and `power_mW` came out with the wrong sign. The raw readings are
right, so the power above is corrected (the input plus the battery's discharge). Fixed the same day: the
sign is learnt from the first sample that can only be a discharge (no input, or more power through the
battery than comes in), and the log says when (`# battery: a discharge reads positive here`); until then,
no figure. Checked on the phone (idle on the charger: no figure, as it cannot tell; with the input faked
unplugged: learnt at once), pushed: `game-run.sh` `b20257b1...`.

### Stray, 30 fps, level 4, boost off (2026-11-30)

Image `23d2818b...`, `UTDECK_BOOST=0` (the game's log has no `boost:` line), started 16:11:58 after an
hour's rest (skin 42 °C, battery 31 °C, so a little cooler than the boost 1024 run's 46 and 33 °C). The
maintainer played 33 minutes instead of 10, which showed the steady state for the first time. The two extra samplers
were restarted during the game (`caps-watch.sh` from minute 1, `thread-load.py` from minute 3).

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 30.0, 29.9 | 0 | 72 %, 3246/3246 | 3120/3148 | 2220/2956 | 1214/2265 | 84 %, 632/903 | 10.1 | 52 | 32 |
| 3 | 30.0, 30.0 | 0 | 67 %, 3163/3244 | 3070/3148 | 2356/2956 | 970/2265 | 83 %, 646/903 | 9.6 | 59 | 34 |
| 5 | 30.0, 29.8 | 0 | 66 %, 3189/3196 | 2939/3042 | 2558/2852 | 812/2074 | 83 %, 648/903 | 9.4 | 62 | 37 |
| 7 | 30.0, 30.0 | 0 | 83 %, 2490/2490 | 2085/2085 | 1562/1805 | 435/443 | 83 %, 644/903 | 8.0 | 62 | 40 |
| 9 | 30.0, 30.0 | 0 | 85 %, 2204/2204 | 1845/1845 | 1377/1460 | 483/503 | 82 %, 657/903 | 7.5 | 62 | 42 |
| 11 | 30.0, 29.2 | 1 | 88 %, 2287/2287 | 1062/1074 | 773/809 | 561/648 | 81 %, 663/903 | 6.8 | 62 | 43 |
| 12 | 30.0, 28.6 | 2 | 87 %, 2243/2243 | 956/964 | 793/868 | 622/698 | 81 %, 649/903 | 6.8 | 62 | 44 |
| 13 | 28.8, 24.8 | 17 | 93 %, 2204/2204 | 689/689 | 582/590 | 434/442 | 77 %, 667/903 | 6.7 | 62 | 44 |
| 15 | 27.9, 25.1 | 28 | 95 %, 2126/2126 | 519/519 | 527/527 | 381/381 | 74 %, 653/903 | 6.6 | 62 | 45 |
| 18 | 27.4, 23.9 | 38 | 96 %, 2112/2112 | 499/499 | 499/499 | 364/364 | 75 %, 663/903 | 6.5 | 62 | 46 |
| 24 | 27.3, 24.0 | 38 | 96 %, 2112/2112 | 499/499 | 499/499 | 364/364 | 74 %, 666/903 | 6.5 | 63 | 47 |
| 31 | 27.2, 24.2 | 43 | 96 %, 2112/2112 | 499/499 | 499/499 | 364/364 | 75 %, 666/903 | 6.4 | 64 | 47 |

Minutes 5-9: 30.1 fps, no frame over 50 ms (the longest 45 ms). Minutes 10-12: 30.1 fps, 4 of 175 seconds
with a frame over 50 ms. Minutes 18-31 (the steady state): 27.3 fps, 546 of 824 seconds with a frame over
50 ms (the longest 78 ms), 6.4 W (2.1 W from the PC's port, 4.2 W from the battery), skin 62-64 °C
(`caps-watch.sh`'s highest 64.4 °C), battery 46-47 °C. From minute 18 to the end nothing moved: the X4 at
its 2112 MHz floor, every A720 at its lowest (499 MHz), the A520s at theirs, the GPU untouched.

The game's threads (`thread-load.py`): 2.2-2.9 cores in all. At full clocks (minute 3) RenderThread 70 %
of a core (59 % of its time on the X4), the game thread 32 %, `dxvk-cs` 28 %; in the steady state
RenderThread 72-83 %, `dxvk-cs` 39-54 %, and RenderThread spent only 30-87 % of its time on the X4, the
rest on A720s at 499 MHz.

What it says:
- **The boost made no difference.** Boost off against boost 1024: the same full clocks for the first 4
  minutes (the X4 3.2 GHz, cpu2-4 3.1 GHz), the same 10 W (10.1 against 9.9 W at minute 1). The vendor's
  governor (WALT) picks the top clocks for this load by itself; RenderThread hopping between the X4 and
  the A720s keeps each cluster's clock up. So the boost is not where the 2.4 W go, and only clock ceilings
  (step 6) stop the governor from spending them. The default boost (1024) stays for now: it cost nothing
  here.
- **30 fps lasted 12 minutes here against 9 with the boost**, but this run started 4 °C cooler on the skin,
  so the 3 minutes are not the boost's.
- **The steady state at level 4 is CPU-bound, and the GPU is never cut.** The skin stayed at 62-64 °C,
  under stage 2's 66 °C, so only stage 1 acted, on the CPUs. It left the X4 at its floor 96 % busy and the
  A720s at 499 MHz, where RenderThread spends half its time, while the GPU ran at 650-670 MHz, 74 % busy.
  27.3 fps on a 60 Hz screen means frames of 33 and 50 ms mixed, so most seconds have a long frame: the
  stutter is worse than the 10 % fps loss suggests.
- **The phone holds about 6.4 W at a 62-64 °C skin**, with the battery at 47 °C. The battery warmed 1 °C a
  minute at first, then slowed and levelled at 47 °C, below the 50 °C guard, so the guard did not act.
- **30 fps needed 6.8 W** (minutes 11-12: the X4 2.25-2.3 GHz, cpu2-4 about 1 GHz, cpu5-6 0.8 GHz, the GPU
  650 MHz, 1-2 long frames a minute). That is 0.4 W over what the phone holds at 62 °C, so a clock
  profile has to find that 0.4 W, mostly on the GPU (650 MHz at 81 % busy is about 530 MHz of work, so
  a ceiling of 578 MHz leaves about 10 % headroom) and on the A520s and cpu5-6, while keeping the X4 near
  2.3 GHz and cpu2-4 near 1.1 GHz for RenderThread.
- **First profile to measure (step 6)**, each a value of the phone's own table. Proposed: the X4 2304000,
  cpu2-4 1190400. The maintainer chose the other way round: the X4 a little under 2 GHz and cpu2-4 at
  about the same clock, since from minute 11 to minute 9 cpu2-4 went from 1.06 to 1.85 GHz for about
  0.7 W more. So: the X4 1939200, cpu2-4 1920000, cpu5-6
  1075200, the A520s 672000, the GPU 578000 kHz. With 30 fps, for 20 minutes; it passes if it holds 30
  fps with the skin under 62 °C, where the stage 1 rules never start. The risk: the steady state had
  the X4 96 % busy at 2112 MHz, so 1939 MHz holds 30 fps only if RenderThread's time on the A720s, now
  at 1.9 GHz instead of 499 MHz, makes up for it.

## Step 6: clock profiles (stages at 62/66 °C)

### Stray, 30 fps, level 4, the maintainer's profile, 28 minutes of play (2026-11-30)

`UTDECK_CLOCKS=policy7:1939200,policy2:1920000,policy5:1075200,policy0:672000,gpu:578000` (the X4 a
little under 2 GHz and cpu2-4 at about the same, the maintainer's choice; cpu5-6, the A520s and the GPU
from the proposal above), boost off, started 17:38:37 on a freshly restarted Lomiri (battery 35 °C,
skin 35 °C). The port set all five ceilings as asked (`performance: clock ceilings (kHz) ...`). Unlike
every run before, **the maintainer played through the game** instead of standing at the usual spot,
so after the first minutes the scenes differ from the earlier runs. (A first try at 17:00 ended after
4 minutes on the screen flashing, see [lessons-learned.md](../lessons-learned.md).)

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 30.0, 29.8 | 0 | 89 %, 1939/1939 | 1920/1920 | 1055/1075 | 612/672 | 90 %, 578/578 | 6.4 | 48 | 35 |
| 3 | 27.8, 10.3 | 14 | 91 %, 1939/1939 | 1920/1920 | 1075/1075 | 640/672 | 84 %, 567/578 | 6.3 | 50 | 35 |
| 5 | 29.6, 9.9 | 2 | 77 %, 1939/1939 | 1889/1920 | 983/1075 | 622/672 | 68 %, 308/578 | 4.4 | 49 | 36 |
| 10 | 29.7, 23.7 | 7 | 80 %, 1939/1939 | 1905/1920 | 1035/1075 | 632/672 | 67 %, 304/578 | 4.6 | 50 | 38 |
| 15 | 30.0, 28.7 | 5 | 75 %, 1939/1939 | 1920/1920 | 996/1075 | 640/672 | 71 %, 314/578 | 4.4 | 51 | 39 |
| 20 | 30.0, 29.5 | 4 | 73 %, 1875/1939 | 1920/1920 | 972/1075 | 656/672 | 73 %, 307/578 | 4.3 | 51 | 40 |
| 25 | 30.0, 29.9 | 1 | 65 %, 1939/1939 | 1917/1920 | 929/1075 | 610/672 | 73 %, 257/578 | 3.9 | 51 | 40 |

Minutes 2-26: 29.7 fps, 174 of 1456 seconds with a frame over 50 ms (57 over 100 ms, most in the
minutes with new areas loading: 3, 4, 12, 13). Minutes 15-26: 30.0 fps, 52 of 700 seconds with a frame
over 50 ms, 2 over 100 ms. Power 4.5 W on average (3.9-4.6 W from minute 5). Skin 48-52 °C
(`caps-watch.sh`'s highest 52.7 °C), so **the 62 °C rules never acted**: the clocks stayed at the
profile's ceilings for the whole run. Battery 35 to 40 °C, level at 40 °C from minute 17. The maintainer:
"very playable at 30 fps".

What it says:
- **A profile keeps the phone out of throttling.** Against the 33-minute run without one (the same cap
  and level): there the clocks started at the top (10 W), the 62 °C rule stepped them down into a mix
  that missed 30 fps, and the steady state was 27.3 fps with a long frame in most seconds at 6.4 W,
  skin 62-64 °C, battery 47 °C. Here the clocks never moved, the skin stayed 10 °C under the rules and
  the battery 7 °C cooler.
- **At the usual spot (minute 2) the profile is at its edge**: 30 fps, but the X4 89 % and the GPU 90 %
  busy at their ceilings, 6.4 W, and minute 3 had 14 seconds with a long frame. The rest of the game is
  lighter (the GPU at about 300 MHz, 70 % busy), so the run's power says little about the usual spot's.
- **There is thermal room left**: 52.7 °C at most against 62 °C. The GPU's ceiling (578 MHz, 90 % busy at
  the usual spot) is the first to raise, to 629 or 680 MHz, if the heavy scenes need it; the X4 (89 %)
  the second.
- **The GPU's `AHB bus error` came back with the profile** (3,437 lines in the kept kernel log during the
  game): both runs with a profile had them; whether runs without one do is still to be checked (see
  [lessons-learned.md](../lessons-learned.md)).
- **Kept on the phone, not yet a default** (the maintainer, 2026-11-30): the order after the plan above.
  For the first of those runs the `UTDECK_CLOCKS` line was removed from Stray's `utdeck-env` on the Ace 5
  the same day (the file now: `HODLL=libwow64fex.dll`, `UTDECK_THERMAL_LEVEL=4`, `UTDECK_FPS_LIMIT=30`,
  `UTDECK_BOOST=0`), to be put back for the second.

### Stray, 30 fps, level 4, boost off, no profile, 16 minutes at the usual spot (2026-11-30)

The order's first run: the same settings as the profile run without `UTDECK_CLOCKS` (a plain hold, the
log: `performance: held (hold 1), thermal level 4`), started 21:56:46 with the skin at about 41 °C and the
battery at 31 °C, `kmsg-watch.sh` from 21:58:22 (it reads the whole ring, so the game's start is in it),
`caps-watch.sh` from 22:00:32. The qtmir fix in the port's image, so no Lomiri restart before it.

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 30.0, 29.8 | 0 | 55 %, 3300/3300 | 3027/3148 | 1625/2956 | 874/2265 | 75 %, 341/903 | 6.4 | 48 | 32 |
| 4 | 30.0, 30.0 | 0 | 71 %, 3244/3244 | 3144/3148 | 2450/2956 | 1227/2265 | 77 %, 642/903 | 9.7 | 57 | 34 |
| 6 | 30.0, 28.1 | 1 | 73 %, 3212/3244 | 3148/3148 | 2888/2956 | 1110/2265 | 81 %, 659/903 | 9.6 | 61 | 36 |
| 8 | 30.0, 29.9 | 0 | 77 %, 2785/2785 | 2482/2482 | 2142/2417 | 703/1080 | 84 %, 633/903 | 8.6 | 62 | 38 |
| 10 | 30.0, 29.9 | 0 | 83 %, 2446/2446 | 2106/2116 | 1800/2030 | 494/510 | 83 %, 637/903 | 7.9 | 62 | 40 |
| 12 | 30.0, 30.0 | 0 | 85 %, 2276/2276 | 1874/1874 | 1574/1767 | 775/1077 | 83 %, 650/903 | 7.6 | 62 | 42 |
| 14 | 30.0, 29.8 | 0 | 90 %, 2143/2143 | 1274/1274 | 1066/1109 | 414/414 | 81 %, 666/903 | 7.3 | 62 | 43 |
| 15 | 28.2, 23.4 | 13 | 97 %, 2143/2143 | 844/844 | 578/578 | 414/414 | 77 %, 646/903 | 7.1 | 62 | 43 |
| 16 | 27.6, 18.1 | 11 | 89 %, 2278/2278 | 924/944 | 630/823 | 501/627 | 68 %, 584/903 | 6.4 | 62 | 44 |

The whole run: 29.7 fps, 15 hitches (0.9 a minute; the frame logger: a frame over twice the median of
the 60 before it), `caps-watch.sh`'s highest skin 63.5 °C.

What it says:
- **The `AHB bus error` is not the profile's**: 2,002 lines in the kept log, the first 5 s after the game
  started, about 125 a minute, the same rate as the 28-minute profile run (3,437, about 123 a minute). It
  no longer holds the profile back (lessons-learned.md). What it is stays open.
- **The same story as the 33-minute run without a profile**: full clocks and 9.6-9.8 W once the scene is
  loaded (the GPU 640-700 MHz, 77-83 % busy), the skin at 62 °C from minute 7, the rule stepping the CPUs
  down while the GPU keeps its clock, 30 fps held until cpu2-4 fell below about 1.3 GHz (minute 15), then
  long frames in most seconds. The battery warmed about 0.8 °C a minute (31 to 44 °C in 16 minutes;
  the profile run: 35 to 40 °C in 25).
- **The GPU needs more than 578 MHz here**: about 80 % busy at 640-660 MHz, so about 530 MHz of full work,
  near the profile's 578 MHz ceiling (90 % busy at the usual spot in the profile run). The next step up,
  629 MHz, gives it room; run 2 of the order.
- **Hitches are not compared yet**: this run (standing at the usual spot) had 0.9 a minute, the profile
  run 6.0 a minute, but that one was played through new areas (most of its long frames while areas
  loaded). Run 2 stands at the usual spot for the whole run, so it compares with this one.

### Stray, 30 fps, level 4, boost off, the profile with the GPU at 629 MHz, 27 minutes at the usual spot (2026-11-30)

The order's second run: `UTDECK_CLOCKS=policy7:1939200,policy2:1920000,policy5:1075200,policy0:672000,gpu:629000`
(the maintainer's profile, the GPU one step higher), started 22:26:58 with the battery at 34.8 °C and the
skin at 36.6 °C, standing at the usual spot the whole run, like run 1. The port set all five ceilings.

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 30.0, 29.9 | 0 | 88 %, 1939/1939 | 1920/1920 | 1055/1075 | 604/672 | 85 %, 629/629 | 6.4 | 49 | 35 |
| 5 | 30.0, 29.9 | 0 | 89 %, 1939/1939 | 1920/1920 | 1037/1075 | 610/672 | 86 %, 629/629 | 6.6 | 53 | 36 |
| 10 | 30.0, 29.9 | 1 | 89 %, 1939/1939 | 1920/1920 | 1055/1075 | 592/672 | 86 %, 629/629 | 6.8 | 57 | 39 |
| 15 | 30.0, 29.8 | 0 | 89 %, 1939/1939 | 1920/1920 | 1055/1075 | 600/672 | 86 %, 629/629 | 6.9 | 60 | 42 |
| 19 | 30.0, 29.8 | 0 | 89 %, 1939/1939 | 1920/1920 | 1075/1075 | 588/672 | 86 %, 629/629 | 7.1 | 62 | 44 |
| 21 | 30.0, 30.0 | 0 | 89 %, 1939/1939 | 1920/1920 | 1075/1075 | 628/668 | 86 %, 629/629 | 7.1 | 62 | 45 |
| 22 | 29.7, 25.8 | 3 | 91 %, 1939/1939 | 1566/1566 | 999/999 | 381/381 | 85 %, 629/629 | 6.9 | 63 | 45 |
| 23 | 27.0, 22.3 | 16 | 98 %, 1939/1939 | 816/816 | 602/602 | 445/449 | 79 %, 617/629 | 6.4 | 62 | 45 |
| 26 | 27.3, 19.2 | 25 | 97 %, 1939/1939 | 705/705 | 670/670 | 455/455 | 79 %, 597/629 | 6.3 | 62 | 46 |

Minutes 2-21: 30.0 fps, 6 of 1,169 seconds with a frame over 50 ms, none over 100 ms. The whole run: 29.5
fps, 23 hitches (0.9 a minute, as in run 1), `caps-watch.sh`'s highest skin 62.7 °C. The `AHB bus error`
again (3,275 lines, about 117 a minute; the ring wrapped once).

What it says:
- **The X4 at 1.94 GHz brings no microstutters**: for 20 minutes at the heaviest spot found, 30 fps with
  a long frame in 6 seconds, 0.9 hitches a minute as with the X4 at 3.2 GHz in run 1 (the worry in the
  maintainer's answers of 2026-11-28).
- **629 MHz is the better GPU ceiling**: at the same spot the 578 MHz profile drew the same 6.4 W at
  minute 2 with the GPU 90 % busy and had 14 seconds with a long frame in minute 3; here 85-86 % busy and
  none.
- **The profile delays the throttling but does not avoid it at this spot**: the same clocks drew 6.4 W at
  minute 2 and 7.1 W at minute 19 (a hotter chip leaks more), the skin rose about 0.6 °C a minute and
  reached 62 °C at minute 19 (run 1: minute 7), and from minute 22 the 62 °C rule took cpu2-4 down to
  700-850 MHz: 27 fps with a long frame in 14-25 seconds a minute, as at the end of run 1 (there from
  minute 15). The power the phone sheds at 62 °C is about 6.3-6.4 W (both runs' throttled ends, and the
  33-minute run's), and this spot needs 6.4-7.1 W with this profile. The lighter scenes of the played
  run (4.5 W) stay far under it.
- **Under a profile, which device the safety net cuts first matters**: level 4 cut the A720s, the X4 then
  97-98 % busy at its ceiling, so the frame rate fell with them; the GPU (79-86 % busy) was left alone.
- The battery warmed 34.8 to 46 °C in 26 minutes (about 0.45 °C a minute), under the 50 °C guard.

### Tales of Arise, 45 fps, level 2, boost off, `UTDECK_CLOCKS=auto`, 21 minutes at the usual spot (2026-11-30)

The order's step 4. Started 23:17:56 with the battery at 34.6 °C and the skin at 35.7 °C, the usual spot,
1280x720; the panel at 90 Hz for the 45 fps limit. The log: `performance: clock profile auto (kHz)
policy7 1939200, policy2 1920000, policy5 1075200, policy0 672000, gpu 629000`, the port set all five, so
`auto` worked end to end. `thread-load.py` measured the game's threads for 10 s every minute.

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 42.6, 16.6 (loading) | 9 | 98 %, 1939/1939 | 1920/1920 | 1015/1075 | 624/672 | 46 %, 231/629 | 4.0 | 42 | 34 |
| 2 | 45.1, 44.5 | 0 | 79 %, 1923/1939 | 1920/1920 | 1075/1075 | 640/672 | 65 %, 231/629 | 4.2 | 43 | 34 |
| 5 | 45.0, 43.6 | 1 | 79 %, 1939/1939 | 1920/1920 | 921/1075 | 633/672 | 66 %, 231/629 | 4.1 | 45 | 35 |
| 10 | 45.0, 44.5 | 0 | 79 %, 1939/1939 | 1920/1920 | 1015/1075 | 652/672 | 66 %, 231/629 | 4.2 | 47 | 37 |
| 15 | 45.0, 43.6 | 1 | 79 %, 1939/1939 | 1920/1920 | 1027/1075 | 636/672 | 66 %, 231/629 | 4.3 | 48 | 38 |
| 20 | 45.1, 44.6 | 0 | 79 %, 1939/1939 | 1920/1920 | 1015/1075 | 628/672 | 66 %, 231/629 | 4.2 | 49 | 39 |

Minutes 2-20: 45.0 fps, 6 of 1,119 seconds with a frame over 50 ms, none over 100 ms. The whole run: 44.8
fps, 49 hitches (2.3 a minute, most in the loading minutes 0-1), `caps-watch.sh`'s highest skin 49.9 °C.
The `AHB bus error` here too (2,638 lines): not Stray's alone.

The game's threads (21 windows): 216 % of a core in all; the main thread 62-64 % (about 70 % of it on the
X4), RenderThread 49 % (about 80 % on cpu2-4), `dxvk-cs` 19 %, the task threads 4-14 % each, mostly on
cpu2-4. By cluster: cpu2-4 121 %, the X4 75 %, cpu5-6 18 %, **the A520s 2 %**.

What it says:
- **The recipe fits Tales of Arise**: a steady 45 fps for 19 minutes with almost no long frames, at 4.2 W
  flat (no creep: the chip stayed cool), the skin levelling at 49 °C, 12 °C under the 62 °C rules, the
  battery rising about 0.25 °C a minute late in the run (34.6 to 40 °C). Against level 2 at 60 fps
  without a profile (above): 60 fps there, but at 62 °C from minute 5 with the X4 and cpu2-4 stepping
  down; here a state the phone can hold.
- **The two busy threads have their fast cores**: the main thread mostly on the X4, RenderThread mostly
  on cpu2-4 at 1.92 GHz, which is what level 1 lacked (RenderThread on cpu2-4 at 499 MHz). The X4 at 79 %
  busy has room.
- **The A520s' cap costs nothing here**: the scheduler keeps the game's threads off them (2 % of a core).
  So 6.6's step 2 (the game off the small cores) would gain little in this game.
- **The GPU's ceiling does not matter for this game**: its governor stayed at the lowest step (231 MHz,
  66 % busy) under the 629 MHz ceiling. `auto`'s GPU value is for GPU-heavy games like Stray.

### Ys IX, 45 fps, level 4, boost off, `UTDECK_CLOCKS=auto`, 8 minutes at the usual spot (2026-12-01)

Started 00:37:45 with the battery at 35 °C, the usual spot. The port set `auto`'s five ceilings. The game
crashed after 8 minutes (00:45:48, exit 5, nothing in Wine's or the kernel's log); the maintainer: it
crashes like this all the time, not tied to these tests.

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 34.7, 29.2 | 11 | 94 %, 1939/1939 | 1920/1920 | 1075/1075 | 620/672 | 70 %, 457/629 | 5.0 | 46 | 35 |
| 3 | 34.6, 28.5 | 11 | 94 %, 1939/1939 | 1920/1920 | 1075/1075 | 608/672 | 72 %, 436/629 | 5.0 | 48 | 36 |
| 5 | 39.9, 31.4 | 6 | 96 %, 1939/1939 | 1920/1920 | 1075/1075 | 624/672 | 74 %, 508/629 | 5.6 | 51 | 37 |
| 6 | 34.5, 30.9 | 15 | 94 %, 1897/1939 | 1920/1920 | 1056/1075 | 606/672 | 69 %, 446/629 | 5.0 | 50 | 37 |

The whole run: 37.3 fps, 7.2 hitches a minute. The game's threads: 275-345 % of a core; its MainThread
73 % (three quarters on the X4), PH3_DrawThread (the engine's render thread) 35 % mostly on cpu2-4,
`dxvk-cs` 22 %. By cluster: cpu2-4 about 158 %, the X4 about 80 %, cpu5-6 about 40 %, the A520s 4 %. The
sound: one stream, 35 ms on average, under 5 ms in 2 of 1,746 samples.

What it says:
- **`auto` is too little for Ys IX**: 34-40 fps against the 45 asked for, held by the X4 (94-96 % busy at
  its 1.94 GHz ceiling, with MainThread on it), while the GPU had room (70 % busy at about 450 of 629 MHz)
  and the skin stayed at 46-51 °C. Its baseline (stage 6.1) gave 60 fps for 3.5 minutes with the X4 at
  3.2 GHz. So the recipe's X4 value fits Stray and Tales of Arise but not this game: Ys IX needs its own
  X4 ceiling, about 2.5 GHz by the frame rate's share (1939 x 45 / 34.6), for example
  `UTDECK_CLOCKS=auto,policy7:2553600`, measured before it is kept.

### Ys IX, 45 fps, level 4, boost off, `auto` with the X4 at 2553600, 7.5 minutes at the usual spot (2026-12-01)

`UTDECK_CLOCKS=auto,policy7:2553600`, started 00:53:59 with the battery at 35.7 °C, the usual spot; the
port set the X4 to 2553600 and the rest as `auto`. The game closed normally after 7.5 minutes.

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 44.3, 38.8 | 0 | 97 %, 2553/2553 | 1920/1920 | 1075/1075 | 648/672 | 80 %, 500/629 | 7.3 | 50 | 35 |
| 2 | 41.3, 36.6 | 6 | 96 %, 2553/2553 | 1920/1920 | 1075/1075 | 624/672 | 73 %, 519/629 | 7.1 | 52 | 36 |
| 4 | 45.1, 44.6 | 0 | 97 %, 2553/2553 | 1920/1920 | 1075/1075 | 648/672 | 80 %, 511/629 | 7.7 | 56 | 38 |
| 5 | 44.8, 31.3 | 1 | 97 %, 2553/2553 | 1920/1920 | 1067/1075 | 653/672 | 80 %, 513/629 | 7.8 | 57 | 38 |
| 6 | 44.8, 37.7 | 1 | 97 %, 2553/2553 | 1920/1920 | 1075/1075 | 652/672 | 77 %, 454/629 | 7.7 | 58 | 39 |

Minutes 1-6: 44.0 fps, 99 of 354 seconds under 44 fps, 10 with a frame over 50 ms. The whole run: 43.9
fps, 5.3 hitches a minute (the first run: 37.3 and 7.2). `caps-watch.sh`'s highest skin 59.1 °C, so the
62 °C rules never acted: the clocks stayed at their ceilings. MainThread 68-89 % of a core, 76-89 % of it
on the X4 (the first run: 73 % at 1.94 GHz); PH3_DrawThread 22-42 %, `dxvk-cs` 15-25 %. The sound: 35 ms
on average, under 5 ms in 1 of 1,702 samples.

What it says:
- **The dips are not thermal** (the maintainer's reading, and the numbers agree): no rule acted. They
  come from the game's MainThread, which needs nearly a whole core of the X4 (up to 89 % of one at
  2.55 GHz, through FEX's translation of its x86 code) while the rest of the game's work is spread thin;
  with the X4 97 % busy there is no room, so every heavier moment in the game's own work shows as a
  dip. A game built around one heavy thread; only a faster core or a lower cap gives it room.
- **The X4 at 2.55 GHz nearly reaches 45 fps but costs 7.3-7.8 W**, more than the phone sheds at 62 °C
  (about 6.3-6.4 W, Stray's runs): the skin rose about 1 °C a minute (50 to 58 °C), so it would reach the
  62 °C rules after about 10 minutes and the safety net would start cutting.

### Ys IX, 40 fps, level 4, boost off, `auto` with the X4 at 2304000, 3.5 minutes at the usual spot (2026-12-01)

`UTDECK_FPS_LIMIT=40` (the panel at 120 Hz) and `UTDECK_CLOCKS=auto,policy7:2304000` (the X4's value
scaled from the 45 fps run by MainThread's load), started 01:14:09 with the battery at 35.6 °C. The game
crashed after 3.4 minutes (01:17:46, `exit 5` again, nothing in Wine's or the kernel's log).

| Minute | fps (mean, lowest) | Seconds with a frame over 50 ms | X4: busy, clock/allowed | A720s cpu2-4 | cpu5-6 | A520s | GPU: busy, clock/allowed | Power W | Skin °C | Battery °C |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 39.9, 33.7 | 2 | 97 %, 2304/2304 | 1920/1920 | 1055/1075 | 644/672 | 76 %, 385/629 | 6.2 | 48 | 35 |
| 2 | 40.0, 39.4 | 1 | 97 %, 2304/2304 | 1920/1920 | 1055/1075 | 656/672 | 74 %, 382/629 | 6.1 | 49 | 36 |

From minute 1 to the crash: 40.0 fps, 1 of 111 seconds under 39 fps, 3 with a frame over 50 ms (the 45 fps
run: 99 of 354 seconds a little under its cap). MainThread 90 % of a core, 80-91 % of it on the X4.

What it says, from a short run:
- **40 fps holds where 45 did not**: a steady 40 with almost no dips, at 6.1-6.2 W, near what the phone
  sheds at 62 °C (about 6.3-6.4 W), the skin at 48-51 °C. The X4 is still 97 % busy (MainThread scaled
  with the clock as estimated), so 2304000 is the lowest X4 ceiling for 40 fps, not one with room.
- Not long enough to show the steady state: a longer run waits for Ys IX's crash to allow one.
