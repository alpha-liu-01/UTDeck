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
// Steam's main window and Big Picture, never a dialog (as SteamLaunch closes them).
const int kLargeWidth = 1000;
const int kLargeHeight = 500;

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
  // The app ends: Steam's screen must not stay on Lomiri as a window of an app that is gone.
  if (m_shown)
  {
    MinimizeLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight);
    SetXScreenShown(kSteamDisplay, false);
  }
}

void SteamScreen::poll()
{
  int state = XScreenShown(kSteamDisplay);
  // Steam ended while its screen was shown: nothing of Steam's to show, so the screen goes away.
  if (state == 1 && !starting() && !SteamRunning())
  {
    SetXScreenShown(kSteamDisplay, false);
    state = 0;
  }
  const bool available = state >= 0;
  bool shown = state == 1;
  // Nothing of Steam's draws on a hidden screen: hidden from outside (the card swiped away), or a window
  // Steam mapped again by itself.
  if (available && !shown && !m_keep_windows && !starting())
    MinimizeLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight);
  // Shown: Big Picture left with Steam's own "Exit Big Picture" (once it had come up) means back to the
  // library: Steam's desktop window, which it maps instead, is minimized and the screen hidden.
  if (shown && !m_keep_windows && !starting())
  {
    bool big_picture = false;
    for (const XLargeWindow& w : ListLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight))
      big_picture = big_picture || (w.big_picture && w.mapped);
    if (big_picture)
      m_big_picture_seen = true;
    else if (m_big_picture_seen)
    {
      m_big_picture_seen = false;
      MinimizeLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight);
      SetXScreenShown(kSteamDisplay, false);
      shown = false;
    }
  }
  if (available != m_available || shown != m_shown)
  {
    m_available = available;
    m_shown = shown;
    m_timer.setInterval(m_shown ? 1000 : 3000);
    emit changed();
  }
}

void SteamScreen::show()
{
  if (XScreenShown(kSteamDisplay) < 0 || starting())
    return;
  if (!SteamRunning())
  {
    QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
    env.insert(QStringLiteral("UTDECK_STEAM_SCREEN"), QStringLiteral("gpu"));
    m_starting.setProcessEnvironment(env);
    m_starting.start(QStringLiteral("sh"),
                     {QDir::homePath() + QStringLiteral("/utdeck-probe/steam/steam-service.sh"), QStringLiteral("ready")});
    emit changed();
    return;
  }
  SetXScreenShown(kSteamDisplay, true);
  m_shown_at = QDateTime::currentMSecsSinceEpoch();
  m_big_picture_seen = false;
  // Big Picture: the one minimized brought back, or Steam asked to open it (it maps it itself, and puts its
  // desktop window away). Steam's desktop windows stay minimized under it.
  unsigned long big_picture = 0;
  for (const XLargeWindow& w : ListLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight))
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
  if (exit_code == 0)
    show();
}

void SteamScreen::hide()
{
  MinimizeLargeXWindows(kSteamDisplay, kLargeWidth, kLargeHeight);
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
  m_back_after_game = true;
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
