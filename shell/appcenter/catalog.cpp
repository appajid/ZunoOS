#include "catalog.hpp"

#include <QCoreApplication>
#include <QDateTime>
#include <QCryptographicHash>
#include <QDir>
#include <QJsonArray>
#include <QLinearGradient>
#include <QPainter>
#include <QPixmap>
#include <QJsonDocument>
#include <QJsonObject>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QRegularExpression>
#include <QStandardPaths>

#include <memory>
#include <QSysInfo>
#include <QFile>
#include <QFileInfo>
#include <QPointer>
#include <QProcess>
#include <QThread>
#include <QTimer>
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

// Android apps from F-Droid shown first.
const QStringList kAndroidFeatured{
    "org.wikipedia", "net.osmand.plus", "org.telegram.messenger", "eu.faircode.email", "de.danoeh.antennapod",
    "org.fossify.notes", "org.fossify.gallery", "org.fossify.calendar", "im.vector.app", "com.nextcloud.client",
    "org.schabi.newpipe", "org.mozilla.fennec_fdroid",
};

// F-Droid's categories, in ZunoOS's.
QString fdroidCategory(const QString &c) {
    static const QHash<QString, QString> map{
        {"Internet", "Network"},      {"Phone & SMS", "Network"},     {"Connectivity", "Network"},
        {"Navigation", "Network"},    {"Multimedia", "AudioVideo"},   {"Games", "Game"},
        {"Development", "Development"}, {"Science & Education", "Education"}, {"Graphics", "Graphics"},
        {"Theming", "Graphics"},      {"Writing", "Office"},          {"Reading", "Office"},
        {"Money", "Office"},          {"Time", "Office"},             {"System", "Utility"},
        {"Security", "Utility"},      {"Sports & Health", "Utility"},
    };
    return map.value(c, "Utility");
}

QString cacheDir() { return QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + "/zunoos"; }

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
    if (source != "flathub") {
        // Its own icon is not here (yet): a plain tile with its initial, coloured
        // by where it runs: blue for ZunoOS picks, slate for Windows, green for Android.
        QPixmap pm(256, 256);
        pm.fill(Qt::transparent);
        QPainter p(&pm);
        p.setRenderHint(QPainter::Antialiasing);
        QLinearGradient g(0, 0, 0, 256);
        const bool win = platform == "windows", android = platform == "android";
        g.setColorAt(0, win ? QColor(0x7c, 0x8b, 0xa1) : android ? QColor(0x3d, 0xdc, 0x84) : QColor(0x4f, 0x8c, 0xff));
        g.setColorAt(1, win ? QColor(0x45, 0x53, 0x6a) : android ? QColor(0x1f, 0x9d, 0x5a) : QColor(0x2b, 0x4f, 0xe0));
        p.setPen(Qt::NoPen);
        p.setBrush(g);
        p.drawRoundedRect(QRectF(16, 16, 224, 224), 52, 52);
        QFont f;
        f.setPixelSize(130);
        f.setWeight(QFont::DemiBold);
        p.setFont(f);
        p.setPen(Qt::white);
        p.drawText(QRect(0, 0, 256, 256), Qt::AlignCenter, name.left(1));
        p.end();
        return QIcon(pm);
    }
    const QIcon themed = QIcon::fromTheme(id);   // installed apps export their icon
    return themed.isNull() ? QIcon::fromTheme("application-x-executable") : themed;
}

QList<std::pair<QString, QString>> categories() {
    return {{"Office", QObject::tr("Productivity")}, {"Graphics", QObject::tr("Graphics & Design")},
            {"AudioVideo", QObject::tr("Music & Video")}, {"Game", QObject::tr("Games")},
            {"Network", QObject::tr("Internet")},        {"Development", QObject::tr("Developer Tools")},
            {"Education", QObject::tr("Education")},     {"Utility", QObject::tr("Utilities")}};
}

Store::Store(QObject *parent) : QObject(parent), net(new QNetworkAccessManager(this)) {
    loadExtras();
    loadWindows();
}

const AppInfo *Store::find(const QString &id) const {
    auto it = index.constFind(id);
    return it == index.constEnd() ? nullptr : &catalog[*it];
}

QList<const AppInfo *> Store::search(const QString &text, const QString &category, const QString &platform) const {
    const QString q = text.trimmed();
    QList<std::pair<int, const AppInfo *>> hits;
    for (const AppInfo &a : catalog) {
        if (!platform.isEmpty() && a.platform != platform) continue;
        if (!category.isEmpty() && !a.categories.contains(category)) continue;
        int rank = 3;
        if (q.isEmpty()) rank = 0;
        else if (a.name.startsWith(q, Qt::CaseInsensitive)) rank = 0;
        else if (a.name.contains(q, Qt::CaseInsensitive)) rank = 1;
        else if (a.summary.contains(q, Qt::CaseInsensitive) || a.id.contains(q, Qt::CaseInsensitive) ||
                 a.developer.contains(q, Qt::CaseInsensitive)) rank = 2;
        // When the same app exists for several systems, the Linux one comes first.
        if (rank < 3) hits << std::pair{rank * 3 + (a.platform == "linux" ? 0 : a.platform == "windows" ? 1 : 2), &a};
    }
    std::stable_sort(hits.begin(), hits.end(), [](auto &a, auto &b) { return a.first < b.first; });
    QList<const AppInfo *> out;
    for (auto &[r, a] : hits) out << a;
    return out;
}

