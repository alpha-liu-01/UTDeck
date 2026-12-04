# Stage 3.8: starting games from the phone

Asked by the maintainer on 2026-11-20, before stage 4: start, play and quit an installed Steam
game on the phone alone, without the PC and without Steam's window. Until now every game was
started from the PC over adb (`steam-service.sh launch APPID`), because hidden Steam (stage 3.S:
the client running as a background service, with no window) has no interface on the phone.

Exit (roadmap): two games started and quit from the phone with no PC attached.

## What is known before starting

- A `.desktop` file in `~/.local/share/applications` shows up in Lomiri's app drawer, and
  Lomiri starts its `Exec` line as an app (stage 2.3, `utdeck-vktest`; stage 2.4, 3DMark 11).
- Lomiri gives such an app an X11 display (`DISPLAY`, Xwayland); Wine must not see it (stage 2.3).
  Games started through hidden Steam get Steam's environment instead, so this does not reach them.
- Lomiri links a window to an app through the process it started (stage 2.3, M4). A game started
  by hidden Steam is not such a process, so Lomiri has no app and no orientation policy for it:
  started sideways, it comes up portrait (3.S known issue K1; started upright, then turned, it
  works). An entry that only asks hidden Steam to start the game does not change that.
- Steam's install records (`steamapps/appmanifest_<appid>.acf`) hold each app's name, folder and
  state; Steam's image cache (`appcache/librarycache/<appid>/`) holds its pictures
  (`library_600x900.jpg`, the portrait cover, for every game here). The phone has no image tools
  (no PIL, no ImageMagick), so the cover is used as it is.
