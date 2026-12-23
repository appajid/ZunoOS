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
#include <QSysInfo>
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
    if (source == "zunoos") {
        // Not installed yet, so its own icon is not here: a plain tile with its initial.
        QPixmap pm(256, 256);
        pm.fill(Qt::transparent);
        QPainter p(&pm);
        p.setRenderHint(QPainter::Antialiasing);
        QLinearGradient g(0, 0, 0, 256);
        g.setColorAt(0, QColor(0x4f, 0x8c, 0xff));
        g.setColorAt(1, QColor(0x2b, 0x4f, 0xe0));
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

Store::Store(QObject *parent) : QObject(parent), net(new QNetworkAccessManager(this)) { loadExtras(); }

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
    for (const AppInfo &e : extras)
        if (const AppInfo *a = find(e.id)) out << a;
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
    p->start("flatpak", args);
}

void Store::install(const QString &id) {
    const AppInfo *a = find(id);
    if (a && a->source == "zunoos") {
        installExtra(id);
        return;
    }
    run(id, {"install", "-y", "--noninteractive", "flathub", id}, tr("Could not install %1").arg(a ? a->name : id));
}

void Store::remove(const QString &id) {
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
    catalog.erase(std::remove_if(catalog.begin(), catalog.end(), [](const AppInfo &a) { return a.source == "zunoos"; }),
                  catalog.end());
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
                    downloads[id] = pct;
                    emit changed();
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
