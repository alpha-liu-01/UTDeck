#include "GameSettings.h"

#include <algorithm>

#include <QDBusArgument>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusVariant>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QRegularExpression>
#include <QScreen>
#include <QSet>

#include "Library.h"

namespace
{
const QString kOwnPrefix = QStringLiteral("own:");
const QRegularExpression kName(QStringLiteral("^[A-Za-z_][A-Za-z0-9_]*$"));
const QRegularExpression kOwnId(QStringLiteral("^[a-z0-9][a-z0-9._-]{0,63}$"));
const QRegularExpression kDigits(QStringLiteral("^\\d+$"));

// The settings the page shows, by their utdeck-env names.
const QStringList kKnown = {QStringLiteral("UTDECK_RUNTIME"), QStringLiteral("GAME_ARGS"),
                            QStringLiteral("UTDECK_RESOLUTION"), QStringLiteral("HODLL"),
                            QStringLiteral("UTDECK_BOOST"), QStringLiteral("UTDECK_PAUSE"), QStringLiteral("UTDECK_KEEP_AWAKE"),
                            QStringLiteral("FEX_X87REDUCEDPRECISION"), QStringLiteral("UTDECK_FILL"),
                            QStringLiteral("UTDECK_OVERLAY"), QStringLiteral("UTDECK_FPS_LIMIT"),
                            QStringLiteral("UTDECK_SCALE"), QStringLiteral("UTDECK_CLOCKS"),
                            QStringLiteral("UTDECK_FEX_STATS"), QStringLiteral("UTDECK_FEX_THUNKS"),
                            QStringLiteral("UTDECK_TOUCH_CONTROLS"), QStringLiteral("UTDECK_TOUCH_MOUSE")};

// The performance overlay's levels (stage 5.1; game-run.sh turns them into MangoHud's settings) and
// its places on the screen.
const QStringList kOverlayLevels = {QStringLiteral("off"), QStringLiteral("fps"), QStringLiteral("frametime"),
                                    QStringLiteral("full")};
const QStringList kOverlayPositions = {QStringLiteral("top-left"), QStringLiteral("top-center"),
                                       QStringLiteral("top-right")};
// How a game's picture smaller than the screen is scaled (stage 4.10; Wine patch 0006, our Wine base):
// fit (the default: as large as possible, its shape kept), stretch, center (1:1).
const QStringList kScales = {QStringLiteral("fit"), QStringLiteral("stretch"), QStringLiteral("center")};
// The frame rate limits (stage 5.2): the list for a phone without the display service (each divides a
// refresh rate such phones' panels offer). With the service (stage 6.7) the list comes from its modes,
// fpsLimitChoices(); a stored limit is any whole number game-run.sh takes (15 to 240) or "off".
const QStringList kFpsLimits = {QStringLiteral("28"), QStringLiteral("30"), QStringLiteral("40"),
                                QStringLiteral("45"), QStringLiteral("48"), QStringLiteral("60")};
// Wine patch 0008's screen-shaped modes: these heights, each as wide as the screen's shape makes it,
// rounded down to a multiple of 8, below the screen's own height and wider than 16:9.
const int kNativeHeights[] = {540, 720, 864, 900};
const QString kTimingService = QStringLiteral("io.github.alphaliu01.utdeck.DisplayTiming1");
const QString kTimingPath = QStringLiteral("/io/github/alphaliu01/utdeck/DisplayTiming1");
// The port's performance service (stage 6.9): a game's recommendation (game-defaults.env) applies only
// where it offers version 2 with its clock tables, as game-run.sh checks.
const QString kPerfService = QStringLiteral("io.github.alphaliu01.utdeck.Performance1");
const QString kPerfPath = QStringLiteral("/io/github/alphaliu01/utdeck/Performance1");
// A clock profile as the page writes it (game-run.sh's UTDECK_CLOCKS): auto, off, roles and
// device:kHz pairs, separated by commas.
const QRegularExpression kClocks(QStringLiteral("^[a-z0-9:,]{1,200}$"));

// A game's own frame cap may also be "settings" (stage 6.9): the user's cap for all games instead of the
// game's recommendation (game-run.sh then leaves the recommendation's cap out).
bool IsFpsLimit(const QString& v);
bool IsGameFpsLimit(const QString& v)
{
  return v == QLatin1String("settings") || IsFpsLimit(v);
}

// One property of the performance service, or an invalid QVariant without the service.
QVariant PerfProperty(const QString& name)
{
  QDBusMessage call = QDBusMessage::createMethodCall(kPerfService, kPerfPath, QStringLiteral("org.freedesktop.DBus.Properties"),
                                                     QStringLiteral("Get"));
  call << kPerfService << name;
  const QDBusMessage reply = QDBusConnection::systemBus().call(call, QDBus::Block, 1000);
  if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().isEmpty())
    return {};
  return reply.arguments().first().value<QDBusVariant>().variant();
}

// Whether the port offers clock profiles: Performance1 version 2 with at least one clock table.
bool PerfProfiles()
{
  if (PerfProperty(QStringLiteral("Version")).toUInt() < 2)
    return false;
  const QVariant tables = PerfProperty(QStringLiteral("Tables"));
  if (!tables.canConvert<QDBusArgument>())
    return false;
  const QDBusArgument arg = tables.value<QDBusArgument>();
  if (arg.currentType() != QDBusArgument::ArrayType)
    return false;
  arg.beginArray();
  const bool any = !arg.atEnd();
  arg.endArray();
  return any;
}

bool IsFpsLimit(const QString& v)
{
  if (v == QLatin1String("off"))
    return true;
  bool ok = false;
  const int fps = v.toInt(&ok);
  return ok && kDigits.match(v).hasMatch() && fps >= 15 && fps <= 240;
}

