// Settings > Privacy & Security: the screen lock, what each Flatpak app may
// use, disk encryption, recent files, and what ZunoOS sends over the network.
//
// The screen lock is zuno-lock (swaylock) started by zuno-idle (swayidle) with
// the times in ~/.config/zunoos/lock.conf. App permissions are Flatpak
// overrides for this user (flatpak override --user), which the app gets the
// next time it opens.
#include "pages.hpp"
#include "theme.hpp"

#include <QCheckBox>
#include <QComboBox>
#include <QDialog>
#include <QDialogButtonBox>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QLabel>
#include <QMessageBox>
#include <QPointer>
#include <QProcess>
#include <QPushButton>
#include <QSet>
#include <QStandardPaths>
#include <QVBoxLayout>

#include <functional>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString run(const QString &cmd, const QStringList &args, int ms = 8000) {
    QProcess p;
    p.start(cmd, args);
    if (!p.waitForFinished(ms)) p.kill();
    return QString::fromUtf8(p.readAllStandardOutput());
}

// ---------------------------------------------------------------- screen lock

QString lockConf() { return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos/lock.conf"; }

QString lockValue(const QString &key, const QString &fallback) {
    QFile f(lockConf());
    QString v = fallback;
    if (f.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n'))
            if (l.startsWith(key + "=")) v = l.mid(key.size() + 1).trimmed();
    return v;
}
void setLockValue(const QString &key, const QString &value) {
    QStringList lines;
    QFile f(lockConf());
    if (f.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n', Qt::SkipEmptyParts))
            if (!l.startsWith(key + "=")) lines << l;
    f.close();
    lines << key + "=" + value;
    QDir().mkpath(QFileInfo(lockConf()).path());
    if (f.open(QIODevice::WriteOnly | QIODevice::Truncate)) f.write((lines.join('\n') + '\n').toUtf8());
    f.close();
    QProcess::startDetached("zuno-idle", {});   // it replaces the running one
}

// ------------------------------------------------------------ app permissions

// The parts of a Flatpak app's permissions that people understand.
struct Access {
    const char *title, *detail, *key, *value;
    QStringList also;   // other values that also grant it
};
const QList<Access> &accesses() {
    static const QList<Access> list{
        {"Internet", "Connect to the internet and your network", "shared", "network", {}},
        {"Your files", "Open and change everything in your home folder", "filesystems", "home", {"host", "host-os", "host-etc"}},
        {"Camera and devices", "Use cameras, game controllers and other devices", "devices", "all", {}},
        {"Microphone and sound", "Play sound and record from the microphone", "sockets", "pulseaudio", {}},
    };
    return list;
}

// [Context] keys from "flatpak info --show-permissions" or "flatpak override --show".
QHash<QString, QStringList> context(const QString &keyfile) {
    QHash<QString, QStringList> out;
    bool inContext = false;
    for (const QString &raw : keyfile.split('\n')) {
        const QString l = raw.trimmed();
        if (l.startsWith('[')) inContext = l == "[Context]";
        else if (inContext && l.contains('='))
            out[l.section('=', 0, 0)] = l.section('=', 1).split(';', Qt::SkipEmptyParts);
    }
    return out;
}

// Whether the app has an access now: the app's own permissions, changed by
// this user's overrides ("!value" takes one away).
bool granted(const QHash<QString, QStringList> &base, const QHash<QString, QStringList> &over, const Access &a) {
    QStringList values{a.value};
    values += a.also;
    bool has = false;
    for (const QString &v : values) {
        bool on = base.value(a.key).contains(v);
        if (over.value(a.key).contains(v)) on = true;
        if (over.value(a.key).contains("!" + v)) on = false;
        has = has || on;
    }
    return has;
}

QString overrideFlag(const Access &a, bool on, const QString &value) {
    static const QHash<QString, QPair<QString, QString>> flags{
        {"shared", {"--share", "--unshare"}},
        {"filesystems", {"--filesystem", "--nofilesystem"}},
        {"devices", {"--device", "--nodevice"}},
        {"sockets", {"--socket", "--nosocket"}},
    };
    const auto f = flags.value(a.key);
    return (on ? f.first : f.second) + "=" + value;
}

void permissionsDialog(QWidget *parent, const QString &app, const QString &name, std::function<void()> changed) {
    const auto base = context(run("flatpak", {"info", "--show-permissions", app}));
    const auto over = context(run("flatpak", {"override", "--user", "--show", app}));
    QDialog dlg(parent);
    dlg.setWindowTitle(name);
    auto *v = new QVBoxLayout(&dlg);
    auto *head = new QLabel(tr("What %1 may use").arg(name));
    head->setFont(theme::uiFont(14, QFont::DemiBold));
    v->addWidget(head);
    QList<std::pair<const Access *, QCheckBox *>> boxes;
    for (const Access &a : accesses()) {
        auto *c = new QCheckBox(tr(a.title));
        c->setChecked(granted(base, over, a));
        c->setToolTip(tr(a.detail));
        v->addWidget(c);
        auto *d = secondary(tr(a.detail));
        d->setContentsMargins(24, 0, 0, 6);
        v->addWidget(d);
        boxes << std::pair{&a, c};
    }
    v->addWidget(secondary(tr("Changes apply the next time %1 opens. Turning something off can stop parts of the app working.").arg(name)));
    auto *bb = new QDialogButtonBox(QDialogButtonBox::Ok | QDialogButtonBox::Cancel);
    auto *reset = bb->addButton(tr("Use the App's Own Settings"), QDialogButtonBox::ResetRole);
    v->addWidget(bb);
    QObject::connect(bb, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
    QObject::connect(bb, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    QObject::connect(reset, &QPushButton::clicked, &dlg, [&dlg, app] {
        QProcess::execute("flatpak", {"override", "--user", "--reset", app});
        dlg.accept();
    });
    if (dlg.exec() != QDialog::Accepted) return;
    QStringList args{"override", "--user"};
    for (auto &[a, c] : boxes) {
        if (c->isChecked() == granted(base, over, *a)) continue;
        if (c->isChecked()) args << overrideFlag(*a, true, a->value);
        else {
            QStringList values{a->value};
            values += a->also;
            QStringList offs;
            for (const QString &val : values)
                if (base.value(a->key).contains(val) || over.value(a->key).contains(val)) offs << overrideFlag(*a, false, val);
            if (offs.isEmpty()) offs << overrideFlag(*a, false, a->value);
            args += offs;
        }
    }
    if (args.size() > 2) {
        args << app;
        QProcess::execute("flatpak", args);
    }
    changed();
}

struct PrivacyState {
    QPointer<Page> page;
    Group *apps = nullptr;
    std::function<void()> refresh;
};

void fillApps(std::shared_ptr<PrivacyState> s) {
    s->apps->clear();
    QList<std::pair<QString, QString>> apps;   // id, name
    for (const QString &l : run("flatpak", {"list", "--app", "--columns=application,name"}).split('\n', Qt::SkipEmptyParts)) {
        const QString id = l.section('\t', 0, 0).trimmed();
        if (id.isEmpty() || id == "Application ID") continue;
        apps << std::pair{id, l.section('\t', 1).trimmed().isEmpty() ? id : l.section('\t', 1).trimmed()};
    }
    std::sort(apps.begin(), apps.end(), [](auto &a, auto &b) { return a.second.localeAwareCompare(b.second) < 0; });
    if (apps.isEmpty()) {
        s->apps->row(tr("No apps from the App Center yet"), nullptr, tr("Linux apps you install appear here."));
        return;
    }
    for (const auto &[id, name] : apps) {
        const auto base = context(run("flatpak", {"info", "--show-permissions", id}));
        const auto over = context(run("flatpak", {"override", "--user", "--show", id}));
        QStringList uses;
        for (const Access &a : accesses())
            if (granted(base, over, a)) uses << tr(a.title);
        auto *change = new QPushButton(tr("Change…"));
        const QString appId = id, appName = name;
        QObject::connect(change, &QPushButton::clicked, s->page, [s, appId, appName] {
            permissionsDialog(s->page, appId, appName, [s] { s->refresh(); });
        });
        s->apps->row(name, change, uses.isEmpty() ? tr("Uses nothing outside the app") : uses.join(" · "));
    }
}

}  // namespace

Page *privacyPage() {
    auto *page = new Page(tr("Privacy & Security"), Glyph::Hand, QColor(0x0a, 0x84, 0xff));

    // Screen lock.
    auto *lock = page->group(tr("Screen Lock"));
    auto *after = new QComboBox;
    after->setMinimumWidth(160);
    const QList<std::pair<QString, int>> times{{tr("1 minute"), 60},   {tr("2 minutes"), 120}, {tr("5 minutes"), 300},
                                               {tr("10 minutes"), 600}, {tr("15 minutes"), 900}, {tr("30 minutes"), 1800},
                                               {tr("1 hour"), 3600},     {tr("Never"), 0}};
    const int current = lockValue("after", "300").toInt();
    for (auto &[label, secs] : times) {
        after->addItem(label, secs);
        if (secs == current) after->setCurrentIndex(after->count() - 1);
    }
    QObject::connect(after, &QComboBox::currentIndexChanged, page, [after] { setLockValue("after", QString::number(after->currentData().toInt())); });
    lock->row(tr("Lock the screen when not used for"), after);
    auto *sleepSw = new Switch;
    sleepSw->setChecked(lockValue("sleep", "1") == "1");
    QObject::connect(sleepSw, &Switch::toggled, page, [](bool on) { setLockValue("sleep", on ? "1" : "0"); });
    lock->row(tr("Lock when the computer sleeps"), sleepSw);
    auto *now = new QPushButton(tr("Lock Screen"));
    QObject::connect(now, &QPushButton::clicked, page, [] { QProcess::startDetached("zuno-lock", {}); });
    lock->row(tr("Lock now"), now, tr("Shortcut: Super + L. Your password unlocks it."));

    // App permissions (Flatpak apps).
    auto s = std::make_shared<PrivacyState>();
    s->page = page;
    if (QFileInfo::exists("/usr/bin/flatpak") || !QStandardPaths::findExecutable("flatpak").isEmpty()) {
        s->apps = page->group(tr("App Permissions"));
        s->refresh = [s] { if (s->page) fillApps(s); };
        fillApps(s);
    }

    // Disk encryption and history.
    auto *data = page->group(tr("Your Data"));
    const bool encrypted = QFileInfo::exists("/dev/mapper/zunodata") || qEnvironmentVariableIsSet("ZUNO_TEST_ENCRYPTED");
    const bool live = QFileInfo::exists("/run/live/medium");
    auto *encLabel = new QLabel(encrypted ? tr("On") : tr("Off"));
    data->row(tr("Disk encryption"), encLabel,
              encrypted ? tr("Your files and apps are encrypted on the disk; your password unlocks them when the computer starts.")
              : live    ? tr("ZunoOS is running from the USB; nothing you do here is kept. Install ZunoOS to encrypt your files.")
                        : tr("Files on this disk are not encrypted."));
    auto *clear = new QPushButton(tr("Clear…"));
    QObject::connect(clear, &QPushButton::clicked, page, [page] {
        if (QMessageBox::question(page, tr("Clear the list of recent files?"),
                                  tr("Apps forget which files you opened recently. The files themselves are not changed.")) != QMessageBox::Yes)
            return;
        QFile::remove(QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/recently-used.xbel");
        QDir(QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/RecentDocuments").removeRecursively();
    });
    data->row(tr("Recent files"), clear, tr("The list of files you opened recently, shown in apps"));

    page->note(tr("ZunoOS does not collect information about you or how you use it. It contacts GitHub to check for "
                  "ZunoOS updates and Windows apps, and Flathub and F-Droid when you use the App Center. "
                  "Windows and Android apps can use your files in their own folders; Android apps ask for other "
                  "permissions themselves."));
    return page;
}

}  // namespace zuno::settings
