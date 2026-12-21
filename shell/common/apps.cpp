#include "apps.hpp"

#include <QDir>
#include <QFile>
#include <QFileInfo>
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