// The display service's modes (their exact refresh rates), or none without the service.
QList<double> DisplayModes()
{
  QList<double> rates;
  QDBusMessage call = QDBusMessage::createMethodCall(kTimingService, kTimingPath,
                                                     QStringLiteral("org.freedesktop.DBus.Properties"),
                                                     QStringLiteral("Get"));
  call << kTimingService << QStringLiteral("Modes");
  const QDBusMessage reply = QDBusConnection::systemBus().call(call, QDBus::Block, 1000);
  if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().isEmpty())
    return rates;
  const QDBusArgument arg = reply.arguments().first().value<QDBusVariant>().variant().value<QDBusArgument>();
  if (arg.currentType() != QDBusArgument::ArrayType)
    return rates;
  arg.beginArray();
  while (!arg.atEnd())
  {
    double rate = 0;
    qulonglong period = 0;
    arg.beginStructure();
    arg >> rate >> period;
    arg.endStructure();
    if (rate > 1)
      rates << rate;
  }
  arg.endArray();
  return rates;
}

// Even: the limit divides one of the modes within 1 %, the service's own test (it then sets that mode).
bool IsEven(int fps, const QList<double>& rates)
{
  for (double rate : rates)
    for (int n = 1; n <= 10 && rate / n >= fps * 0.99; n++)
      if (qAbs(rate / n - fps) <= fps * 0.01)
        return true;
  return false;
}

QString Wine()
{
  return QDir::homePath() + QStringLiteral("/utdeck-probe/wine");
}

// A Wine base's link (stage 6.8): wine/runtime for the default base, wine/runtime-proton for Proton's.
QString RuntimeLink(const QString& kind)
{
  return Wine() + (kind == QLatin1String("proton") ? QStringLiteral("/runtime-proton") : QStringLiteral("/runtime"));
}

// The installed version: the link's target without "runtime-" (11.16-20261129.8, proton11.0-20261129.2).
QString InstalledRuntime(const QString& kind)
{
  QString target = QFileInfo(RuntimeLink(kind)).symLinkTarget();
  target = QFileInfo(target).fileName();
  return target.startsWith(QLatin1String("runtime-")) ? target.mid(8) : target;
}

// Stage 7.4: a Steam game's builds, best first in the maintainer's order (appinfo.py's last column, e.g.
// "linux-64 windows-64"; about 0.1 s on the OnePlus Ace 5), and the user's choice of build (wine/builds.conf,
// "APPID windows|linux", written by steam-game.sh build), "auto" without one.
QStringList GameBuilds(const QString& app_id)
{
  QProcess p;
  p.start(QStringLiteral("python3"), {QStringLiteral("-I"), QDir::homePath() + QStringLiteral("/utdeck-probe/appinfo.py"), app_id});
  if (!p.waitForFinished(5000))
  {
    p.kill();
    p.waitForFinished(1000);
    return {};
  }
  const QStringList f = QString::fromUtf8(p.readAllStandardOutput()).trimmed().split(QLatin1Char('\t'));
  return f.size() > 6 ? f[6].split(QLatin1Char(' '), Qt::SkipEmptyParts) : QStringList();
}

QString BuildChoice(const QString& app_id)
{
  QFile file(Wine() + QStringLiteral("/builds.conf"));
  QString choice = QStringLiteral("auto");
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return choice;
  for (const QString& line : QString::fromUtf8(file.readAll()).split(QLatin1Char('\n')))
  {
    const QStringList f = line.simplified().split(QLatin1Char(' '));
    if (f.size() >= 2 && f[0] == app_id && (f[1] == QLatin1String("windows") || f[1] == QLatin1String("linux")))
      choice = f[1];
  }
  return choice;
}

// The x86 system's version (stage 7.5, L6: utdeck-probe/fex-rootfs/Ubuntu_24_04, its UTDECK-BUILD-INFO's first
// line, "UTDeck x86 system 20261204 (...)"), or "" where there is none.
QString InstalledX86()
{
  QFile file(Wine() + QStringLiteral("/../fex-rootfs/Ubuntu_24_04/UTDECK-BUILD-INFO"));
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return QString();
  static const QRegularExpression first(QStringLiteral("^UTDeck x86 system (\\S+)"));
  const QRegularExpressionMatch m = first.match(QString::fromUtf8(file.readLine()));
  return m.hasMatch() ? m.captured(1) : QString();
}

// The version runtimes.list names for a kind (its "KIND VERSION SHA256 URL" line; the last one wins, as
// in get-runtime.sh), or "".
QString ListedRuntime(const QString& kind)
{
  QFile file(Wine() + QStringLiteral("/runtimes.list"));
  QString version;
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return version;
  for (const QString& line : QString::fromUtf8(file.readAll()).split(QLatin1Char('\n')))
  {
    const QStringList f = line.simplified().split(QLatin1Char(' '));
    if (f.size() >= 4 && f[0] == kind)
      version = f[1];
  }
  return version;
}

// Whether version a is newer than b: their numbers compared in order (11.16-20261129.8 is 11, 16,
// 20261129, 8; proton11.0-20261124 is 11, 0, 20261124), a missing number counting as none, so
// 20261129.2 is newer than 20261129. A hand-built runtime newer than the list's is not "older".
bool NewerRuntime(const QString& a, const QString& b)
{
  static const QRegularExpression number(QStringLiteral("\\d+"));
  QList<qulonglong> na, nb;
  for (auto it = number.globalMatch(a); it.hasNext();)
    na.append(it.next().captured().toULongLong());
  for (auto it = number.globalMatch(b); it.hasNext();)
    nb.append(it.next().captured().toULongLong());
  return std::lexicographical_compare(nb.begin(), nb.end(), na.begin(), na.end());
}