QList<const AppInfo *> Store::featured(const QString &platform) const {
    QList<const AppInfo *> onLinux, onWindows, onAndroid;
    for (const AppInfo &e : extras)
        if (const AppInfo *a = find(e.id)) onLinux << a;
    for (const QString &id : kFeatured)
        if (const AppInfo *a = find(id)) onLinux << a;
    for (const AppInfo &w : windowsApps)
        if (const AppInfo *a = find(w.id)) onWindows << a;
    for (const QString &pkg : kAndroidFeatured)
        if (const AppInfo *a = find("android:" + pkg)) onAndroid << a;
    if (platform == "linux") return onLinux;
    if (platform == "windows") return onWindows;
    if (platform == "android") return onAndroid;
    // Discover: mostly Linux apps, with the best of Windows and Android.
    QList<const AppInfo *> out = onLinux.mid(0, 9);
    out += onWindows.mid(0, 4);
    out += onAndroid.mid(0, 5);
    return out;
}

int Store::count(const QString &platform) const {
    int n = 0;
    for (const AppInfo &a : catalog) n += a.platform == platform;
    return n;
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
            self->mergeExtras();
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
    for (const AppInfo &e : extras) {
        QFile v(extraDir(e.id) + "/version");
        if (!QFileInfo::exists(extraDir(e.id) + "/app/AppRun") || !v.open(QIODevice::ReadOnly)) continue;
        installedIds << e.id;
        installedList << Installed{e.id, e.name, QString::fromUtf8(v.readAll()).trimmed(), {}};
    }
    // Android apps: the Launchpad entries Waydroid made for apps the person installed.
    static const QRegularExpression androidApp("^waydroid\\.(.+)\\.desktop$");
    static const QRegularExpression androidSystem("^(com\\.android\\.|org\\.lineageos\\.|com\\.google\\.android\\.|org\\.chromium\\.webview)");
    const QString appsDir = QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation);
    for (const QString &f : QDir(appsDir).entryList({"waydroid.*.desktop"}, QDir::Files)) {
        const QString pkg = androidApp.match(f).captured(1);
        if (pkg.isEmpty() || androidSystem.match(pkg).hasMatch()) continue;
        QString name = pkg;
        if (QFile d(appsDir + "/" + f); d.open(QIODevice::ReadOnly))
            for (const QString &l : QString::fromUtf8(d.readAll()).split('\n'))
                if (l.startsWith("Name=")) name = l.mid(5);
        installedIds << "android:" + pkg;
        installedList << Installed{"android:" + pkg, name, tr("Android app"), {}};
    }

    // Windows apps installed with zuno-windows, each in its own space.
    const QString win = QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/zunoos/windows";
    for (const QString &d : QDir(win).entryList(QDir::Dirs | QDir::NoDotAndDotDot)) {
        QFile f(win + "/" + d + "/app.json");
        if (d.startsWith('_') || !f.open(QIODevice::ReadOnly)) continue;
        const QJsonObject o = QJsonDocument::fromJson(f.readAll()).object();
        if (o["shortcuts"].toArray().isEmpty()) continue;
        installedIds << "windows:" + d;
        // Installed from the App Center's Windows list: that entry shows Open.
        if (const QString src = o["source"].toString(); !src.isEmpty()) {
            installedIds << "winget:" + src;
            wingetSlug[src] = d;
        }
        installedList << Installed{"windows:" + d, o["name"].toString(d), tr("Windows app"), {}};
    }
    std::sort(installedList.begin(), installedList.end(), [](const Installed &a, const Installed &b) {
        return QString::localeAwareCompare(a.name, b.name) < 0;
    });
}

void Store::readUpdates() {
    // Asking Flathub takes a few seconds, so this runs in the background.
    if (!flathub) {
        flatpakUpdates.clear();
        rebuildUpdates();
        return;
    }
    auto *p = new QProcess(this);
    connect(p, &QProcess::finished, this, [this, p](int code) {
        p->deleteLater();
        if (code != 0) return;
        flatpakUpdates.clear();
        for (const QString &line : QString::fromUtf8(p->readAllStandardOutput()).split('\n', Qt::SkipEmptyParts)) {
            const QStringList f = line.split('\t');
            if (!f.value(0).isEmpty() && installedIds.contains(f[0])) flatpakUpdates << Update{f[0], f.value(1, f[0]), f.value(2)};
        }
        rebuildUpdates();
        emit changed();
    });
    p->start("flatpak", {"remote-ls", "--updates", "--app", "--columns=application,name,version"});
}

