#pragma once

#include <QObject>
#include <QProcess>
#include <QTimer>

// Stage 8.8: Steam's own interface, shown from the library (the header's Steam button).
//
// When hidden Steam runs on UTDeck's GPU screen (steam-service.sh with UTDECK_STEAM_SCREEN=gpu: a rootful
// Xwayland of the port's, display :50, P18), that screen is one window on Lomiri with this app's id. It
// starts hidden; show() puts it on screen and brings Steam's main window up inside it, hide() minimizes
// Steam's windows inside it and takes it off the screen again. While it is shown it is a second window
// of this app, so the app switcher has two cards (Lomiri shows one per window). The library window stays:
// qtmir stops an app 1 s after its own process has no window left, and the screen's X server is not this
// app's process.
//
// Steam's windows are minimized whenever the screen goes away, whoever hid it (the card swiped away:
// Xwayland hides the screen itself and sets _XWAYLAND_SHOWN to 0), because a rootful screen completes
// every frame on its own 60 Hz clock: a Steam window left mapped would go on drawing unseen. Minimized,
// Chromium stops drawing and gives most of its GPU memory back (stage8-roadmap.md, "Does Chromium give
// its GPU memory back").
//
// While the screen is hidden, nothing of Steam's may draw on it: Steam maps its large windows again by itself
// (Big Picture after a game it started, its main window after a launch), so each poll minimizes any large
// window mapped on a hidden screen; not while the app waits on a Steam dialog (keepWindows), which Steam
// may draw inside its main window and SteamLaunch captures from there.
//
// A game started while Steam's screen was shown (from Steam's own Play button or Big Picture) hides the
// screen while it is in front (hideForGame) and brings it back when it ends (gameEnded), as on a Steam Deck:
// back to where the game was started from. A game started from the library returns to the library.
//
// Big Picture is what the button shows. Leaving it with Steam's own "Exit Big Picture" goes back to the library:
// the desktop window Steam maps instead is minimized and the screen hidden.
//
// Steam's dialogs (stage 8.8, B: an install's, an uninstall's, an agreement before a start) are answered on
// Steam's screen itself, drawn by the GPU and touched directly, instead of DialogPage's captured picture (which
// stays for Xvfb): showDialog() shows the screen with Steam's desktop window, where Steam draws them (a minimized
// one restored); dialogEnded() hides it again, unless it was already shown. While Steam is being asked
// (keepWindows), its windows are left mapped: hiding the screen then only hides it, so SteamLaunch's capture
// still sees the dialog and notices when it is gone. A game started after such a dialog returns to the library.
//
// Steam itself may be gone while its screen runs (the person chose Exit in Steam, or Steam crashed): a shown
// screen is then hidden, and show() starts hidden Steam again through steam-service.sh ("ready": started on
// the GPU screen and signed in) before it shows anything. Never Steam's own binary for that: with no Steam
// running, "steam -silent steam://..." starts a new client from this app, without steam-run.sh's
// environment, and it fails ("failed to load steamui.so", 2026-12-07).
//
// Signing in (2026-12-09): signed out, Steam shows only its sign-in, and after a sign-out from Big Picture it
// starts again in Big Picture, so its sign-in is that full-screen window. The setup page reads the QR code from a
// capture of the hidden screen, so while Steam is being signed in (signIn) its large windows are restored on the
// hidden screen instead of minimized; the page's "Steam's own sign-in window" shows the screen itself
// (showDialog). Before this, the sign-in was minimized like any other window: no QR code, and nothing to touch.
//
// Read every second (every 3 s while nothing is shown), each time with a new X connection: a connection
// kept open would end this app (Xlib's default) when Steam's screen is stopped.
class SteamScreen : public QObject
{
  Q_OBJECT
  // The button can show Steam: Steam runs on the GPU screen (it is there and has P18's property), or Steam is
  // installed and the Settings switch ("Steam's own interface", UTDECK_STEAM_SCREEN=gpu) is on, in which case
  // show() starts it and its screen first.
  Q_PROPERTY(bool available READ available NOTIFY changed)
  // The screen is on Lomiri now.
  Q_PROPERTY(bool shown READ shown NOTIFY changed)
  // Steam's GPU screen runs (Steam's dialogs are answered there, not in DialogPage's picture).
  Q_PROPERTY(bool running READ running NOTIFY changed)
  // show() is starting hidden Steam first (it takes up to a minute or two).
  Q_PROPERTY(bool starting READ starting NOTIFY changed)
  // The phone's Xwayland can be Steam's GPU screen: the port's, with P18 (it knows _XWAYLAND_SHOWN), so the
  // Settings page offers the switch.
  Q_PROPERTY(bool possible READ possible CONSTANT)
  // Set while Steam is asked something (SteamGames.asking) or SteamLaunch waits on a Steam dialog: Steam's
  // windows are left as they are.
  Q_PROPERTY(bool keepWindows MEMBER m_keep_windows)
  // Set while Steam is being signed in (the setup's sign-in step, or the app waiting for a signed-out Steam's
  // QR code): Steam's large windows are kept drawn on the hidden screen, a minimized one restored.
  Q_PROPERTY(bool signIn MEMBER m_sign_in)

 public:
  explicit SteamScreen(QObject* parent = nullptr);
  ~SteamScreen() override;

  bool available() const { return m_available; }
  bool shown() const { return m_shown; }
  bool running() const { return m_running; }
  bool starting() const { return m_starting.state() != QProcess::NotRunning; }
  bool possible() const { return m_possible; }

  // The screen on Lomiri, with Big Picture (the maintainer's choice, 2026-12-07): a minimized Big Picture
  // restored, or Steam asked to open it (steam://open/bigpicture); Steam's desktop window stays minimized.
  Q_INVOKABLE void show();
  // Steam's windows minimized, then the screen off Lomiri.
  Q_INVOKABLE void hide();
  // The library window became active: the person went back to it (its card in the app switcher), so
  // Steam's screen goes away, unless it was shown in the last 2 s (Lomiri's own focus changes then).
  Q_INVOKABLE void libraryActivated();
  // The Settings switch changed UTDECK_STEAM_SCREEN (already saved): a running hidden Steam is stopped and
  // started again by steam-service.sh, which puts it on the screen now chosen. Steam not running: nothing,
  // its next start follows the setting. The caller makes sure no game runs.
  Q_INVOKABLE void restartSteam();
  // A game came to the front: a shown screen is hidden, and remembered for gameEnded().
  Q_INVOKABLE void hideForGame();
  // The game ended: the screen comes back if hideForGame() hid it.
  Q_INVOKABLE void gameEnded();
  // Steam waits on a dialog (DialogPage opened, or its "Show Steam's screen"): the screen shown with Steam's
  // desktop window, where Steam draws it.
  Q_INVOKABLE void showDialog();
  // The wait is over: the screen hidden again if showDialog() showed it.
  Q_INVOKABLE void dialogEnded();

 signals:
  void changed();

 private:
  void poll();
  void started(int exit_code);

  QTimer m_timer;
  QProcess m_starting;
  bool m_possible = false;
  bool m_wanted = false;   // the Settings switch is on and Steam is installed (read at each poll)
  bool m_keep_windows = false;
  bool m_sign_in = false;
  bool m_back_after_game = false;
  bool m_big_picture_seen = false;   // Big Picture came up since the last show()
  bool m_running = false;
  bool m_for_dialog = false;         // shown by showDialog(), hidden again by dialogEnded()
  bool m_available = false;
  bool m_shown = false;
  qint64 m_shown_at = 0;
};