// game-run.sh's label for a game: steam-<appid> or own-<id>.
QString Label(const QString& app_id)
{
  return app_id.startsWith(kOwnPrefix) ? QStringLiteral("own-") + app_id.mid(kOwnPrefix.size()) : QStringLiteral("steam-") + app_id;
}

// The game's recommendation (stage 6.9): game-defaults.env's line for its label, as NAME -> value (the
// line's first word is the label, then NAME=value words, a # starts a comment).
QHash<QString, QString> Recommendation(const QString& label)
{
  QHash<QString, QString> values;
  QFile file(Wine() + QStringLiteral("/game-defaults.env"));
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return values;
  while (!file.atEnd())
  {
    QString line = QString::fromUtf8(file.readLine());
    const int hash = line.indexOf(QLatin1Char('#'));
    if (hash >= 0)
      line.truncate(hash);
    const QStringList words = line.split(QRegularExpression(QStringLiteral("\\s+")), Qt::SkipEmptyParts);
    if (words.isEmpty() || words.first() != label)
      continue;
    for (const QString& word : words.mid(1))
    {
      const int eq = word.indexOf(QLatin1Char('='));
      if (eq > 0 && !values.contains(word.left(eq)))
        values.insert(word.left(eq), word.mid(eq + 1));
    }
    break;
  }
  return values;
}

// NAME=value lines of a file (the first of each name), comments and blank lines skipped.
QHash<QString, QString> ReadEnv(const QString& path)
{
  QHash<QString, QString> values;
  QFile file(path);
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return values;
  while (!file.atEnd())
  {
    const QString line = QString::fromUtf8(file.readLine()).trimmed();
    const int eq = line.indexOf(QLatin1Char('='));
    if (eq > 0 && !line.startsWith(QLatin1Char('#')) && !values.contains(line.left(eq)))
      values.insert(line.left(eq), line.mid(eq + 1));
  }
  return values;
}

// Stage 7.5 step 6: the compatibility tool Steam starts a game with, from the game's entry in Steam's
// CompatToolMapping (config.vdf, under InstallConfigStore/Software/Valve/Steam, where set-default.py
// writes it: the app id at five tabs, its "name" at six), or "" without one. "utdeck-linux" is a Linux
// game run through FEX. config.vdf also holds account data: only the mapping block is looked at, and
// nothing of the file is kept or shown.
QString SteamTool(const QString& app_id)
{
  if (!kDigits.match(app_id).hasMatch())
    return {};
  QFile file(QDir::homePath() + QStringLiteral("/.local/share/Steam/config/config.vdf"));
  if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
    return {};
  const QString block = QStringLiteral("\t\t\t\t\"CompatToolMapping\"");
  const QString block_end = QStringLiteral("\t\t\t\t}");
  const QString app = QStringLiteral("\t\t\t\t\t\"") + app_id + QLatin1Char('"');
  static const QRegularExpression name(QStringLiteral("^\\t{6}\"name\"\\t+\"([A-Za-z0-9_.-]*)\"$"));
  static const QRegularExpression any_app(QStringLiteral("^\\t{5}\"\\d+\"$"));
  bool in_block = false, in_app = false;
  while (!file.atEnd())
  {
    QString line = QString::fromUtf8(file.readLine());
    if (line.endsWith(QLatin1Char('\n')))
      line.chop(1);
    if (!in_block)
      in_block = line == block;
    else if (line == block_end)
      break;
    else if (any_app.match(line).hasMatch())
      in_app = line == app;
    else if (in_app)
    {
      const QRegularExpressionMatch m = name.match(line);
      if (m.hasMatch())
        return m.captured(1);
    }
  }
  return {};
}

// FEX's thunks for a Linux game (stage 7.5, L13; utdeck-linux's UTDECK_FEX_THUNKS): the game's OpenGL,
// Vulkan or both handed to the phone's ARM64 drivers. "off" (no line) is the emulated x86-64 drivers.
const QStringList kThunks = {QStringLiteral("off"), QStringLiteral("gl"), QStringLiteral("vk"), QStringLiteral("glvk")};

QString OneLine(const QString& value)
{
  QString v = value;
  return v.replace(QLatin1Char('\n'), QLatin1Char(' ')).replace(QLatin1Char('\r'), QLatin1Char(' ')).trimmed();
}

// The last LINES lines of a text, without terminal colours, long numbers masked (Steam's logs can hold
// the account's number).
QString Tail(const QString& text, int lines)
{
  static const QRegularExpression colours(QStringLiteral("\\x1b\\[[0-9;]*m"));
  static const QRegularExpression long_number(QStringLiteral("\\d{9,}"));
  QStringList all = text.split(QLatin1Char('\n'));
  if (all.size() > lines)
    all = all.mid(all.size() - lines);
  QString out = all.join(QLatin1Char('\n'));
  out.remove(colours);
  out.replace(long_number, QStringLiteral("(number)"));
  return out;
}

QString ReadAll(const QString& path, qint64 max_bytes)
{
  QFile file(path);
  if (!file.open(QIODevice::ReadOnly))
    return {};
  if (file.size() > max_bytes)
    file.seek(file.size() - max_bytes);
  return QString::fromUtf8(file.readAll());
}
}  // namespace