void Store::load() {
    readRemotes();
    readInstalled();
    mergeExtras();
    emit changed();
    checkExtraUpdates();
    loadAndroid();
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

// A new percentage: the first one redraws the page (the button changes from
// "Installing…"); later ones only change the number, so nothing flickers.
void Store::setProgress(const QString &id, int pct) {
    const bool first = !downloads.contains(id);
    downloads[id] = pct;
    if (first) emit changed();
    else emit progressChanged(id, pct);
}

void Store::run(const QString &id, const QStringList &args, const QString &what) {
    if (busy.contains(id)) return;
    busy << id;
    emit changed();
    auto *p = new QProcess(this);
    p->setProcessChannelMode(QProcess::MergedChannels);
    // Installs and updates can download a lot the first time (an app's runtime
    // is often a few hundred MB). flatpak shows its progress only to a terminal,
    // so it runs under script(1), which gives it one; the percentages are read
    // from that and shown on the app's button.
    auto buf = std::make_shared<QString>();
    const bool withProgress = (args.value(0) == "install" || args.value(0) == "update") &&
                              !QStandardPaths::findExecutable("script").isEmpty();
    if (withProgress)
        connect(p, &QProcess::readyRead, this, [this, p, id, buf] {
            const QString chunk = QString::fromUtf8(p->readAll());
            *buf += chunk;
            // Before it starts, flatpak lists what it will download:
            //  2. [ ] org.gnome.Platform   47   i   flathub   < 380.5 MB
            if (!sizes.contains(id) && buf->contains("flathub")) {
                static const QRegularExpression row(R"(^\s*\d+\.\s.*<\s*([\d.,]+)\s*(bytes|kB|MB|GB))",
                                                    QRegularExpression::MultilineOption);
                double total = 0;
                auto rows = row.globalMatch(QString(*buf).remove('\r'));
                while (rows.hasNext()) {
                    const auto m = rows.next();
                    const double v = QString(m.captured(1)).remove(',').toDouble();
                    const QString u = m.captured(2);
                    total += v * (u == "GB" ? 1e9 : u == "MB" ? 1e6 : u == "kB" ? 1e3 : 1);
                }
                if (total > 0)
                    sizes[id] = total >= 1e9 ? QString::number(total / 1e9, 'f', 1) + " GB"
                                             : QString::number(qMax(1.0, total / 1e6), 'f', 0) + " MB";
            }
            // "Installing 2/3… ████▌     45%  1.2 MB/s  00:20"
            static const QRegularExpression step(R"((\d+)/(\d+)…[^\r\n%]*?(\d{1,3})%)");
            int pct = -1;
            auto it = step.globalMatch(chunk);
            while (it.hasNext()) {
                const auto m = it.next();
                const int k = m.captured(1).toInt(), n = qMax(1, m.captured(2).toInt()), p100 = qMin(100, m.captured(3).toInt());
                pct = qBound(0, ((k - 1) * 100 + p100) / n, 99);
            }
            if (pct >= 0 && pct != downloads.value(id, -1)) {
                setProgress(id, pct);
            }
        });
    connect(p, &QProcess::finished, this, [this, p, id, what, buf](int code, QProcess::ExitStatus st) {
        p->deleteLater();
        busy.remove(id);
        downloads.remove(id);
        sizes.remove(id);
        QString text = *buf + QString::fromUtf8(p->readAll());
        text.remove(QRegularExpression("\\x1b\\[[0-9;?]*[A-Za-z]"));   // terminal colours and cursor moves
        const QString out = text;
        if (st != QProcess::NormalExit || code != 0) {
            // flatpak ends its complaint with the reason; show that line.
            QString why;
            for (const QString &l : out.split('\n', Qt::SkipEmptyParts))
                if (l.contains("error", Qt::CaseInsensitive)) why = l.section(':', 1).trimmed();
            readRemotes();
            readInstalled();
            emit changed();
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
    if (withProgress) {
        QStringList quoted;
        for (const QString &a : args) quoted << "'" + QString(a).replace("'", "'\\''") + "'";
        // -q: no "Script started" lines; -e: flatpak's exit code; output to the terminal only.
        p->start("script", {"-qefc", "flatpak " + quoted.join(' '), "/dev/null"});
    } else {
        p->start("flatpak", args);
    }
}

void Store::install(const QString &id) {
    const AppInfo *a = find(id);
    if (a && !a->unavailable.isEmpty()) {
        emit failed(tr("Could not install %1").arg(a->name), a->unavailable);
        return;
    }
    if (a && a->source == "winget") {
        installWindows(*a);
        return;
    }
    if (a && a->source == "fdroid") {
        installAndroid(*a);
        return;
    }
    if (a && a->source == "zunoos") {
        installExtra(id);
        return;
    }
    run(id, {"install", "-y", "--noninteractive", "flathub", id}, tr("Could not install %1").arg(a ? a->name : id));
}

void Store::remove(const QString &id) {
    if (id.startsWith("winget:")) {
        if (const QString slug = wingetSlug.value(id.mid(7)); !slug.isEmpty()) {
            QProcess::execute("zuno-windows", {"--remove", slug});
            readInstalled();
            emit changed();
        }
        return;
    }
    if (id.startsWith("android:")) {
        QProcess::execute("waydroid", {"app", "remove", id.mid(8)});
        QFile::remove(QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation) + "/waydroid." + id.mid(8) + ".desktop");
        readInstalled();
        emit changed();
        return;
    }
    if (id.startsWith("windows:")) {
        QProcess::execute("zuno-windows", {"--remove", id.mid(8)});
        readInstalled();
        emit changed();
        return;
    }
    if (const AppInfo *a = find(id); a && a->source == "zunoos") {
        // Only this person's copy: the app folder and its menu entry.
        QDir(extraDir(id)).removeRecursively();
        QFile::remove(QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation) + "/zunoos-" + id + ".desktop");
        latest.remove(id);
        readInstalled();
        rebuildUpdates();
        emit changed();
        return;
    }
    run(id, {"uninstall", "-y", "--noninteractive", id}, tr("Could not remove the app"));
}

void Store::update(const QString &id) {
    if (const AppInfo *a = find(id); a && a->source == "zunoos") {
        installExtra(id);   // a fresh copy replaces the old one
        return;
    }
    if (id.isEmpty())
        for (const Update &u : updateList)
            if (const AppInfo *a = find(u.id); a && a->source == "zunoos") installExtra(u.id);
    if (id.isEmpty()) run("*", {"update", "-y", "--noninteractive"}, tr("Could not update the apps"));
    else run(id, {"update", "-y", "--noninteractive", id}, tr("Could not update the app"));
}

void Store::open(const QString &id) {
    if (id.startsWith("winget:")) {
        QProcess::startDetached("zuno-windows", {"--run", wingetSlug.value(id.mid(7))});
        return;
    }
    if (id.startsWith("android:")) {
        QProcess::startDetached("waydroid", {"app", "launch", id.mid(8)});
        return;
    }
    if (id.startsWith("windows:")) {
        QProcess::startDetached("zuno-windows", {"--run", id.mid(8)});
        return;
    }
    if (const AppInfo *a = find(id); a && a->source == "zunoos") {
        QProcess::startDetached(extraDir(id) + "/app/AppRun", {});
        return;
    }
    QProcess::startDetached("flatpak", {"run", id});
}

// ------------------------------------------------------------ ZunoOS extras

QString Store::extraDir(const QString &id) const {
    return QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/zunoos/apps/" + id;
}

void Store::loadExtras() {
    QFile f(qEnvironmentVariable("ZUNO_APPCENTER_EXTRAS", "/usr/share/zunoos/appcenter/extras.json"));
    if (!f.open(QIODevice::ReadOnly)) return;
    const QString arch = QSysInfo::currentCpuArchitecture();   // x86_64, arm64
    for (const QJsonValue &v : QJsonDocument::fromJson(f.readAll()).array()) {
        const QJsonObject o = v.toObject();
        AppInfo a;
        a.source = "zunoos";
        a.id = o["id"].toString();
        a.name = o["name"].toString();
        a.summary = o["summary"].toString();
        a.developer = o["developer"].toString();
        a.license = o["license"].toString();
        a.homepage = o["homepage"].toString();
        a.github = o["github"].toString();
        a.asset = o["asset"].toString();
        for (const QJsonValue &c : o["categories"].toArray()) a.categories << c.toString();
        for (const QJsonValue &d : o["description"].toArray()) a.description << d.toString();
        QStringList arches;
        for (const QJsonValue &x : o["arches"].toArray()) arches << x.toString();
        if (!arches.isEmpty() && !arches.contains(arch))
            a.unavailable = tr("%1 is not yet made for %2 computers. You can install it here as soon as it is.")
                                .arg(a.name, arch == "arm64" ? tr("ARM") : arch);
        if (!a.id.isEmpty() && !a.name.isEmpty()) extras << a;
    }
}

// Extras go into the same list as Flathub's apps, so search and categories find them.
void Store::mergeExtras() {
    catalog.erase(std::remove_if(catalog.begin(), catalog.end(), [](const AppInfo &a) { return a.source != "flathub"; }),
                  catalog.end());
    catalog += windowsApps;
    for (AppInfo a : androidApps) {
        const QString icon = cacheDir() + "/fdroid/icons/" + a.id.mid(8) + ".png";
        if (QFileInfo::exists(icon)) a.iconPath = icon;
        catalog << a;
    }
    for (AppInfo e : extras) {
        // Once installed, the app's own icon is known.
        for (const QString &n : {".DirIcon", "icon.png"}) {
            const QFileInfo i(extraDir(e.id) + "/app/" + n);
            if (i.exists()) e.iconPath = i.canonicalFilePath();
        }
        catalog << e;
    }
    std::sort(catalog.begin(), catalog.end(), [](const AppInfo &a, const AppInfo &b) {
        return QString::localeAwareCompare(a.name, b.name) < 0;
    });
    index.clear();
    for (int i = 0; i < catalog.size(); ++i) index[catalog[i].id] = i;
}

void Store::rebuildUpdates() {
    updateList = flatpakUpdates;
    for (const Installed &i : installedList) {
        const QString newest = latest.value(i.id);
        if (!newest.isEmpty() && newest != i.version) updateList << Update{i.id, i.name, newest};
    }
}

namespace {
QNetworkRequest githubRequest(const QUrl &url) {
    QNetworkRequest r(url);
    r.setRawHeader("Accept", "application/vnd.github+json");
    r.setRawHeader("User-Agent", "ZunoOS-AppCenter");
    return r;
}
}  // namespace

// Ask GitHub for the newest release of each installed extra.
void Store::checkExtraUpdates() {
    for (const AppInfo &e : extras) {
        if (!installedIds.contains(e.id) || e.github.isEmpty()) continue;
        QNetworkReply *r = net->get(githubRequest(QUrl(qEnvironmentVariable("ZUNO_GITHUB_API", "https://api.github.com") + "/repos/" + e.github + "/releases/latest")));
        const QString id = e.id, pattern = e.asset;
        connect(r, &QNetworkReply::finished, this, [this, r, id, pattern] {
            r->deleteLater();
            if (r->error() != QNetworkReply::NoError) return;
            const QRegularExpression re(pattern);
            for (const QJsonValue &a : QJsonDocument::fromJson(r->readAll()).object()["assets"].toArray()) {
                const auto m = re.match(a.toObject()["name"].toString());
                if (m.hasMatch()) latest[id] = m.captured(1);
            }
            rebuildUpdates();
            emit changed();
        });
    }
}

// Download the newest release file, check it, unpack it in the home folder and
// add it to the app menus. No password is needed: nothing outside the home
// folder changes.
void Store::installExtra(const QString &id) {
    const AppInfo *a = find(id);
    if (!a || busy.contains(id)) return;
    if (!a->unavailable.isEmpty()) {
        emit failed(tr("Could not install %1").arg(a->name), a->unavailable);
        return;
    }
    busy << id;
    downloads[id] = 0;
    emit changed();
    const QString name = a->name, pattern = a->asset;
    auto fail = [this, id, name](const QString &why) {
        busy.remove(id);
        downloads.remove(id);
        emit changed();   // first, so the button is right while the message shows
        emit failed(tr("Could not install %1").arg(name), why);
    };
    QNetworkReply *r = net->get(githubRequest(QUrl(qEnvironmentVariable("ZUNO_GITHUB_API", "https://api.github.com") + "/repos/" + a->github + "/releases/latest")));
    connect(r, &QNetworkReply::finished, this, [this, r, id, pattern, fail] {
        r->deleteLater();
        if (r->error() != QNetworkReply::NoError) {
            fail(tr("Could not reach GitHub. Check the internet connection and try again."));
            return;
        }
        QString url, digest, version;
        qint64 size = 0;
        const QRegularExpression re(pattern);
        for (const QJsonValue &v : QJsonDocument::fromJson(r->readAll()).object()["assets"].toArray()) {
            const QJsonObject o = v.toObject();
            const auto m = re.match(o["name"].toString());
            if (!m.hasMatch()) continue;
            url = o["browser_download_url"].toString();
            digest = o["digest"].toString();   // "sha256:…", when GitHub has one
            size = o["size"].toInteger();
            version = m.captured(1);
        }
        if (url.isEmpty()) {
            fail(tr("The newest release has no file for Linux."));
            return;
        }
        const QString dir = extraDir(id);
        QDir().mkpath(dir);
        auto *file = new QFile(dir + "/download.part", this);
        if (!file->open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            delete file;
            fail(tr("There is no room in your home folder."));
            return;
        }
        QNetworkReply *d = net->get(QNetworkRequest(QUrl(url)));
        connect(d, &QNetworkReply::readyRead, this, [d, file] { file->write(d->readAll()); });
        connect(d, &QNetworkReply::downloadProgress, this, [this, id, size](qint64 got, qint64 total) {
            if (total <= 0) total = size;
            if (total > 0) {
                const int pct = int(got * 100 / total);
                if (pct != downloads.value(id)) {
                    setProgress(id, pct);
                }
            }
        });
        connect(d, &QNetworkReply::finished, this, [this, d, file, id, digest, version, fail] {
            d->deleteLater();
            file->write(d->readAll());
            file->close();
            const QString path = file->fileName();
            file->deleteLater();
            if (d->error() != QNetworkReply::NoError) {
                QFile::remove(path);
                fail(tr("The download stopped. Try again."));
                return;
            }
            // The file must be exactly the one GitHub lists for this release.
            if (digest.startsWith("sha256:")) {
                QFile f(path);
                QCryptographicHash h(QCryptographicHash::Sha256);
                if (!f.open(QIODevice::ReadOnly) || !h.addData(&f) || h.result().toHex() != digest.mid(7).toLatin1()) {
                    QFile::remove(path);
                    fail(tr("The downloaded file was damaged, so it was not used. Try again."));
                    return;
                }
            }
            unpackExtra(id, path, version);
        });
    });
}

void Store::unpackExtra(const QString &id, const QString &file, const QString &version) {
    downloads[id] = 100;
    emit changed();
    const QString dir = extraDir(id);
    QFile::setPermissions(file, QFile::ReadOwner | QFile::WriteOwner | QFile::ExeOwner);
    QDir(dir + "/squashfs-root").removeRecursively();
    // An AppImage can unpack itself; no FUSE is needed for that.
    auto *p = new QProcess(this);
    p->setWorkingDirectory(dir);
    connect(p, &QProcess::finished, this, [this, p, id, file, version, dir](int code) {
        p->deleteLater();
        QFile::remove(file);
        const AppInfo *a = find(id);
        const QString name = a ? a->name : id;
        if (code != 0 || !QFileInfo::exists(dir + "/squashfs-root/AppRun")) {
            QDir(dir + "/squashfs-root").removeRecursively();
            busy.remove(id);
            downloads.remove(id);
            emit changed();
            emit failed(tr("Could not install %1").arg(name), tr("The app could not be unpacked."));
            return;
        }
        QDir(dir + "/app").removeRecursively();
        QDir().rename(dir + "/squashfs-root", dir + "/app");
        if (QFile v(dir + "/version"); v.open(QIODevice::WriteOnly | QIODevice::Truncate)) v.write(version.toUtf8() + "\n");

        // A menu entry, so Launchpad, Spotlight and the Dock show it.
        QString mime, icon;
        for (const QString &n : QDir(dir + "/app").entryList({"*.desktop"}, QDir::Files)) {
            QFile f(dir + "/app/" + n);
            if (!f.open(QIODevice::ReadOnly)) continue;
            for (const QString &l : QString::fromUtf8(f.readAll()).split('\n')) {
                if (l.startsWith("MimeType=") && mime.isEmpty()) mime = l.mid(9);
            }
            break;
        }
        for (const QString &n : {".DirIcon", "icon.png"}) {
            const QFileInfo i(dir + "/app/" + n);
            if (i.exists() && icon.isEmpty()) icon = i.canonicalFilePath();
        }
        const QString apps = QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation);
        QDir().mkpath(apps);
        if (QFile d(apps + "/zunoos-" + id + ".desktop"); d.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            QString e = "[Desktop Entry]\nType=Application\nName=" + name + "\n";
            if (a) e += "Comment=" + a->summary + "\nCategories=" + a->categories.join(';') + ";\n";
            e += "Exec=\"" + dir + "/app/AppRun\" %U\n";
            if (!icon.isEmpty()) e += "Icon=" + icon + "\n";
            if (!mime.isEmpty()) e += "MimeType=" + mime + "\n";
            e += "X-ZunoOS-Source=" + (a ? a->github : QString()) + "\n";
            d.write(e.toUtf8());
        }
        busy.remove(id);
        downloads.remove(id);
        latest.remove(id);
        readInstalled();
        mergeExtras();
        rebuildUpdates();
        emit changed();
    });
    p->start(file, {"--appimage-extract"});
}

}  // namespace zuno::appcenter