- Installed but not games: Steam Linux Runtime 1.0 and 4.0, Proton Experimental, Steamworks Common
  Redistributables, FEX (the client's own x86-64 emulator).

## Plan

1. **One entry per installed game** (`steam-library.py` on the phone): `utdeck-game-<appid>.desktop`
   with the game's name and cover; entries of games no longer installed are removed. Run when
   hidden Steam starts, and by hand.
2. **The entry hands off at once.** Its `Exec` starts a transient user service
   (`systemd-run --user`) running `steam-service.sh play APPID`, then exits: Lomiri may end an app
   that shows no window, and starting Steam can take a minute. The job starts hidden Steam if it is
   not running, waits until Steam has signed in, then starts the game as `launch` does.
3. **Feedback while waiting:** a phone notification ("Starting Steam...") if Lomiri shows one.
4. **The check:** the maintainer, with no PC attached, starts two games from the app drawer, plays
   and quits each.

## Made

- [`steam-library.py`](../../tools/ut-probe/steam-library.py): one `utdeck-game-<appid>.desktop`
  per fully installed game (Steam's state flag 4), named as in Steam, the portrait cover as its
  icon; Steam's tools skipped by app id and name; entries of removed games deleted. On the phone it
  found six: ATRI, Stray, Ys IX, Goat Simulator, PvZ Replanted, Ys: Memories of Celceta.
  `steam-service.sh start` runs it, so a game installed through Steam gets its entry at the next
  start of hidden Steam.
- `steam-service.sh play APPID`, the entry's job (a transient user service, `utdeck-play-<appid>`):
  if Steam is not signed in, a notification ("Starting Steam, the game follows in about a
  minute"), Steam started if it is not running, then a wait for a new "Logged On" in Steam's
  connection log (only the state word is read: the lines also hold the account's number), at most
  three minutes; then `launch`. The client is found by its process name (`steam`; its command line
  is `./steam -silent ...`, so a match on the path found only the web helper).
- `steam-push.sh` installs `steam-library.py` with the rest, in its one archive.
- Lomiri accepts notifications on the freedesktop interface (`gdbus ... Notify` answered with an
  id).

## First tries, PC attached (2026-11-20, 17:34-17:42)

Hidden Steam stopped beforehand. The maintainer, phone upright: the six games are in the app
drawer. **Ys: Memories of Celceta** from its entry: the job started Steam (17:34:31), waited for its
sign-in, launched the game (its prefix's start 17:34:49); played and quit, `exit 0`. **ATRI** and
**Ys IX** then started from their entries with Steam already running, and quit correctly.

- Each job ended "failed" (status 1) although its game ran: `launch` ends by looking for a Steam
  window to close on the hidden screen, and when there is none, its last search fails. Fixed:
  `launch` returns 0 after that loop.
- **The notification did not show**, neither the test nor the job's, although Lomiri's
  notification server ("Lomiri notification server" 1.2) accepted both (it returned an id). Its
  capabilities include urgency, icons and `x-lomiri-*` hints. Three more tests with the maintainer
  watching (17:45: A urgent, B with an icon, C with an icon and Lomiri's hints): none showed. At the
  first, Lomiri logged `Notifications.qml:53: TypeError: Cannot read property 'width' of null` and
  two more errors in `Notification.qml`: Lomiri receives the notification and fails while drawing
  it. Whether that is every notification on this phone or only those from a process that is not a
  Lomiri app is not known yet. **Parked**: the call stays (harmless; it shows once Lomiri draws
  it); the wait is silent for now, and stage 4's library, a real app with a window, can show its
  own "starting" screen.

## The check: two games with no PC attached (2026-11-20, 17:47-17:50)

Hidden Steam stopped and the keep-screen-on request ended beforehand, so the phone behaved as in
normal use. The maintainer unplugged the phone and, from the app drawer:

| game | tapped | game process started | quit |
| --- | --- | --- | --- |
| Ys: Memories of Celceta (Steam started by the job) | 17:47:32 | 17:47:49 | `exit 0`, 17:49:09 |
| ATRI (Steam running) | 17:49:21 | 17:49:24 | `exit 0`, 17:49:53 |

Both started, played and quit fine; neither job ended "failed" (the `launch` fix). **3.8's exit is
met.**

Notifications, followed one step further: the maintainer's volume bubble and an incoming text
message show, so Lomiri draws notifications in general; ours come from a background job that
Lomiri links to no app. A test entry whose only command sends a notification ("Test D", started by
Lomiri as an app) did not show either, and Lomiri logged nothing for it, so it may not have run as
written (the `Exec` line's quoting); not followed further. Parked for stage 4: its library is a real
app with a window and can show its own "starting" screen.

Still open: K1 (a game started sideways comes up portrait; start upright, then turn), since the
game is Steam's process, not the entry's.

## Found later: a signed-out Steam (2026-11-20, 23:28)

The maintainer: Celceta "won't even launch any more". The start job had been waiting (23:28:41)
for a sign-in that did not come: hidden Steam was running but signed out. Its connection log:
at 23:27:12 Steam's server answered the sign-in with "Try another CM" / "Failure" and dropped the
connection, and the client scheduled its next try 582 s later ("attempt 15"); the job gave up
after its 3 minutes, and its notification does not show (Lomiri does not draw it, above). A
second tap failed because the job still existed. Restarting hidden Steam signed it in within 10 s.
**Fixed** in `steam-service.sh play`: when Steam is running but still "Logged Off" after 20 s of
waiting, the job restarts it once and waits for the fresh sign-in.

## Events

- 2026-11-20: 3.8 started (3.3 closed); plan written.
- 2026-11-20: entries, `steam-library.py` and `play` made; first tries with the PC attached (three
  games); notifications accepted but not shown (parked); the check without the PC: two games
  started and quit. **3.8 done.**
- 2026-11-20: a signed-out Steam stalled a start (its server dropped the sign-in, next try in
  582 s); `play` now restarts a client that stays signed out.

## The drawer icons through UTDeck's app (2026-12-03, apps 0.3.79-0.3.81)

Checked before the first alpha: the icons still started their games (Celeste, UTDeck closed: started, played, quit
cleanly), but **K1 was still there**: started sideways, the game came up portrait until the phone was turned. A
game started by hidden Steam alone belongs to no app, so Lomiri has no orientation rule for its window; from
UTDeck's library, its windows carry UTDeck's app id (Wine patch 0016) and get the app's landscape-only rule.
- **The icons now start the game through the app** (0.3.80): `steam-library.py` writes `Exec=lomiri-url-dispatcher
  utdeck://play/<appid>` (and `X-Lomiri-Supported-Orientations=landscape`); the click registers the `utdeck`
  scheme with Lomiri's URL dispatcher (`utdeck.url-dispatcher`, the manifest's `urls` hook) and its desktop entry
  takes the link (`launcher.sh %u`). The app reads the link at start (its arguments) or while running (Lomiri's
  `UriHandler`) and plays the game as the library's Play does (refused while a game runs, ignored during the
  first-time setup). With UTDeck closed and with it open: landscape from the start, one card (the maintainer).
- **Back to the drawer** (0.3.81): a game started from its icon that ends without a problem closes the app, so the
  player comes back to where the icon was tapped (one that ended with a problem keeps the app open to show it).
  With Steam's switch off, the 45 s stop of Steam goes to a user timer outside the app (`utdeck-steam-stop`, which
  Lomiri does not end with the app; the next game's start calls it off), since the app's own timer ends with it.
- Since 0.3.79 the click also carries Steam's compatibility tool for Linux games (`compatibilitytools.d/
  utdeck-linux`), until then put on the phone by hand.
K1 is closed for games started from UTDeck or its icons; a game started from Steam's own interface on a PC (remote
play, not used) would still be outside the app.
- 2026-12-03: **0.3.81 on the Ace 5**: started from Celeste's icon with UTDeck closed and with it open, the game
  quit back to the drawer, UTDeck closed; from the library's Play it came back to the library (the maintainer).
  **Two Celeste icons in the drawer** afterwards, with one desktop file on disk (none elsewhere in the home folder
  nor in Lomiri's `XDG_DATA_DIRS`): Celeste was the only game launched from its old entry (`systemd-run ...
  steam-service.sh play`) before `steam-library.py` replaced the file (written beside it, renamed over it), and
  Lomiri kept that launched app next to the new entry. Gone after a Lomiri restart (the maintainer). New installs
  write the entries with the new command once, so they do not meet it.