GameSettings::GameSettings(QObject* parent) : QObject(parent)
{
  m_download.setProcessChannelMode(QProcess::MergedChannels);
  connect(&m_download, &QProcess::stateChanged, this, &GameSettings::downloadChanged);
  connect(&m_download, &QProcess::finished, this, [this](int code, QProcess::ExitStatus status) {
    const QStringList out = QString::fromUtf8(m_download.readAll()).trimmed().split(QLatin1Char('\n'));
    const bool proton = m_download_kind == QLatin1String("proton");
    const bool ok = status == QProcess::NormalExit && code == 0 &&
                    QFileInfo(RuntimeLink(m_download_kind) + QStringLiteral("/bin/wine")).isExecutable();
    // get-runtime.sh's last lines are the prune's ("<kind>: in use ..."); the failure is its last line.
    m_download_result = !ok ? tr("The download failed: %1").arg(out.isEmpty() ? QString() : out.last().trimmed())
                        : proton ? tr("Proton 11's Wine base is installed (%1).").arg(InstalledRuntime(m_download_kind))
                                 : tr("The default Wine base is now %1.").arg(InstalledRuntime(m_download_kind));
    emit downloadChanged();
  });
}

QString GameSettings::envPath(const QString& app_id) const
{
  if (app_id.startsWith(kOwnPrefix))
  {
    const QString id = app_id.mid(kOwnPrefix.size());
    return kOwnId.match(id).hasMatch() ? Wine() + QStringLiteral("/own/") + id + QStringLiteral("/utdeck-env") : QString();
  }
  if (!kDigits.match(app_id).hasMatch())
    return {};
  return QDir::homePath() + QStringLiteral("/.local/share/Steam/steamapps/compatdata/") + app_id + QStringLiteral("/utdeck-env");
}

QVariantMap GameSettings::load(const QString& app_id) const
{
  QVariantMap s;
  const QString path = envPath(app_id);
  if (path.isEmpty())
    return s;
  const QHash<QString, QString> env = ReadEnv(path);
  const QHash<QString, QString> defaults = ReadEnv(Wine() + QStringLiteral("/defaults.env"));
  const auto value = [&](const QString& name, const QString& fallback) {
    return env.value(name, defaults.value(name, fallback));
  };
  s[QStringLiteral("runtime")] = value(QStringLiteral("UTDECK_RUNTIME"), QStringLiteral("utdeck")) == QLatin1String("proton")
                                     ? QStringLiteral("proton") : QStringLiteral("utdeck");
  s[QStringLiteral("args")] = env.value(QStringLiteral("GAME_ARGS"));
  s[QStringLiteral("resolution")] = value(QStringLiteral("UTDECK_RESOLUTION"), QStringLiteral("native"));
  // 32-bit code: "auto" (no HODLL: FEX, env.sh's default since stage 6.5), "box64" (HODLL=wowbox64.dll)
  // or "fex" (HODLL=libwow64fex.dll, the same as "auto" now).
  const QString hodll = value(QStringLiteral("HODLL"), QString());
  s[QStringLiteral("translator")] = hodll.contains(QLatin1String("fex"), Qt::CaseInsensitive)     ? QStringLiteral("fex")
                                    : hodll.contains(QLatin1String("box64"), Qt::CaseInsensitive) ? QStringLiteral("box64")
                                                                                                    : QStringLiteral("auto");
  // The boost as its number (0-1024; stage 6.9: a value other than 1024 is kept, not turned into on).
  const QString boost = value(QStringLiteral("UTDECK_BOOST"), QStringLiteral("0"));
  s[QStringLiteral("boost")] = boost != QLatin1String("0");
  s[QStringLiteral("boostValue")] = boost;
  s[QStringLiteral("pause")] = value(QStringLiteral("UTDECK_PAUSE"), QStringLiteral("0")) == QLatin1String("1");
  s[QStringLiteral("awake")] = value(QStringLiteral("UTDECK_KEEP_AWAKE"), QStringLiteral("0")) == QLatin1String("1");
  s[QStringLiteral("x87")] = value(QStringLiteral("FEX_X87REDUCEDPRECISION"), QStringLiteral("0")) == QLatin1String("1");
  s[QStringLiteral("fill")] = value(QStringLiteral("UTDECK_FILL"), QStringLiteral("0")) == QLatin1String("1");
  // FEX's statistics on the overlay (stage 6.8; a switch since stage 7.5 step 6).
  s[QStringLiteral("fexStats")] = value(QStringLiteral("UTDECK_FEX_STATS"), QStringLiteral("0")) == QLatin1String("1");
  // Stage 8.3: the touch controls (an on-screen gamepad over the game; game-run.sh, utdeck-input.py; a Linux
  // game's since stage 8, L16, through the port's Xwayland).
  s[QStringLiteral("touch")] = value(QStringLiteral("UTDECK_TOUCH_CONTROLS"), QStringLiteral("0")) == QLatin1String("1");
  // Stage 8.5: touch as the mouse moves it like a laptop's touchpad (Wine's trackpad mode; utdeck-input.py).
  s[QStringLiteral("trackpad")] = value(QStringLiteral("UTDECK_TOUCH_MOUSE"), QStringLiteral("direct")) == QLatin1String("trackpad");
  // Stage 7.5 step 6: a Steam game run by utdeck-linux (a Linux game under FEX) gets only the settings
  // that apply to it, and the thunks.
  s[QStringLiteral("linux")] = !app_id.startsWith(kOwnPrefix) && SteamTool(app_id) == QLatin1String("utdeck-linux");
  // Stage 7.4: the game's builds and the user's choice among them (a Steam game).
  if (!app_id.startsWith(kOwnPrefix))
  {
    s[QStringLiteral("builds")] = GameBuilds(app_id);
    s[QStringLiteral("build")] = BuildChoice(app_id);
  }
  const QString thunks = env.value(QStringLiteral("UTDECK_FEX_THUNKS"));
  s[QStringLiteral("thunks")] = kThunks.contains(thunks) ? thunks : QStringLiteral("off");
  // The game's own overlay level, or "" for the one in Settings (user.env).
  const QString overlay = env.value(QStringLiteral("UTDECK_OVERLAY"));
  s[QStringLiteral("overlay")] = kOverlayLevels.contains(overlay) ? overlay : QString();
  // The game's own frame rate limit, or "" for its recommendation or else the one in Settings (user.env),
  // or "settings" for the one in Settings over a recommendation (stage 6.9).
  const QString limit = env.value(QStringLiteral("UTDECK_FPS_LIMIT"));
  s[QStringLiteral("fpsLimit")] = IsGameFpsLimit(limit) ? limit : QString();
  // Stage 6.9: the game's recommendation (game-defaults.env), where the port offers clock profiles:
  // recommended {fpsLimit, clocks, level}, empty without one; performanceService: whether the port
  // offers them. performance: "" (the recommendation's profile, or none), "auto" (Balanced), "off" (Full
  // speed), "custom" (clocks: the game's own UTDECK_CLOCKS text).
  const bool profiles = PerfProfiles();
  s[QStringLiteral("performanceService")] = profiles;
  QVariantMap recommended;
  if (profiles)
  {
    const QHash<QString, QString> rec = Recommendation(Label(app_id));
    if (IsFpsLimit(rec.value(QStringLiteral("UTDECK_FPS_LIMIT"))))
      recommended[QStringLiteral("fpsLimit")] = rec.value(QStringLiteral("UTDECK_FPS_LIMIT"));
    if (kClocks.match(rec.value(QStringLiteral("UTDECK_CLOCKS"))).hasMatch())
      recommended[QStringLiteral("clocks")] = rec.value(QStringLiteral("UTDECK_CLOCKS"));
    if (kDigits.match(rec.value(QStringLiteral("UTDECK_THERMAL_LEVEL"))).hasMatch())
      recommended[QStringLiteral("level")] = rec.value(QStringLiteral("UTDECK_THERMAL_LEVEL"));
  }
  s[QStringLiteral("recommended")] = recommended;
  const QString clocks = env.value(QStringLiteral("UTDECK_CLOCKS"));
  s[QStringLiteral("performance")] = clocks.isEmpty() || !kClocks.match(clocks).hasMatch() ? QString()
                                     : clocks == QLatin1String("auto") || clocks == QLatin1String("off") ? clocks
                                                                                                         : QStringLiteral("custom");
  s[QStringLiteral("clocks")] = s[QStringLiteral("performance")] == QLatin1String("custom") ? clocks : QString();
  // The game's own scaling, or "" for the one in Settings (user.env).
  const QString scale = env.value(QStringLiteral("UTDECK_SCALE"));
  s[QStringLiteral("scale")] = kScales.contains(scale) ? scale : QString();
  // The other NAME=value lines, as the advanced text.
  QStringList advanced;
  QFile file(path);
  if (file.open(QIODevice::ReadOnly | QIODevice::Text))
    while (!file.atEnd())
    {
      const QString line = QString::fromUtf8(file.readLine()).trimmed();
      const int eq = line.indexOf(QLatin1Char('='));
      if (eq > 0 && !line.startsWith(QLatin1Char('#')) && !kKnown.contains(line.left(eq)))
        advanced << line;
    }
  s[QStringLiteral("advanced")] = advanced.join(QLatin1Char('\n'));
  return s;
}

