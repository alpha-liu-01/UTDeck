#include "SteamScreen.h"

#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QProcessEnvironment>

#include <unistd.h>

#include "XScreen.h"

namespace
{
const char* const kSteamDisplay = ":50";  // hidden Steam's screen, Xvfb or the GPU screen (steam-service.sh)
// Steam's main window and Big Picture, never a dialog: their least size on Steam's screen (XScreen.h).
struct Large
{
  int w = 0, h = 0;
  Large() { SteamMainWindowSize(kSteamDisplay, &w, &h); }
};

// Steam's client runs: a process of this user named "steam".
bool SteamRunning()
{
  const uint uid = getuid();
  for (const QString& pid : QDir(QStringLiteral("/proc")).entryList(QDir::Dirs | QDir::NoDotAndDotDot))
  {
    if (!pid.front().isDigit() || QFileInfo(QStringLiteral("/proc/") + pid).ownerId() != uid)
      continue;
    QFile comm(QStringLiteral("/proc/") + pid + QStringLiteral("/comm"));
    if (comm.open(QIODevice::ReadOnly) && comm.readAll().trimmed() == "steam")
      return true;
  }
  return false;
}
// The Settings switch: UTDECK_STEAM_SCREEN in user.env, else in defaults.env, is "gpu"; Steam is installed; and
// the runtime has UTDeck's GLX (without it steam-service.sh keeps Steam on Xvfb, and a tap would restart Steam
// there again and again).
bool SteamScreenWanted()
{
  const QString wine = QDir::homePath() + QStringLiteral("/utdeck-probe/wine/");
  if (!QFileInfo::exists(QDir::homePath() + QStringLiteral("/.local/share/Steam/steamrtarm64/steam")) ||
      !QFileInfo::exists(wine + QStringLiteral("runtime/lib/gpu/gl/libGLX_utdeck.so.0")))
    return false;
  for (const QString& name : {QStringLiteral("user.env"), QStringLiteral("defaults.env")})
  {
    QFile file(wine + name);
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
      continue;
    QString value;
    while (!file.atEnd())
    {
      const QString line = QString::fromUtf8(file.readLine()).trimmed();
      if (line.startsWith(QLatin1String("UTDECK_STEAM_SCREEN=")))
        value = line.mid(20);
    }
    if (!value.isEmpty())
      return value == QLatin1String("gpu");
  }
  return false;
}
}  // namespace

SteamScreen::SteamScreen(QObject* parent) : QObject(parent)
{
  connect(&m_timer, &QTimer::timeout, this, &SteamScreen::poll);
  connect(&m_starting, &QProcess::finished, this, [this](int exit_code) { started(exit_code); });
  QFile xwayland(QStringLiteral("/usr/bin/Xwayland"));
  m_possible = xwayland.open(QIODevice::ReadOnly) && xwayland.readAll().contains("_XWAYLAND_SHOWN");
  m_timer.start(3000);
  poll();
}

SteamScreen::~SteamScreen()
{
  const Large large;
  // The app ends: Steam's screen must not stay on Lomiri as a window of an app that is gone.
  if (m_shown)
  {
    MinimizeLargeXWindows(kSteamDisplay, large.w, large.h);
    SetXScreenShown(kSteamDisplay, false);
  }
}

void SteamScreen::poll()
{
  const Large large;
  int state = XScreenShown(kSteamDisplay);
  // Steam ended while its screen was shown: nothing of Steam's to show, so the screen goes away.
  if (state == 1 && !starting() && !SteamRunning())
  {
    SetXScreenShown(kSteamDisplay, false);
    state = 0;
  }
  m_wanted = m_possible && SteamScreenWanted();
  const bool available = state >= 0 || m_wanted;
  bool shown = state == 1;
  // Nothing of Steam's draws on a hidden screen: hidden from outside (the card swiped away), or a window
  // Steam mapped again by itself. Except Steam's sign-in, which the setup page reads from the hidden screen.
  if (available && !shown && m_sign_in && state >= 0)
    RestoreLargeXWindows(kSteamDisplay, large.w, large.h);
  else if (available && !shown && !m_keep_windows && !starting())
    MinimizeLargeXWindows(kSteamDisplay, large.w, large.h);
  // Shown: Big Picture left with Steam's own "Exit Big Picture" (once it had come up) means back to the
  // library: Steam's desktop window, which it maps instead, is minimized and the screen hidden.
  if (shown && !m_keep_windows && !m_sign_in && !starting())
  {
    bool big_picture = false;
    for (const XLargeWindow& w : ListLargeXWindows(kSteamDisplay, large.w, large.h))
      big_picture = big_picture || (w.big_picture && w.mapped);
    if (big_picture)
      m_big_picture_seen = true;
    else if (m_big_picture_seen)
    {
      m_big_picture_seen = false;
      MinimizeLargeXWindows(kSteamDisplay, large.w, large.h);
      SetXScreenShown(kSteamDisplay, false);
      shown = false;
    }
  }
  if (available != m_available || shown != m_shown || (state >= 0) != m_running)
  {
    m_available = available;
    m_shown = shown;
    m_running = state >= 0;
    m_timer.setInterval(m_shown ? 1000 : 3000);
    emit changed();
  }
}

