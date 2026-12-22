#include "catalog.hpp"

#include <QCoreApplication>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QPointer>
#include <QProcess>
#include <QThread>
#include <QXmlStreamReader>

#include <algorithm>

namespace zuno::appcenter {
namespace {

const char *kFlathubRepo = "https://dl.flathub.org/repo/flathub.flatpakrepo";

// Apps people look for first, shown on the Discover page when Flathub has them.
const QStringList kFeatured{
    "org.gimp.GIMP", "org.videolan.VLC", "org.inkscape.Inkscape", "org.kde.krita",
    "org.blender.Blender", "com.obsproject.Studio", "org.audacityteam.Audacity", "org.telegram.desktop",
    "com.spotify.Client", "us.zoom.Zoom", "com.visualstudio.code", "org.mozilla.Thunderbird",
    "org.chromium.Chromium", "com.valvesoftware.Steam", "org.kde.kdenlive", "md.obsidian.Obsidian",
};

QString flatpakArch() {
    QProcess p;
    p.start("flatpak", {"--default-arch"});
    if (p.waitForFinished(3000) && p.exitCode() == 0) return QString::fromUtf8(p.readAllStandardOutput()).trimmed();
    return {};
}

QString capture(const QStringList &args) {
    QProcess p;
    p.start("flatpak", args);
    if (!p.waitForFinished(20000) || p.exitStatus() != QProcess::NormalExit || p.exitCode() != 0) return {};
    return QString::fromUtf8(p.readAllStandardOutput());
}

bool otherLanguage(const QXmlStreamReader &x) {
    const QStringView lang = x.attributes().value("xml:lang");
    return !lang.isEmpty() && lang != u"en" && lang != u"en_US" && lang != u"C";
}

// One <component> from the AppStream catalog; the reader is just inside it.
AppInfo readComponent(QXmlStreamReader &x, const QString &dir) {
    AppInfo a;
    int bestShot = 0;
    QString icon64;
    while (x.readNextStartElement()) {
        const QStringView n = x.name();
        if (n == u"id") {
            const QString id = x.readElementText().trimmed();
            if (a.id.isEmpty()) a.id = id.endsWith(".desktop") ? id.chopped(8) : id;
        } else if (n == u"bundle") {
            const bool flatpak = x.attributes().value("type") == u"flatpak";
            const QString ref = x.readElementText().trimmed();   // app/org.gimp.GIMP/x86_64/stable
            if (flatpak && ref.startsWith("app/")) a.id = ref.section('/', 1, 1);
            else if (flatpak) a.id = "!" + ref;   // a runtime: not shown
        } else if (n == u"name" && !otherLanguage(x)) {
            a.name = x.readElementText().trimmed();
        } else if (n == u"name") {
            x.skipCurrentElement();
        } else if (n == u"summary" && !otherLanguage(x)) {
            a.summary = x.readElementText().simplified();
        } else if (n == u"developer_name" && !otherLanguage(x)) {
            a.developer = x.readElementText().trimmed();
        } else if (n == u"developer") {
            while (x.readNextStartElement()) {
                if (x.name() == u"name" && !otherLanguage(x) && a.developer.isEmpty()) a.developer = x.readElementText().trimmed();
                else x.skipCurrentElement();
            }
        } else if (n == u"project_license") {
            a.license = x.readElementText().trimmed();
        } else if (n == u"url") {
            const bool home = x.attributes().value("type") == u"homepage";
            const QString u = x.readElementText().trimmed();
            if (home) a.homepage = u;
        } else if (n == u"icon") {
            const bool cached = x.attributes().value("type") == u"cached";
            const int h = x.attributes().value("height").toInt();
            const QString file = x.readElementText().trimmed();
            if (cached && (h == 128 || h == 0) && a.iconPath.isEmpty()) a.iconPath = dir + "/icons/128x128/" + file;
            else if (cached && h == 64) icon64 = dir + "/icons/64x64/" + file;
        } else if (n == u"categories") {
            while (x.readNextStartElement()) {
                if (x.name() == u"category") a.categories << x.readElementText().trimmed();
                else x.skipCurrentElement();
            }
        } else if (n == u"description") {
            while (x.readNextStartElement()) {
                if (x.name() == u"p") {
                    if (otherLanguage(x)) x.skipCurrentElement();
                    else a.description << x.readElementText(QXmlStreamReader::IncludeChildElements).simplified();
                } else if (x.name() == u"ul" || x.name() == u"ol") {
                    while (x.readNextStartElement()) {
                        if (x.name() == u"li" && !otherLanguage(x))
                            a.description << QString::fromUtf8("• ") + x.readElementText(QXmlStreamReader::IncludeChildElements).simplified();
                        else x.skipCurrentElement();
                    }
                } else {
                    x.skipCurrentElement();
                }
            }
        } else if (n == u"screenshots") {
            // The first screenshot, at the largest thumbnail up to 800 pixels wide.
            bool first = true;
            while (x.readNextStartElement()) {
                if (x.name() != u"screenshot" || !first) {
                    x.skipCurrentElement();
                    continue;
                }
                first = false;
                while (x.readNextStartElement()) {
                    if (x.name() == u"image") {
                        const bool thumb = x.attributes().value("type") == u"thumbnail";
                        const int w = x.attributes().value("width").toInt();
                        const QString url = x.readElementText().trimmed();
                        if (thumb && w <= 800 && w > bestShot) bestShot = w, a.screenshot = url;
                        else if (!thumb && a.screenshot.isEmpty()) a.screenshot = url;
                    } else {
                        x.skipCurrentElement();
                    }
                }
            }
        } else {
            x.skipCurrentElement();
        }
    }
    if (a.iconPath.isEmpty() || !QFileInfo::exists(a.iconPath)) a.iconPath = icon64;
    return a;
}

QList<AppInfo> parseCatalog(const QString &dir) {
    QByteArray xml;
    if (QFile f(dir + "/appstream.xml"); f.open(QIODevice::ReadOnly)) {
        xml = f.readAll();
    } else if (QFileInfo::exists(dir + "/appstream.xml.gz")) {
        QProcess p;
        p.start("gzip", {"-dc", dir + "/appstream.xml.gz"});
        if (p.waitForFinished(30000)) xml = p.readAllStandardOutput();
    }
    QList<AppInfo> out;
    QXmlStreamReader x(xml);
    while (!x.atEnd()) {
        x.readNext();
        if (!x.isStartElement() || x.name() != u"component") continue;
        const QStringView type = x.attributes().value("type");
        const bool app = type == u"desktop" || type == u"desktop-application";
        AppInfo a = readComponent(x, dir);
        // ZunoOS offers GenOffice as its office suite, not LibreOffice.
        if (a.id.startsWith("org.libreoffice.")) continue;
        if (app && !a.id.isEmpty() && !a.id.startsWith('!') && !a.name.isEmpty()) out << a;
    }
    std::sort(out.begin(), out.end(), [](const AppInfo &a, const AppInfo &b) {
        return QString::localeAwareCompare(a.name, b.name) < 0;
    });
    return out;
}

}  // namespace

QIcon AppInfo::icon() const {
    if (!iconPath.isEmpty() && QFileInfo::exists(iconPath)) return QIcon(iconPath);
    const QIcon themed = QIcon::fromTheme(id);   // installed apps export their icon
    return themed.isNull() ? QIcon::fromTheme("application-x-executable") : themed;
}

QList<std::pair<QString, QString>> categories() {
    return {{"Office", QObject::tr("Productivity")}, {"Graphics", QObject::tr("Graphics & Design")},
            {"AudioVideo", QObject::tr("Music & Video")}, {"Game", QObject::tr("Games")},
            {"Network", QObject::tr("Internet")},        {"Development", QObject::tr("Developer Tools")},
            {"Education", QObject::tr("Education")},     {"Utility", QObject::tr("Utilities")}};
}

Store::Store(QObject *parent) : QObject(parent) {}

const AppInfo *Store::find(const QString &id) const {
    auto it = index.constFind(id);
    return it == index.constEnd() ? nullptr : &catalog[*it];
}

QList<const AppInfo *> Store::search(const QString &text, const QString &category) const {
    const QString q = text.trimmed();
    QList<std::pair<int, const AppInfo *>> hits;
    for (const AppInfo &a : catalog) {
        if (!category.isEmpty() && !a.categories.contains(category)) continue;
        int rank = 3;
        if (q.isEmpty()) rank = 0;
        else if (a.name.startsWith(q, Qt::CaseInsensitive)) rank = 0;
        else if (a.name.contains(q, Qt::CaseInsensitive)) rank = 1;
        else if (a.summary.contains(q, Qt::CaseInsensitive) || a.id.contains(q, Qt::CaseInsensitive) ||
                 a.developer.contains(q, Qt::CaseInsensitive)) rank = 2;
        if (rank < 3) hits << std::pair{rank, &a};
    }
    std::stable_sort(hits.begin(), hits.end(), [](auto &a, auto &b) { return a.first < b.first; });
    QList<const AppInfo *> out;
    for (auto &[r, a] : hits) out << a;
    return out;
}

QList<const AppInfo *> Store::featured() const {
    QList<const AppInfo *> out;
    for (const QString &id : kFeatured)
        if (const AppInfo *a = find(id)) out << a;
    return out;
}

void Store::readRemotes() {
    flathub = capture({"remotes", "--columns=name"}).split('\n').contains("flathub");
}

void Store::readCatalog() {
    if (appstreamDir.isEmpty()) {
        const QString arch = flatpakArch();
        appstreamDir = qEnvironmentVariable("ZUNO_APPSTREAM_DIR",
                                            "/var/lib/flatpak/appstream/flathub/" + arch + "/active");
    }
    // Reading ~3000 apps takes a moment: do it away from the window.
    const QString dir = appstreamDir;
    QPointer<Store> self(this);
    QThread *t = QThread::create([self, dir] {
        QList<AppInfo> list = parseCatalog(dir);
        QMetaObject::invokeMethod(QCoreApplication::instance(), [self, list = std::move(list)]() mutable {
            if (!self) return;
            self->catalog = std::move(list);
            self->index.clear();
            for (int i = 0; i < self->catalog.size(); ++i) self->index[self->catalog[i].id] = i;
            emit self->changed();
        });
    });
    connect(t, &QThread::finished, t, &QObject::deleteLater);
    t->start();
}

void Store::readInstalled() {
    installedIds.clear();
    installedList.clear();
    for (const QString &line : capture({"list", "--app", "--columns=application,name,version,size"}).split('\n', Qt::SkipEmptyParts)) {
        const QStringList f = line.split('\t');
        if (f.value(0).isEmpty()) continue;
        installedIds << f[0];
        installedList << Installed{f[0], f.value(1, f[0]), f.value(2), f.value(3)};
    }
    std::sort(installedList.begin(), installedList.end(), [](const Installed &a, const Installed &b) {
        return QString::localeAwareCompare(a.name, b.name) < 0;
    });
}

void Store::readUpdates() {
    // Asking Flathub takes a few seconds, so this runs in the background.
    if (!flathub) {
        updateList.clear();
        return;
    }
    auto *p = new QProcess(this);
    connect(p, &QProcess::finished, this, [this, p](int code) {
        p->deleteLater();
        if (code != 0) return;
        updateList.clear();
        for (const QString &line : QString::fromUtf8(p->readAllStandardOutput()).split('\n', Qt::SkipEmptyParts)) {
            const QStringList f = line.split('\t');
            if (!f.value(0).isEmpty() && installedIds.contains(f[0])) updateList << Update{f[0], f.value(1, f[0]), f.value(2)};
        }
        emit changed();
    });
    p->start("flatpak", {"remote-ls", "--updates", "--app", "--columns=application,name,version"});
}

void Store::load() {
    readRemotes();
    readInstalled();
    emit changed();
    if (!flathub) return;
    readCatalog();
    readUpdates();
    // Without a catalog, or with one older than a day, fetch a fresh one.
    const QFileInfo xml(appstreamDir + "/appstream.xml");
    const QFileInfo gz(appstreamDir + "/appstream.xml.gz");
    const QDateTime when = xml.exists() ? xml.lastModified() : gz.lastModified();
    if ((!xml.exists() && !gz.exists()) || when.secsTo(QDateTime::currentDateTime()) > 24 * 3600) refreshCatalog();
}

void Store::refreshCatalog() {
    if (busy.contains("catalog")) return;
    busy << "catalog";
    emit changed();
    auto *p = new QProcess(this);
    connect(p, &QProcess::finished, this, [this, p](int code) {
        p->deleteLater();
        busy.remove("catalog");
        if (code == 0) readCatalog();
        else emit failed(tr("Could not reach Flathub"), tr("Check the internet connection and try again."));
        emit changed();
    });
    p->start("flatpak", {"update", "--appstream", "flathub"});
}

void Store::addFlathub() {
    run("flathub", {"remote-add", "--if-not-exists", "flathub", kFlathubRepo}, tr("Set up Flathub"));
}

void Store::run(const QString &id, const QStringList &args, const QString &what) {
    if (busy.contains(id)) return;
    busy << id;
    emit changed();
    auto *p = new QProcess(this);
    p->setProcessChannelMode(QProcess::MergedChannels);
    connect(p, &QProcess::finished, this, [this, p, id, what](int code, QProcess::ExitStatus st) {
        p->deleteLater();
        busy.remove(id);
        const QString out = QString::fromUtf8(p->readAll());
        if (st != QProcess::NormalExit || code != 0) {
            // flatpak ends its complaint with the reason; show that line.
            QString why;
            for (const QString &l : out.split('\n', Qt::SkipEmptyParts))
                if (l.contains("error", Qt::CaseInsensitive)) why = l.section(':', 1).trimmed();
            emit failed(what, why.isEmpty() ? tr("Something went wrong. Try again later.") : why);
        }
        readRemotes();
        readInstalled();
        emit changed();
        if (id == "flathub" && flathub) refreshCatalog();
        if (flathub) readUpdates();
    });
    connect(p, &QProcess::errorOccurred, this, [this, p, id, what](QProcess::ProcessError e) {
        if (e != QProcess::FailedToStart) return;
        p->deleteLater();
        busy.remove(id);
        emit failed(what, tr("Flatpak is not installed."));
        emit changed();
    });
    p->start("flatpak", args);
}

void Store::install(const QString &id) {
    const AppInfo *a = find(id);
    run(id, {"install", "-y", "--noninteractive", "flathub", id}, tr("Could not install %1").arg(a ? a->name : id));
}

void Store::remove(const QString &id) {
    run(id, {"uninstall", "-y", "--noninteractive", id}, tr("Could not remove the app"));
}

void Store::update(const QString &id) {
    if (id.isEmpty()) run("*", {"update", "-y", "--noninteractive"}, tr("Could not update the apps"));
    else run(id, {"update", "-y", "--noninteractive", id}, tr("Could not update the app"));
}

void Store::open(const QString &id) { QProcess::startDetached("flatpak", {"run", id}); }

}  // namespace zuno::appcenter