bool GameSettings::save(const QString& app_id, const QVariantMap& s)
{
  const QString path = envPath(app_id);
  if (path.isEmpty())
    return false;
  // Stage 7.4: a new choice of build: steam-game.sh maps the game to the build's tool (Steam restarted for a
  // moment; it then downloads the build's files by itself), in a user unit of its own, so that closing the app
  // cannot leave Steam stopped halfway.
  const QString build = s.value(QStringLiteral("build")).toString();
  if (!app_id.startsWith(kOwnPrefix) &&
      (build == QLatin1String("auto") || build == QLatin1String("windows") || build == QLatin1String("linux")) &&
      build != BuildChoice(app_id))
    QProcess::startDetached(QStringLiteral("systemd-run"),
                            {QStringLiteral("--user"), QStringLiteral("--collect"), QStringLiteral("--quiet"),
                             QStringLiteral("--unit=utdeck-build-") + app_id, QStringLiteral("sh"),
                             QDir::homePath() + QStringLiteral("/utdeck-probe/steam/steam-game.sh"),
                             QStringLiteral("build"), app_id, build});
  const QHash<QString, QString> defaults = ReadEnv(Wine() + QStringLiteral("/defaults.env"));
  // Each setting's line, or "" for none (its default applies).
  QHash<QString, QString> want;
  const auto unless_default = [&](const QString& name, const QString& v, const QString& fallback) {
    want[name] = v == defaults.value(name, fallback) ? QString() : v;
  };
  want[QStringLiteral("UTDECK_RUNTIME")] = s.value(QStringLiteral("runtime")).toString() == QLatin1String("proton")
                                               ? QStringLiteral("proton") : QString();
  want[QStringLiteral("GAME_ARGS")] = OneLine(s.value(QStringLiteral("args")).toString());
  const QString resolution = s.value(QStringLiteral("resolution")).toString();
  want[QStringLiteral("UTDECK_RESOLUTION")] =
      QRegularExpression(QStringLiteral("^\\d{3,4}x\\d{3,4}$")).match(resolution).hasMatch() ? resolution : QString();
  const QString translator = s.value(QStringLiteral("translator")).toString();
  want[QStringLiteral("HODLL")] = translator == QLatin1String("fex")     ? QStringLiteral("libwow64fex.dll")
                                  : translator == QLatin1String("box64") ? QStringLiteral("wowbox64.dll")
                                                                         : QString();
  // The boost: off = 0; on = the number it had (1-1024; stage 6.9), else 1024.
  const int boost_value = s.value(QStringLiteral("boostValue")).toString().toInt();
  unless_default(QStringLiteral("UTDECK_BOOST"),
                 s.value(QStringLiteral("boost")).toBool()
                     ? QString::number(boost_value >= 1 && boost_value <= 1024 ? boost_value : 1024)
                     : QStringLiteral("0"),
                 QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_PAUSE"), s.value(QStringLiteral("pause")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_KEEP_AWAKE"), s.value(QStringLiteral("awake")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("FEX_X87REDUCEDPRECISION"), s.value(QStringLiteral("x87")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_FILL"), s.value(QStringLiteral("fill")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_FEX_STATS"), s.value(QStringLiteral("fexStats")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_TOUCH_CONTROLS"), s.value(QStringLiteral("touch")).toBool() ? QStringLiteral("1") : QStringLiteral("0"), QStringLiteral("0"));
  unless_default(QStringLiteral("UTDECK_TOUCH_MOUSE"), s.value(QStringLiteral("trackpad")).toBool() ? QStringLiteral("trackpad") : QStringLiteral("direct"), QStringLiteral("direct"));
  // The thunks: off writes no line (utdeck-linux's default).
  const QString thunks = s.value(QStringLiteral("thunks")).toString();
  want[QStringLiteral("UTDECK_FEX_THUNKS")] = kThunks.contains(thunks) && thunks != QLatin1String("off") ? thunks : QString();
  const QString overlay = s.value(QStringLiteral("overlay")).toString();
  want[QStringLiteral("UTDECK_OVERLAY")] = kOverlayLevels.contains(overlay) ? overlay : QString();
  const QString limit = s.value(QStringLiteral("fpsLimit")).toString();
  want[QStringLiteral("UTDECK_FPS_LIMIT")] = IsGameFpsLimit(limit) ? limit : QString();
  // The clock profile (stage 6.9): "" writes no line (the recommendation's, or none), so a better
  // recommendation in a later UTDeck reaches the game.
  const QString performance = s.value(QStringLiteral("performance")).toString();
  const QString clocks = OneLine(s.value(QStringLiteral("clocks")).toString()).remove(QLatin1Char(' ')).toLower();
  want[QStringLiteral("UTDECK_CLOCKS")] =
      performance == QLatin1String("auto") || performance == QLatin1String("off") ? performance
      : performance == QLatin1String("custom") && kClocks.match(clocks).hasMatch() ? clocks
                                                                                   : QString();
  const QString scale = s.value(QStringLiteral("scale")).toString();
  want[QStringLiteral("UTDECK_SCALE")] = kScales.contains(scale) ? scale : QString();

  // The old file: comments and blank lines stay; a setting's line is replaced where it was.
  QStringList out;
  QSet<QString> written;
  QFile old(path);
  if (old.open(QIODevice::ReadOnly | QIODevice::Text))
    while (!old.atEnd())
    {
      const QString line = QString::fromUtf8(old.readLine()).trimmed();
      const int eq = line.indexOf(QLatin1Char('='));
      const QString name = eq > 0 ? line.left(eq) : QString();
      if (line.isEmpty() || line.startsWith(QLatin1Char('#')))
        out << line;
      else if (kKnown.contains(name) && !written.contains(name))
      {
        if (!want.value(name).isEmpty())
          out << name + QLatin1Char('=') + want.value(name);
        written << name;
      }
    }
  for (const QString& name : kKnown)
    if (!written.contains(name) && !want.value(name).isEmpty())
      out << name + QLatin1Char('=') + want.value(name);
  // The advanced lines, as typed: NAME=value only, the page's own settings left to the page.
  for (const QString& raw : s.value(QStringLiteral("advanced")).toString().split(QLatin1Char('\n')))
  {
    const QString line = raw.trimmed();
    const int eq = line.indexOf(QLatin1Char('='));
    if (eq > 0 && kName.match(line.left(eq)).hasMatch() && !kKnown.contains(line.left(eq)))
      out << line;
  }
  while (!out.isEmpty() && out.last().isEmpty())
    out.removeLast();

  if (!QDir().mkpath(QFileInfo(path).path()))
    return false;
  QFile file(path + QStringLiteral(".new"));
  if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text))
    return false;
  file.write((out.join(QLatin1Char('\n')) + (out.isEmpty() ? QString() : QStringLiteral("\n"))).toUtf8());
  file.close();
  QFile::remove(path);
  return QFile::rename(path + QStringLiteral(".new"), path);
}

