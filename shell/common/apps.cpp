#include "apps.hpp"

#include "theme.hpp"

#include <QDir>
#include <QPainter>
#include <QPixmapCache>
#include <QFile>
#include <QFileInfo>
#include <QRegularExpression>
#include <QHash>
#include <QLocale>
#include <QProcess>
#include <QStandardPaths>
#include <QTextStream>
#include <algorithm>

namespace zuno {
namespace {

QStringList appDirs() {
    return QStandardPaths::standardLocations(QStandardPaths::ApplicationsLocation);
}

// Minimal .desktop reader: [Desktop Entry] group, localized Name, no escapes
// beyond what Exec needs.
std::optional<App> parse(const QString &path, const QString &id) {
    QFile f(path);
    if (!f.open(QIODevice::ReadOnly | QIODevice::Text)) return std::nullopt;
    QTextStream in(&f);
    bool inEntry = false;
    QHash<QString, QString> kv;
    while (!in.atEnd()) {
        const QString line = in.readLine().trimmed();
        if (line.isEmpty() || line.startsWith('#')) continue;
        if (line.startsWith('[')) {
            inEntry = line == "[Desktop Entry]";
            continue;
        }
        if (!inEntry) continue;
        const int eq = line.indexOf('=');
        if (eq > 0) kv.insert(line.left(eq).trimmed(), line.mid(eq + 1).trimmed());
    }
    if (kv.value("Type") != "Application" || kv.value("Exec").isEmpty()) return std::nullopt;
    if (kv.value("Hidden") == "true") return std::nullopt;
    // Android's own system apps (Waydroid lists them all) and Waydroid's full
    // Android screen stay out of the Dock, Launchpad and Spotlight; only apps
    // the person installed show.
    static const QRegularExpression androidSystem(
        "^(waydroid\\.(com\\.android\\.|org\\.lineageos\\.|com\\.google\\.android\\.|org\\.chromium\\.webview)|"
        "Waydroid$|id\\.waydro\\.)");
    if (androidSystem.match(id).hasMatch()) return std::nullopt;
    if (kv.contains("TryExec") &&
        QStandardPaths::findExecutable(kv.value("TryExec")).isEmpty() &&
        !QFileInfo(kv.value("TryExec")).isExecutable())
        return std::nullopt;

    App a;
    a.id = id;
    a.path = path;
    const QLocale loc;
    const QString lang = loc.name();                // te_IN
    const QString shortLang = lang.section('_', 0, 0);
    a.name = kv.value("Name[" + lang + "]", kv.value("Name[" + shortLang + "]", kv.value("Name")));
    a.iconName = kv.value("Icon");
    a.exec = kv.value("Exec");
    a.wmClass = kv.value("StartupWMClass");
    a.keywords = kv.value("Keywords").split(';', Qt::SkipEmptyParts) +
                 kv.value("GenericName").split(';', Qt::SkipEmptyParts);
    a.noDisplay = kv.value("NoDisplay") == "true" ||
                  kv.value("OnlyShowIn").size() > 0 && !kv.value("OnlyShowIn").contains("ZunoOS");
    return a;
}

}  // namespace

QIcon App::icon() const {
    if (iconName.startsWith('/')) return QIcon(iconName);
    QIcon i = QIcon::fromTheme(iconName);
    return i.isNull() ? QIcon::fromTheme("application-x-executable") : i;
}

QPixmap App::tile(int px, qreal dpr) const {
    const int size = qRound(px * dpr);
    const QString key = QStringLiteral("zuno-tile:%1:%2:%3").arg(id, iconName).arg(size);
    QPixmap pm;
    if (QPixmapCache::find(key, &pm)) return pm;
    pm = QPixmap(size, size);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHints(QPainter::Antialiasing | QPainter::SmoothPixmapTransform);
    const QIcon ic = icon();
    if (iconName.startsWith("zuno-")) {
        ic.paint(&p, QRect(0, 0, size, size));
    } else {
        // Same grid as the ZunoOS icons: the tile spans 824/1024 of the canvas.
        const double m = size * 100.0 / 1024.0;
        const QRectF t(m, m, size - 2 * m, size - 2 * m);
        for (auto [dy, alpha] : {std::pair{0.012, 26}, std::pair{0.024, 14}}) {
            p.fillPath(theme::squircle(t.translated(0, size * dy)), QColor(0, 0, 0, alpha));
        }
        QLinearGradient g(t.topLeft(), t.bottomLeft());
        g.setColorAt(0, QColor(255, 255, 255));
        g.setColorAt(1, QColor(236, 236, 241));
        p.fillPath(theme::squircle(t), g);
        p.setPen(QPen(QColor(0, 0, 0, 26), qMax(1.0, size / 340.0)));
        p.drawPath(theme::squircle(t));
        const double inner = t.width() * 0.68;
        const QRectF r(t.center().x() - inner / 2, t.center().y() - inner / 2, inner, inner);
        ic.paint(&p, r.toRect());
    }
    p.end();
    QPixmapCache::insert(key, pm);
    return pm;
}

bool App::launch(const QStringList &files) const {
    QStringList args = QProcess::splitCommand(exec);
    QStringList out;
    for (const QString &a : args) {
        if (a == "%f" || a == "%u") {
            if (!files.isEmpty()) out << files.first();
        } else if (a == "%F" || a == "%U") {
            out << files;
        } else if (a == "%i") {
            if (!iconName.isEmpty()) out << "--icon" << iconName;
        } else if (a == "%c") {
            out << name;
        } else if (a == "%k") {
            out << path;
        } else if (a.size() == 2 && a.startsWith('%')) {
            // other field codes are deprecated: drop them
        } else {
            out << QString(a).replace("%%", "%");
        }
    }
    if (out.isEmpty()) return false;
    const QString prog = out.takeFirst();
    return QProcess::startDetached(prog, out, QDir::homePath());
}

bool App::matches(const QString &appId) const {
    if (appId.isEmpty()) return false;
    auto eq = [&](const QString &s) { return !s.isEmpty() && s.compare(appId, Qt::CaseInsensitive) == 0; };
    if (eq(id) || eq(wmClass)) return true;
    // "org.kde.kcalc" vs "kcalc", "firefox-esr" vs "firefox-esr"
    return eq(id.section('.', -1));
}

std::optional<App> findApp(const QString &id) {
    for (const QString &dir : appDirs()) {
        const QString p = dir + '/' + id + ".desktop";
        if (QFileInfo::exists(p)) return parse(p, id);
    }
    return std::nullopt;
}

QList<App> allApps() {
    QHash<QString, App> seen;
    for (const QString &dir : appDirs()) {   // earlier dirs win, as in the spec
        const QDir d(dir);
        for (const QFileInfo &fi : d.entryInfoList({"*.desktop"}, QDir::Files)) {
            const QString id = fi.completeBaseName();
            if (seen.contains(id)) continue;
            if (auto a = parse(fi.filePath(), id)) seen.insert(id, *a);
            else seen.insert(id, App{.id = id, .noDisplay = true});
        }
    }
    QList<App> out;
    for (const App &a : seen)
        if (!a.noDisplay && !a.name.isEmpty()) out << a;
    std::sort(out.begin(), out.end(), [](const App &a, const App &b) {
        return QString::localeAwareCompare(a.name, b.name) < 0;
    });
    return out;
}

std::optional<App> appForWindow(const QString &appId) {
    if (auto a = findApp(appId)) return a;
    for (const App &a : allApps())
        if (a.matches(appId)) return a;
    return std::nullopt;
}

}  // namespace zuno