void SteamScreen::show()
{
  const Large large;
  const bool screen = XScreenShown(kSteamDisplay) >= 0;
  if ((!screen && !m_wanted) || starting())
    return;
  if (!screen || !SteamRunning())
  {
    // Steam not running (Steam's switch off, or Exit in Steam), or running without its GPU screen (on Xvfb,
    // the switch turned on while Steam ran): started, or restarted, on the GPU screen and signed in; then
    // shown (started()).
    QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
    env.insert(QStringLiteral("UTDECK_STEAM_SCREEN"), QStringLiteral("gpu"));
    m_starting.setProcessEnvironment(env);
    const QString service = QDir::homePath() + QStringLiteral("/utdeck-probe/steam/steam-service.sh");
    m_starting.start(QStringLiteral("sh"),
                     {QStringLiteral("-c"),
                      SteamRunning() ? QStringLiteral("sh \"$1\" stop && sh \"$1\" ready") : QStringLiteral("sh \"$1\" ready"),
                      QStringLiteral("steam-service"), service});
    emit changed();
    return;
  }
  SetXScreenShown(kSteamDisplay, true);
  m_shown_at = QDateTime::currentMSecsSinceEpoch();
  m_big_picture_seen = false;
  // Big Picture: the one minimized brought back, or Steam asked to open it (it maps it itself, and puts its
  // desktop window away). Steam's desktop windows stay minimized under it.
  unsigned long big_picture = 0;
  for (const XLargeWindow& w : ListLargeXWindows(kSteamDisplay, large.w, large.h))
  {
    if (w.big_picture && (w.mapped || w.minimized))
      big_picture = w.id;
    else if (w.mapped)
      MinimizeXWindow(kSteamDisplay, w.id);
  }
  if (!big_picture || !RestoreXWindow(kSteamDisplay, big_picture))
    QProcess::startDetached(
        QStringLiteral("sh"),
        {QStringLiteral("-c"),
         QStringLiteral("cd \"$HOME/.local/share/Steam/steamrtarm64\" && DISPLAY=:50 LD_LIBRARY_PATH=\"$PWD\" "
                        "./steam -silent steam://open/bigpicture > /dev/null 2>&1")});
  poll();
}

void SteamScreen::started(int exit_code)
{
  emit changed();
  if (exit_code == 0 && XScreenShown(kSteamDisplay) >= 0 && SteamRunning())
    show();
}

void SteamScreen::hide()
{
  const Large large;
  if (!m_keep_windows && !m_sign_in)
    MinimizeLargeXWindows(kSteamDisplay, large.w, large.h);
  SetXScreenShown(kSteamDisplay, false);
  poll();
}

void SteamScreen::restartSteam()
{
  if (!SteamRunning() || starting())
    return;
  const QString service = QDir::homePath() + QStringLiteral("/utdeck-probe/steam/steam-service.sh");
  QProcess::startDetached(QStringLiteral("sh"),
                          {QStringLiteral("-c"), QStringLiteral("sh \"$1\" stop && sh \"$1\" start"),
                           QStringLiteral("steam-service"), service});
}

void SteamScreen::hideForGame()
{
  if (!m_shown)
    return;
  m_back_after_game = !m_for_dialog;
  m_for_dialog = false;
  hide();
}

void SteamScreen::showDialog()
{
  const Large large;
  if (XScreenShown(kSteamDisplay) < 0)
    return;
  if (!m_shown)
    m_for_dialog = true;
  SetXScreenShown(kSteamDisplay, true);
  m_shown_at = QDateTime::currentMSecsSinceEpoch();
  unsigned long big_picture = 0;
  bool desktop = false;
  for (const XLargeWindow& w : ListLargeXWindows(kSteamDisplay, large.w, large.h))
  {
    if (!(w.minimized || w.mapped))
      continue;
    if (w.big_picture)
      big_picture = w.id;
    else
      desktop = RestoreXWindow(kSteamDisplay, w.id) || desktop;
  }
  // No desktop window: Steam draws the question inside Big Picture.
  if (!desktop && big_picture)
    RestoreXWindow(kSteamDisplay, big_picture);
  poll();
}

void SteamScreen::dialogEnded()
{
  if (!m_for_dialog)
    return;
  m_for_dialog = false;
  if (m_shown)
    hide();
}

void SteamScreen::gameEnded()
{
  if (!m_back_after_game)
    return;
  m_back_after_game = false;
  show();
}

void SteamScreen::libraryActivated()
{
  if (m_shown && QDateTime::currentMSecsSinceEpoch() - m_shown_at > 2000)
    hide();
}