bool GameSettings::reset(const QString& app_id)
{
  if (envPath(app_id).isEmpty())
    return false;
  const QHash<QString, QString> d = ReadEnv(Wine() + QStringLiteral("/defaults.env"));
  QVariantMap s;
  s[QStringLiteral("runtime")] = QStringLiteral("utdeck");
  s[QStringLiteral("translator")] = QStringLiteral("auto");
  s[QStringLiteral("resolution")] = QStringLiteral("native");
  s[QStringLiteral("boost")] = d.value(QStringLiteral("UTDECK_BOOST"), QStringLiteral("0")) != QLatin1String("0");
  s[QStringLiteral("pause")] = d.value(QStringLiteral("UTDECK_PAUSE")) == QLatin1String("1");
  s[QStringLiteral("awake")] = d.value(QStringLiteral("UTDECK_KEEP_AWAKE")) == QLatin1String("1");
  s[QStringLiteral("x87")] = d.value(QStringLiteral("FEX_X87REDUCEDPRECISION")) == QLatin1String("1");
  s[QStringLiteral("fill")] = d.value(QStringLiteral("UTDECK_FILL")) == QLatin1String("1");
  return save(app_id, s);
}

QVariantMap GameSettings::loadGlobal() const
{
  const QHash<QString, QString> user = ReadEnv(Wine() + QStringLiteral("/user.env"));
  const QString overlay = user.value(QStringLiteral("UTDECK_OVERLAY"));
  const QString position = user.value(QStringLiteral("UTDECK_OVERLAY_POSITION"));
  const QString limit = user.value(QStringLiteral("UTDECK_FPS_LIMIT"));
  const QString scale = user.value(QStringLiteral("UTDECK_SCALE"));
  const QHash<QString, QString> defaults = ReadEnv(Wine() + QStringLiteral("/defaults.env"));
  QVariantMap g;
  g[QStringLiteral("overlay")] = kOverlayLevels.contains(overlay) ? overlay : QStringLiteral("off");
  g[QStringLiteral("overlayPosition")] = kOverlayPositions.contains(position) ? position : QStringLiteral("top-left");
  g[QStringLiteral("fpsLimit")] = IsFpsLimit(limit) ? limit : QStringLiteral("off");
  g[QStringLiteral("scale")] = kScales.contains(scale) ? scale : QStringLiteral("fit");
  // Steam's memory pushed out during a game (stage 5.3): on unless user.env or defaults.env says 0.
  g[QStringLiteral("steamReclaim")] =
      user.value(QStringLiteral("UTDECK_STEAM_RECLAIM"), defaults.value(QStringLiteral("UTDECK_STEAM_RECLAIM"), QStringLiteral("1")))
      != QLatin1String("0");
  // Steam's screen (stage 8.8): the GPU screen when user.env or defaults.env says "gpu".
  g[QStringLiteral("steamGpuScreen")] =
      user.value(QStringLiteral("UTDECK_STEAM_SCREEN"), defaults.value(QStringLiteral("UTDECK_STEAM_SCREEN"), QStringLiteral("xvfb")))
      == QLatin1String("gpu");
  return g;
}