// ------------------------------------------------------------ Windows apps

namespace zuno::appcenter {

// A short list of Windows programs that work with Wine, in
// /usr/share/zunoos/appcenter/windows.json. Their installers come from the
// download addresses in Microsoft's open winget catalogue, which also lists
// each file's SHA-256.
void Store::loadWindows() {
    QFile f(qEnvironmentVariable("ZUNO_APPCENTER_WINDOWS", "/usr/share/zunoos/appcenter/windows.json"));
    if (!f.open(QIODevice::ReadOnly)) return;
    const bool wine = !QStandardPaths::findExecutable("wine").isEmpty() || QSysInfo::currentCpuArchitecture() == "x86_64";
    for (const QJsonValue &v : QJsonDocument::fromJson(f.readAll()).array()) {
        const QJsonObject o = v.toObject();
        AppInfo a;
        a.source = "winget";
        a.platform = "windows";
        a.winget = o["winget"].toString();
        a.id = "winget:" + a.winget;
        a.name = o["name"].toString();
        a.summary = o["summary"].toString();
        a.developer = o["developer"].toString();
        a.license = o["license"].toString();
        a.homepage = o["homepage"].toString();
        for (const QJsonValue &c : o["categories"].toArray()) a.categories << c.toString();
        for (const QJsonValue &d : o["description"].toArray()) a.description << d.toString();
        if (!wine) a.unavailable = tr("Windows support is missing from this computer.");
        if (!a.winget.isEmpty() && !a.name.isEmpty()) windowsApps << a;
    }
}

namespace {
QNetworkRequest webRequest(const QUrl &url) {
    QNetworkRequest r(url);
    r.setRawHeader("User-Agent", "ZunoOS-AppCenter");
    r.setRawHeader("Accept", "application/vnd.github+json");
    return r;
}

// "1.10.2" > "1.9" > "1.9-beta": compare numbers part by part.
bool newerVersion(const QString &a, const QString &b) {
    const QStringList x = a.split(QRegularExpression("[.-]")), y = b.split(QRegularExpression("[.-]"));
    for (int i = 0; i < qMax(x.size(), y.size()); ++i) {
        bool ox = false, oy = false;
        const int nx = x.value(i).toInt(&ox), ny = y.value(i).toInt(&oy);
        if (ox && oy && nx != ny) return nx > ny;
        if (ox != oy) return ox;   // a number beats text such as "beta"
        if (!ox && x.value(i) != y.value(i)) return x.value(i) > y.value(i);
    }
    return false;
}
}  // namespace

// Download a file, check it against its SHA-256, then hand it on.
void Store::download(const QString &id, const QString &name, const QString &url, const QString &sha256,
                     const QString &path, std::function<void(const QString &)> then) {
    QDir().mkpath(QFileInfo(path).path());
    auto *file = new QFile(path + ".part", this);
    if (!file->open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        delete file;
        busy.remove(id);
        emit changed();
        emit failed(tr("Could not install %1").arg(name), tr("There is no room in your home folder."));
        return;
    }
    QNetworkReply *d = net->get(webRequest(QUrl(url)));
    connect(d, &QNetworkReply::readyRead, this, [d, file] { file->write(d->readAll()); });
    connect(d, &QNetworkReply::downloadProgress, this, [this, id](qint64 got, qint64 total) {
        if (total > 0 && int(got * 100 / total) != downloads.value(id)) {
            setProgress(id, int(got * 100 / total));
        }
    });
    connect(d, &QNetworkReply::finished, this, [this, d, file, id, name, sha256, path, then] {
        d->deleteLater();
        file->write(d->readAll());
        file->close();
        file->deleteLater();
        downloads.remove(id);
        busy.remove(id);
        auto fail = [this, file, name](const QString &why) {
            QFile::remove(file->fileName());
            emit changed();
            emit failed(tr("Could not install %1").arg(name), why);
        };
        if (d->error() != QNetworkReply::NoError) return fail(tr("The download stopped. Check the internet connection and try again."));
        QFile f(file->fileName());
        QCryptographicHash h(QCryptographicHash::Sha256);
        if (!f.open(QIODevice::ReadOnly) || !h.addData(&f) ||
            QString::fromLatin1(h.result().toHex()).compare(sha256, Qt::CaseInsensitive) != 0)
            return fail(tr("The downloaded file was damaged, so it was not used. Try again."));
        f.close();
        QFile::remove(path);
        QFile::rename(file->fileName(), path);
        emit changed();
        then(path);
    });
}

void Store::installWindows(const AppInfo &a) {
    if (busy.contains(a.id)) return;
    busy << a.id;
    downloads[a.id] = 0;
    emit changed();
    const QString id = a.id, name = a.name, pkg = a.winget;
    auto fail = [this, id, name](const QString &why) {
        busy.remove(id);
        downloads.remove(id);
        emit changed();
        emit failed(tr("Could not install %1").arg(name), why);
    };
    // manifests/7/7zip/7zip/<version>/7zip.7zip.installer.yaml
    const QString dir = "manifests/" + pkg.left(1).toLower() + "/" + QString(pkg).replace('.', '/');
    const QString api = qEnvironmentVariable("ZUNO_GITHUB_API", "https://api.github.com");
    QNetworkReply *r = net->get(webRequest(QUrl(api + "/repos/microsoft/winget-pkgs/contents/" + dir)));
    connect(r, &QNetworkReply::finished, this, [this, r, id, name, pkg, dir, fail] {
        r->deleteLater();
        if (r->error() != QNetworkReply::NoError) return fail(tr("Could not reach the Windows app catalogue. Check the internet connection."));
        QString newest;
        for (const QJsonValue &v : QJsonDocument::fromJson(r->readAll()).array()) {
            const QJsonObject o = v.toObject();
            const QString n = o["name"].toString();
            if (o["type"].toString() == "dir" && !n.isEmpty() && n[0].isDigit() && (newest.isEmpty() || newerVersion(n, newest))) newest = n;
        }
        if (newest.isEmpty()) return fail(tr("This app is no longer in the Windows app catalogue."));
        const QString raw = qEnvironmentVariable("ZUNO_GITHUB_RAW", "https://raw.githubusercontent.com");
        QNetworkReply *m = net->get(webRequest(QUrl(raw + "/microsoft/winget-pkgs/master/" + dir + "/" + newest + "/" + pkg + ".installer.yaml")));
        connect(m, &QNetworkReply::finished, this, [this, m, id, name, newest, fail] {
            m->deleteLater();
            if (m->error() != QNetworkReply::NoError) return fail(tr("Could not read the app's details from the catalogue."));
            // The installer list in the manifest: one "- Architecture:" block each.
            struct Inst { QString arch, url, sha, type; };
            QList<Inst> list;
            QString topType;
            for (QString l : QString::fromUtf8(m->readAll()).split('\n')) {
                l = l.trimmed();
                const bool start = l.startsWith("- ");
                if (start) {
                    l = l.mid(2).trimmed();
                    if (l.startsWith("Architecture:") || l.startsWith("InstallerLocale:") || l.startsWith("Platform:")) list << Inst{};
                }
                const QString key = l.section(':', 0, 0).trimmed(), val = l.section(':', 1).trimmed().remove('"').remove('\'');
                if (key == "InstallerType" && list.isEmpty()) topType = val;
                if (list.isEmpty()) continue;
                if (key == "Architecture") list.last().arch = val;
                else if (key == "InstallerUrl") list.last().url = val;
                else if (key == "InstallerSha256") list.last().sha = val;
                else if (key == "InstallerType") list.last().type = val;
            }
            // Native ARM64 Windows programs run directly on ARM; otherwise x64, then x86.
            const QStringList order = QSysInfo::currentCpuArchitecture() == "arm64" ? QStringList{"arm64", "x64", "x86"}
                                                                                     : QStringList{"x64", "x86"};
            static const QStringList usable{"exe", "nullsoft", "inno", "msi", "wix", "burn"};
            const Inst *pick = nullptr;
            for (const QString &arch : order) {
                for (const Inst &i : list) {
                    const QString type = i.type.isEmpty() ? topType : i.type;
                    if (i.arch == arch && !i.url.isEmpty() && !i.sha.isEmpty() && usable.contains(type)) {
                        pick = &i;
                        break;
                    }
                }
                if (pick) break;
            }
            if (!pick) return fail(tr("The catalogue has no installer for this app that ZunoOS can use."));
            QString file = QUrl(pick->url).fileName();
            if (file.isEmpty() || !file.contains('.')) file = QString(name).remove(' ') + (pick->type.contains("msi") || pick->type == "wix" ? ".msi" : ".exe");
            const QString path = cacheDir() + "/windows-installers/" + file;
            const QString source = id.mid(7);
            download(id, name, pick->url, pick->sha, path, [name, source](const QString &p) {
                // The Windows App sheet takes over: Install, the installer's own window, Launchpad.
                QProcess::startDetached("zuno-windows", {p, "--name", name, "--source", source});
            });
        });
    });
}

// ------------------------------------------------------------ Android apps

namespace {
QString localized(const QJsonValue &v) {
    if (v.isString()) return v.toString();
    const QJsonObject o = v.toObject();
    for (const char *k : {"en-US", "en", "en-GB"})
        if (o.contains(k)) return o[k].toString();
    return o.isEmpty() ? QString() : o.begin().value().toString();
}

// F-Droid's index: every app, with the newest APK that runs on this computer.
QList<AppInfo> parseFdroid(const QString &path) {
    QFile f(path);
    if (!f.open(QIODevice::ReadOnly)) return {};
    const QJsonObject packages = QJsonDocument::fromJson(f.readAll()).object()["packages"].toObject();
    const QString repo = qEnvironmentVariable("ZUNO_FDROID_REPO", "https://f-droid.org/repo");
    const QString abi = QSysInfo::currentCpuArchitecture() == "arm64" ? "arm64-v8a" : "x86_64";
    QList<AppInfo> out;
    for (auto it = packages.begin(); it != packages.end(); ++it) {
        const QJsonObject meta = it.value().toObject()["metadata"].toObject();
        const QJsonObject versions = it.value().toObject()["versions"].toObject();
        qint64 best = -1;
        AppInfo a;
        for (const QJsonValue &v : versions) {
            const QJsonObject o = v.toObject(), man = o["manifest"].toObject();
            const QJsonArray native = man["nativecode"].toArray();
            bool fits = native.isEmpty();
            for (const QJsonValue &n : native) fits = fits || n.toString() == abi;
            const qint64 code = man["versionCode"].toInteger();
            if (!fits || code <= best) continue;
            best = code;
            a.apkUrl = repo + o["file"].toObject()["name"].toString();
            a.apkSha = o["file"].toObject()["sha256"].toString();
            a.version = man["versionName"].toString();
        }
        if (best < 0) continue;   // nothing for this kind of computer
        a.source = "fdroid";
        a.platform = "android";
        a.id = "android:" + it.key();
        a.name = localized(meta["name"]);
        a.summary = localized(meta["summary"]).simplified();
        a.developer = meta["authorName"].toString();
        a.license = meta["license"].toString();
        a.homepage = meta["webSite"].toString();
        const QString desc = localized(meta["description"]);
        for (QString p : desc.split(QRegularExpression("\n\\s*\n"), Qt::SkipEmptyParts)) {
            p.remove(QRegularExpression("<[^>]+>"));   // F-Droid descriptions may hold a little HTML
            if (!p.simplified().isEmpty()) a.description << p.simplified();
            if (a.description.size() >= 6) break;
        }
        for (const QJsonValue &c : meta["categories"].toArray()) {
            const QString mapped = fdroidCategory(c.toString());
            if (!a.categories.contains(mapped)) a.categories << mapped;
        }
        const QJsonObject icon = meta["icon"].toObject();
        const QJsonObject iconEn = icon.contains("en-US") ? icon.value("en-US").toObject()
                                 : icon.isEmpty()         ? QJsonObject()
                                                          : icon.constBegin().value().toObject();
        if (!iconEn["name"].toString().isEmpty()) a.iconUrl = repo + iconEn["name"].toString();
        if (!a.name.isEmpty()) out << a;
    }
    return out;
}
}  // namespace

void Store::loadAndroid() {
    if (QStandardPaths::findExecutable("waydroid").isEmpty()) return;   // no Android support here
    const QString index = cacheDir() + "/fdroid/index-v2.json";
    const QFileInfo fi(index);
    if (fi.exists()) {
        QPointer<Store> self(this);
        QThread *t = QThread::create([self, index] {
            QList<AppInfo> list = parseFdroid(index);
            QMetaObject::invokeMethod(QCoreApplication::instance(), [self, list = std::move(list)]() mutable {
                if (!self) return;
                self->androidApps = std::move(list);
                self->mergeExtras();
                emit self->changed();
            });
        });
        connect(t, &QThread::finished, t, &QObject::deleteLater);
        t->start();
    }
    if (!fi.exists() || fi.lastModified().secsTo(QDateTime::currentDateTime()) > 24 * 3600) refreshAndroid();
}

// Download F-Droid's list of apps (about 30 MB), at most once a day.
void Store::refreshAndroid() {
    if (busy.contains("fdroid")) return;
    busy << "fdroid";
    emit changed();
    const QString index = cacheDir() + "/fdroid/index-v2.json";
    QDir().mkpath(QFileInfo(index).path());
    auto *file = new QFile(index + ".part", this);
    if (!file->open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        delete file;
        busy.remove("fdroid");
        return;
    }
    QNetworkReply *r = net->get(webRequest(QUrl(qEnvironmentVariable("ZUNO_FDROID_INDEX", "https://f-droid.org/repo/index-v2.json"))));
    connect(r, &QNetworkReply::readyRead, this, [r, file] { file->write(r->readAll()); });
    connect(r, &QNetworkReply::finished, this, [this, r, file, index] {
        r->deleteLater();
        file->write(r->readAll());
        file->close();
        file->deleteLater();
        busy.remove("fdroid");
        if (r->error() != QNetworkReply::NoError) {
            QFile::remove(file->fileName());
            emit changed();
            return;
        }
        QFile::remove(index);
        QFile::rename(file->fileName(), index);
        loadAndroid();
    });
}

void Store::wantIcon(const QString &id) {
    const AppInfo *a = find(id);
    if (!a || a->iconUrl.isEmpty() || pendingIcons.contains(id)) return;
    const QString path = cacheDir() + "/fdroid/icons/" + id.mid(8) + ".png";
    if (QFileInfo::exists(path)) return;
    pendingIcons << id;
    QDir().mkpath(QFileInfo(path).path());
    QNetworkReply *r = net->get(webRequest(QUrl(a->iconUrl)));
    connect(r, &QNetworkReply::finished, this, [this, r, id, path] {
        r->deleteLater();
        if (r->error() != QNetworkReply::NoError) return;
        if (QFile f(path); f.open(QIODevice::WriteOnly)) f.write(r->readAll());
        if (auto it = index.constFind(id); it != index.constEnd()) catalog[*it].iconPath = path;
        // Many icons arrive together; show them in one go.
        if (!iconTimer) {
            iconTimer = new QTimer(this);
            iconTimer->setSingleShot(true);
            iconTimer->setInterval(400);
            connect(iconTimer, &QTimer::timeout, this, &Store::changed);
        }
        iconTimer->start();
    });
}

void Store::installAndroid(const AppInfo &a) {
    if (busy.contains(a.id) || a.apkUrl.isEmpty()) return;
    busy << a.id;
    downloads[a.id] = 0;
    emit changed();
    const QString path = cacheDir() + "/apks/" + a.id.mid(8) + ".apk";
    download(a.id, a.name, a.apkUrl, a.apkSha, path, [](const QString &p) {
        // The Android App sheet takes over: Android support if needed, then installing.
        QProcess::startDetached("zuno-android", {p});
    });
}

}  // namespace zuno::appcenter
