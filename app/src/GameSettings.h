#pragma once

#include <QObject>
#include <QProcess>
#include <QString>
#include <QVariantList>
#include <QVariantMap>

// Stage 4.6: one game's settings, Steam's or the user's own, as its utdeck-env file holds them
// (steamapps/compatdata/<appid>/utdeck-env, read by utdeck-compat; wine/own/<id>/utdeck-env, read by
// own-run.sh): one NAME=value per line, read at each start, winning over defaults.env.
//
// load() gives the settings the page shows: runtime ("utdeck" or "proton"), args, resolution ("native"
// or WxH), translator ("auto", "box64" or "fex", for 32-bit code), overlay (the performance overlay's level,
// stage 5.1: "off", "fps", "frametime", "full", or "" for the one in Settings), fpsLimit (the frame
// rate limit, stage 5.2: "off", a whole number from 15 to 240 (stage 6.7: fpsLimitChoices() lists them), or
// "" for the one in Settings),
// scale (a picture smaller than the screen, stage 4.10: "fit", "stretch", "center", or "" for the one
// in Settings), and the switches
// boost, pause, x87, fill (true = on; the default comes from defaults.env, so a switch at its default
// writes no line; boostValue keeps the boost's number, 1-1024), plus
// advanced: the file's other NAME=value lines as text.
// Stage 7.5 step 6: fexStats (FEX's statistics on the overlay, UTDECK_FEX_STATS), linux (true for a
// Steam game that Steam starts with utdeck-linux, the Linux game under FEX: the page then shows only the
// settings that apply to it) and thunks ("off", "gl", "vk" or "glvk": FEX's thunks for such a game,
// UTDECK_FEX_THUNKS; off writes no line).
// Stage 8.3: touch (the touch controls, an on-screen gamepad over a Windows game, UTDECK_TOUCH_CONTROLS; off
// writes no line; the in-game menu can change it too).
// Stage 8.5: trackpad (touch as the mouse moves it like a laptop's touchpad, UTDECK_TOUCH_MOUSE=trackpad; off, direct,
// writes no line; the in-game menu can change it too, with the trackpad's speed, UTDECK_TRACKPAD_SPEED).
// Stage 7.4: builds (a Steam game's builds, best first in the maintainer's order: "linux-64", "windows-64", ...)
// and build ("auto", "windows" or "linux": the user's choice, wine/builds.conf); a new choice is applied by
// steam-game.sh build (the game mapped to the build's tool, Steam restarted for a moment).
// Stage 6.9: fpsLimit may also be "settings" (the cap in Settings over the game's recommendation);
// recommended {fpsLimit, clocks, level} is the game's measured recommendation (game-defaults.env, the
// same line game-run.sh reads), empty without one or where the port offers no clock profiles
// (performanceService false); performance is the clock profile: "" (the recommendation's, or none;
// no line), "auto" (Balanced), "off" (Full speed), "custom" (clocks: the UTDECK_CLOCKS text). save() writes them back: comments and blank lines
// stay where they were, a setting's line is replaced in place (or dropped at its default), and the
// advanced lines follow at the end. Written to a new file renamed over the old one.
//
// Also the Wine bases (stage 6.8, runtime updates from the app): runtimes lists each base with its
// installed version (where wine/runtime or wine/runtime-proton points) and the version runtimes.list
// names (the list comes with each app update, home-files.sh); update is true when the list's is newer.
// updateRuntime(kind) downloads and installs the list's version through get-runtime.sh, which checks
// its checksum and keeps the one it replaces for going back; downloadProton() is the same for
// "proton" (a game's settings page, when Proton's base is chosen and missing). And the game's last
// run: its log's summary and last lines, with Steam's utdeck-compat.log for a Steam game (long numbers
// masked: Steam's logs can hold the account's).
class GameSettings : public QObject
{
  Q_OBJECT
  Q_PROPERTY(bool downloading READ downloading NOTIFY downloadChanged)
  Q_PROPERTY(QString downloadResult READ downloadResult NOTIFY downloadChanged)
  Q_PROPERTY(QString downloadKind READ downloadKind NOTIFY downloadChanged)
  Q_PROPERTY(QVariantList runtimes READ runtimes NOTIFY downloadChanged)

public:
  explicit GameSettings(QObject* parent = nullptr);

  bool downloading() const { return m_download.state() != QProcess::NotRunning; }
  QString downloadResult() const { return m_download_result; }
  // "default" or "proton": the base the running or last download is for.
  QString downloadKind() const { return m_download_kind; }
  // [{kind, name, installed, listed, update}], the default base first, then Proton's, then the x86 system for
  // Linux games (kind "x86", stage 7.5's L6); installed is "" for one not on the phone, listed "" for one the
  // list does not name.
  QVariantList runtimes() const;

  Q_INVOKABLE QVariantMap load(const QString& app_id) const;
  Q_INVOKABLE bool save(const QString& app_id, const QVariantMap& settings);
  // An empty utdeck-env: every setting back to its default (comments kept).
  Q_INVOKABLE bool reset(const QString& app_id);
  // The settings for all games (stage 5.1), in wine/user.env, which game-run.sh reads between a
  // game's own settings and defaults.env (defaults.env is replaced with each app update, user.env
  // stays): overlay ("off", "fps", "frametime" or "full"), overlayPosition ("top-left",
  // "top-center" or "top-right"), fpsLimit ("off" or 15 to 240) and
  // steamReclaim (stage 5.3: hidden Steam pushed out of RAM during a game; true unless turned off) and
  // scale ("fit", "stretch" or "center", stage 4.10) and steamGpuScreen (stage 8.8: hidden Steam on UTDeck's
  // GPU screen, UTDECK_STEAM_SCREEN=gpu, instead of Xvfb; steam-service.sh reads it when it starts Steam). A
  // value at its default (off, top-left, fit, defaults.env's) writes no line.
  Q_INVOKABLE QVariantMap loadGlobal() const;
  Q_INVOKABLE bool saveGlobal(const QVariantMap& settings);
  // The frame rate limits to offer (stage 6.7): {service: whether the display service answered,
  // caps: [{value, even}]}. With the service, every whole rate one of its modes divides (down to 24)
  // and the old list's others, even = false where none divides it; without it the old list.
  Q_INVOKABLE QVariantMap fpsLimitChoices() const;
  // The resolutions to offer (stage 6.7): "native", then Wine patch 0008's screen-shaped modes for
  // this screen (heights 540, 720, 864, 900), as Wine computes them; the 2400x1080 list where the
  // screen cannot be read.
  Q_INVOKABLE QStringList resolutionChoices() const;
  Q_INVOKABLE bool protonInstalled() const;
  Q_INVOKABLE void downloadProton();
  Q_INVOKABLE void updateRuntime(const QString& kind);
  // The last run's log: {summary, log (its last lines), compat (Steam's utdeck-compat.log, last lines;
  // utdeck-linux.log for a Linux game), compatName (that file's name), file}; empty strings when the
  // game has not run.
  Q_INVOKABLE QVariantMap lastRun(const QString& app_id) const;

signals:
  void downloadChanged();

private:
  QString envPath(const QString& app_id) const;

  QProcess m_download;
  QString m_download_result;
  QString m_download_kind;
};