bool GameSettings::saveGlobal(const QVariantMap& settings)
{
  const QString overlay = settings.value(QStringLiteral("overlay")).toString();
  const QString position = settings.value(QStringLiteral("overlayPosition")).toString();
  const QString limit = settings.value(QStringLiteral("fpsLimit")).toString();
  const QString scale = settings.value(QStringLiteral("scale")).toString();
  QStringList out;
  out << QStringLiteral("# UTDeck: the user's settings for all games (the app's Settings page); a game's own")
      << QStringLiteral("# settings (its utdeck-env) win over these, and these over defaults.env.");
  if (kOverlayLevels.contains(overlay) && overlay != QLatin1String("off"))
    out << QStringLiteral("UTDECK_OVERLAY=") + overlay;
  if (kOverlayPositions.contains(position) && position != QLatin1String("top-left"))
    out << QStringLiteral("UTDECK_OVERLAY_POSITION=") + position;
  if (IsFpsLimit(limit) && limit != QLatin1String("off"))
    out << QStringLiteral("UTDECK_FPS_LIMIT=") + limit;
  if (kScales.contains(scale) && scale != QLatin1String("fit"))
    out << QStringLiteral("UTDECK_SCALE=") + scale;
  // Written only when it differs from defaults.env's.
  const QHash<QString, QString> defaults = ReadEnv(Wine() + QStringLiteral("/defaults.env"));
  const bool reclaim_default = defaults.value(QStringLiteral("UTDECK_STEAM_RECLAIM"), QStringLiteral("1")) != QLatin1String("0");
  if (settings.contains(QStringLiteral("steamReclaim")) && settings.value(QStringLiteral("steamReclaim")).toBool() != reclaim_default)
    out << QStringLiteral("UTDECK_STEAM_RECLAIM=") + (settings.value(QStringLiteral("steamReclaim")).toBool() ? QStringLiteral("1") : QStringLiteral("0"));
  const bool gpu_default = defaults.value(QStringLiteral("UTDECK_STEAM_SCREEN"), QStringLiteral("xvfb")) == QLatin1String("gpu");
  if (settings.contains(QStringLiteral("steamGpuScreen")) && settings.value(QStringLiteral("steamGpuScreen")).toBool() != gpu_default)
    out << QStringLiteral("UTDECK_STEAM_SCREEN=") + (settings.value(QStringLiteral("steamGpuScreen")).toBool() ? QStringLiteral("gpu") : QStringLiteral("xvfb"));
  const QString path = Wine() + QStringLiteral("/user.env");
  QFile file(path + QStringLiteral(".new"));
  if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text))
    return false;
  file.write((out.join(QLatin1Char('\n')) + QLatin1Char('\n')).toUtf8());
  file.close();
  QFile::remove(path);
  return QFile::rename(path + QStringLiteral(".new"), path);
}

bool GameSettings::protonInstalled() const
{
  return QFileInfo(Wine() + QStringLiteral("/runtime-proton/bin/wine")).isExecutable();
}

void GameSettings::downloadProton()
{
  updateRuntime(QStringLiteral("proton"));
}

QVariantList GameSettings::runtimes() const
{
  QVariantList out;
  for (const QString& kind : {QStringLiteral("default"), QStringLiteral("proton"), QStringLiteral("x86")})
  {
    const QString installed =
        kind == QLatin1String("x86") ? InstalledX86()
        : QFileInfo(RuntimeLink(kind) + QStringLiteral("/bin/wine")).isExecutable() ? InstalledRuntime(kind) : QString();
    const QString listed = ListedRuntime(kind);
    QVariantMap r;
    r[QStringLiteral("kind")] = kind;
    r[QStringLiteral("name")] = kind == QLatin1String("proton") ? tr("Proton 11")
                                : kind == QLatin1String("x86") ? tr("x86 system (Linux games)")
                                                               : tr("Default (Wine 11.16)");
    r[QStringLiteral("installed")] = installed;
    r[QStringLiteral("listed")] = listed;
    r[QStringLiteral("update")] = !installed.isEmpty() && !listed.isEmpty() && NewerRuntime(listed, installed);
    out.append(r);
  }
  return out;
}

void GameSettings::updateRuntime(const QString& kind)
{
  if (m_download.state() != QProcess::NotRunning ||
      (kind != QLatin1String("default") && kind != QLatin1String("proton") && kind != QLatin1String("x86")))
    return;
  m_download_result.clear();
  m_download_kind = kind;
  m_download.start(QStringLiteral("sh"), {Wine() + QStringLiteral("/get-runtime.sh"), kind});
  emit downloadChanged();
}

QVariantMap GameSettings::lastRun(const QString& app_id) const
{
  QVariantMap run;
  run[QStringLiteral("summary")] = QString();
  run[QStringLiteral("log")] = QString();
  run[QStringLiteral("compat")] = QString();
  run[QStringLiteral("file")] = QString();
  const QString label = Label(app_id);
  if (envPath(app_id).isEmpty())
    return run;
  // The newest run of the game itself (not one of Steam's install scripts for it).
  const QDir games(Wine() + QStringLiteral("/games"));
  QString log;
  for (const QString& name : games.entryList({label + QStringLiteral("-*.log")}, QDir::Files, QDir::Time))
  {
    const QString first = ReadAll(games.filePath(name), 1 << 20).section(QLatin1Char('\n'), 0, 0);
    if (!first.contains(QLatin1String("iscriptevaluator")))
    {
      log = games.filePath(name);
      break;
    }
  }
  if (log.isEmpty())
    return run;
  const QString text = ReadAll(log, 4 << 20);
  static const QRegularExpression exit_line(QStringLiteral("(?:^|\\n)exit (-?\\d+)\\s*$"));
  const QRegularExpressionMatch exit = exit_line.match(text);
  const QString problem = Library::problemIn(text);
  QStringList summary;
  summary << tr("Started %1").arg(QFileInfo(log).birthTime().isValid()
                                      ? QFileInfo(log).birthTime().toString(QStringLiteral("yyyy-MM-dd HH:mm"))
                                      : QFileInfo(log).fileName());
  summary << (exit.hasMatch() ? tr("Ended with exit code %1.").arg(exit.captured(1)) : tr("Still running, or ended without a closing line."));
  if (!problem.isEmpty())
    summary << problem;
  run[QStringLiteral("summary")] = summary.join(QLatin1Char('\n'));
  run[QStringLiteral("log")] = Tail(text, 300);
  run[QStringLiteral("file")] = log;
  if (!app_id.startsWith(kOwnPrefix))
  {
    // Stage 7.5 step 6: a Linux game's start is in utdeck-linux's log instead.
    const QString name = SteamTool(app_id) == QLatin1String("utdeck-linux") ? QStringLiteral("utdeck-linux.log")
                                                                           : QStringLiteral("utdeck-compat.log");
    run[QStringLiteral("compat")] = Tail(ReadAll(QFileInfo(envPath(app_id)).path() + QLatin1Char('/') + name, 1 << 20), 80);
    run[QStringLiteral("compatName")] = name;
  }
  return run;
}

QVariantMap GameSettings::fpsLimitChoices() const
{
  const QList<double> rates = DisplayModes();
  QVariantList caps;
  if (rates.isEmpty())
  {
    for (const QString& fps : kFpsLimits)
      caps << QVariantMap{{QStringLiteral("value"), fps}, {QStringLiteral("even"), true}};
    return {{QStringLiteral("service"), false}, {QStringLiteral("caps"), caps}};
  }
  // Every whole rate a mode divides (within 1 %), down to 24, and the old list's others, marked.
  QList<int> all;
  for (double rate : rates)
    for (int n = 1; n <= 10 && rate / n >= 23.5; n++)
    {
      const int fps = qRound(rate / n);
      if (qAbs(rate / n - fps) <= fps * 0.01 && !all.contains(fps))
        all << fps;
    }
  for (const QString& v : kFpsLimits)
    if (!all.contains(v.toInt()))
      all << v.toInt();
  std::sort(all.begin(), all.end());
  for (int fps : all)
    caps << QVariantMap{{QStringLiteral("value"), QString::number(fps)}, {QStringLiteral("even"), IsEven(fps, rates)}};
  return {{QStringLiteral("service"), true}, {QStringLiteral("caps"), caps}};
}

QStringList GameSettings::resolutionChoices() const
{
  QStringList sizes{QStringLiteral("native")};
  const QScreen* screen = QGuiApplication::primaryScreen();
  const QSize logical = screen ? screen->size() : QSize();
  const qreal ratio = screen ? screen->devicePixelRatio() : 1;
  // In landscape, as games run: the longer side across.
  const int w = qRound(qMax(logical.width(), logical.height()) * ratio);
  const int h = qRound(qMin(logical.width(), logical.height()) * ratio);
  if (h < 600 || w <= h)
  {
    // The screen not readable: the list for 2400x1080, as before stage 6.7.
    sizes << QStringLiteral("1200x540") << QStringLiteral("1600x720") << QStringLiteral("1920x864")
          << QStringLiteral("2000x900");
    return sizes;
  }
  for (int height : kNativeHeights)
  {
    const int width = int(qint64(height) * w / h) & ~7;
    if (height >= h || width * 9 <= height * 16)
      continue;
    sizes << QStringLiteral("%1x%2").arg(width).arg(height);
  }
  return sizes;
}

