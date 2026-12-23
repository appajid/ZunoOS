// Settings > Backup: back up your home folder to an external drive, every hour
// while it is connected, and get files back from any backup.
//
// The work is done by zuno-backup (config/backup); this page chooses the drive
// (~/.config/zunoos/backup.conf), shows the status it writes, and starts it.
// A drive that ZunoOS cannot keep backups on (FAT, exFAT, NTFS) can be erased
// for backups through udisks; that asks first and says what will be lost.
#include "pages.hpp"
#include "theme.hpp"

#include <QDBusInterface>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDateTime>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLocale>
#include <QMessageBox>
#include <QPointer>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QHBoxLayout>
#include <QStandardPaths>
#include <QTimer>
#include <QUrl>

#include <functional>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString confPath() { return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos/backup.conf"; }
QString statusPath() {
    const QString state = qEnvironmentVariable("XDG_STATE_HOME", QDir::homePath() + "/.local/state");
    return state + "/zunoos/backup.status";
}

QHash<QString, QString> readKeys(const QString &path) {
    QHash<QString, QString> out;
    QFile f(path);
    if (f.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n'))
            if (l.contains('=')) out[l.section('=', 0, 0)] = l.section('=', 1);
    return out;
}
void writeConf(const QHash<QString, QString> &c) {
    QDir().mkpath(QFileInfo(confPath()).path());
    QFile f(confPath());
    if (!f.open(QIODevice::WriteOnly | QIODevice::Truncate)) return;
    for (auto it = c.begin(); it != c.end(); ++it)
        if (!it.value().isEmpty()) f.write((it.key() + "=" + it.value() + "\n").toUtf8());
}

QString human(qint64 b) { return QLocale().formattedDataSize(b, 0, QLocale::DataSizeTraditionalFormat); }

struct Drive {
    QString path, name, uuid, fstype, label;
    qint64 size = 0;
    bool usable() const { return fstype == "ext4" || fstype == "btrfs" || fstype == "xfs"; }
    QString title() const {
        return label.isEmpty() ? QObject::tr("%1 (%2)").arg(name, human(size)) : QObject::tr("%1 – %2 (%3)").arg(label, name, human(size));
    }
};

// Partitions (or whole unpartitioned drives) on removable or plugged-in disks.
QList<Drive> externalDrives() {
    QByteArray json;
    if (const QString test = qEnvironmentVariable("ZUNO_BACKUP_DRIVES"); !test.isEmpty()) {
        QFile f(test);
        if (f.open(QIODevice::ReadOnly)) json = f.readAll();
    } else {
        QProcess p;
        p.start("lsblk", {"-J", "-b", "-o", "NAME,PATH,UUID,LABEL,FSTYPE,SIZE,HOTPLUG,RM,TYPE,MODEL,MOUNTPOINT"});
        p.waitForFinished(5000);
        json = p.readAllStandardOutput();
    }
    QList<Drive> out;
    for (const QJsonValue &dv : QJsonDocument::fromJson(json).object()["blockdevices"].toArray()) {
        const QJsonObject d = dv.toObject();
        if (d["type"].toString() != "disk" || !(d["hotplug"].toBool() || d["rm"].toBool())) continue;
        const QString model = d["model"].toString().trimmed().isEmpty() ? QObject::tr("External drive") : d["model"].toString().trimmed();
        QJsonArray parts = d["children"].toArray();
        if (parts.isEmpty()) parts.append(d);
        for (const QJsonValue &pv : parts) {
            const QJsonObject p = pv.toObject();
            const QString mp = p["mountpoint"].toString();
            if (mp == "/" || mp.startsWith("/run/live") || p["fstype"].toString() == "crypto_LUKS") continue;   // the ZunoOS USB itself
            Drive dr{p["path"].toString(), model, p["uuid"].toString(), p["fstype"].toString(), p["label"].toString(),
                     p["size"].toVariant().toLongLong()};
            if (dr.size >= 1LL << 30) out << dr;
        }
    }
    return out;
}

// Erase a partition and make it ext4 labelled "ZunoOS Backup", owned by you.
void eraseForBackups(const Drive &d, QObject *ctx, std::function<void(bool, QString)> done) {
    QProcess::execute("udisksctl", {"unmount", "--no-user-interaction", "-b", d.path});   // if it is open, close it first
    const QString obj = "/org/freedesktop/UDisks2/block_devices/" + d.path.section('/', -1);
    auto *block = new QDBusInterface("org.freedesktop.UDisks2", obj, "org.freedesktop.UDisks2.Block", QDBusConnection::systemBus(), ctx);
    block->setTimeout(10 * 60 * 1000);
    QVariantMap opts{{"label", "ZunoOS Backup"}, {"take-ownership", true}, {"update-partition-type", true}};
    auto *w = new QDBusPendingCallWatcher(block->asyncCall("Format", QString("ext4"), opts), ctx);
    QObject::connect(w, &QDBusPendingCallWatcher::finished, ctx, [w, block, done] {
        QDBusPendingReply<> r = *w;
        w->deleteLater();
        block->deleteLater();
        done(!r.isError(), r.error().message());
    });
}

struct BackupState {
    QPointer<Page> page;
    Group *drive = nullptr, *backups = nullptr;
    std::function<void()> refresh;
    bool running = false;
};

QString whenText(qint64 secs) {
    const QDateTime t = QDateTime::fromSecsSinceEpoch(secs);
    const QDate today = QDate::currentDate();
    const QString clock = QLocale().toString(t.time(), QLocale().timeFormat(QLocale::ShortFormat).remove(":ss"));
    if (t.date() == today) return QObject::tr("Today, %1").arg(clock);
    if (t.date() == today.addDays(-1)) return QObject::tr("Yesterday, %1").arg(clock);
    return QLocale().toString(t.date(), QLocale::LongFormat) + ", " + clock;
}

void chooseDrive(std::shared_ptr<BackupState> s) {
    const QList<Drive> drives = externalDrives();
    s->drive->clear();
    if (drives.isEmpty()) {
        s->drive->addWidget(secondary(tr("Connect an external drive of at least 1 GB, such as a USB disk.")));
        auto *again = new QPushButton(tr("Look Again"));
        QObject::connect(again, &QPushButton::clicked, s->page, [s] { chooseDrive(s); });
        s->drive->row(tr("No external drive found"), again);
        return;
    }
    for (const Drive &d : drives) {
        auto *use = new QPushButton(d.usable() ? tr("Use") : tr("Erase and Use…"));
        const QString detail = d.usable() ? tr("Ready for backups")
                                          : tr("Formatted as %1; ZunoOS needs to erase it to keep backups on it").arg(d.fstype.isEmpty() ? tr("unknown") : d.fstype.toUpper());
        s->drive->row(d.title(), use, detail);
        QObject::connect(use, &QPushButton::clicked, s->page, [s, d, use] {
            if (d.usable()) {
                auto c = readKeys(confPath());
                c["uuid"] = d.uuid;
                if (!c.contains("auto")) c["auto"] = "1";
                writeConf(c);
                s->refresh();
                return;
            }
            QMessageBox box(QMessageBox::Warning, tr("Erase this drive?"),
                            tr("Everything on “%1” will be deleted, and it will be used only for ZunoOS backups.").arg(d.title()),
                            QMessageBox::Cancel, s->page);
            box.setInformativeText(tr("Copy anything you want to keep from it first. This cannot be undone."));
            auto *erase = box.addButton(tr("Erase"), QMessageBox::DestructiveRole);
            box.exec();
            if (box.clickedButton() != erase) return;
            use->setEnabled(false);
            use->setText(tr("Erasing…"));
            eraseForBackups(d, s->page, [s, d, use](bool ok, const QString &why) {
                if (!ok) {
                    use->setEnabled(true);
                    use->setText(tr("Erase and Use…"));
                    QMessageBox::warning(s->page, tr("The drive was not erased"), why.isEmpty() ? tr("Try again, or try another drive.") : why);
                    return;
                }
                // The new file system has a new UUID.
                for (const Drive &n : externalDrives())
                    if (n.path == d.path && n.usable()) {
                        auto c = readKeys(confPath());
                        c["uuid"] = n.uuid;
                        c["auto"] = "1";
                        writeConf(c);
                    }
                s->refresh();
            });
        });
    }
    auto *cancel = new QPushButton(tr("Cancel"));
    QObject::connect(cancel, &QPushButton::clicked, s->page, [s] { s->refresh(); });
    s->drive->row({}, cancel);
}

void showBackups(std::shared_ptr<BackupState> s) {
    auto c = readKeys(confPath());
    const auto st = readKeys(statusPath());
    s->drive->clear();
    s->backups->clear();
    s->backups->hide();
    if (c.value("uuid").isEmpty()) {
        auto *choose = new QPushButton(tr("Choose Drive…"));
        QObject::connect(choose, &QPushButton::clicked, s->page, [s] { chooseDrive(s); });
        s->drive->row(tr("No backup drive"), choose, tr("Keep copies of your files on an external drive, so you can get them back."));
        return;
    }
    QString name = tr("Backup drive");
    bool connected = false;
    for (const Drive &d : externalDrives())
        if (d.uuid == c.value("uuid")) {
            name = d.title();
            connected = true;
        }
    connected = connected || qEnvironmentVariableIsSet("ZUNO_BACKUP_ROOT");
    auto *stop = new QPushButton(tr("Stop Using"));
    QObject::connect(stop, &QPushButton::clicked, s->page, [s] {
        if (QMessageBox::question(s->page, tr("Stop using this drive for backups?"),
                                  tr("The backups already on it are kept, and you can still open them from the drive.")) != QMessageBox::Yes)
            return;
        auto c = readKeys(confPath());
        c.remove("uuid");
        writeConf(c);
        s->refresh();
    });
    s->drive->row(name, stop, connected ? tr("Connected") : tr("Not connected; backups continue when you connect it"));

    auto *autoSw = new Switch;
    autoSw->setChecked(c.value("auto", "1") == "1");
    QObject::connect(autoSw, &Switch::toggled, s->page, [](bool on) {
        auto c = readKeys(confPath());
        c["auto"] = on ? "1" : "0";
        writeConf(c);
    });
    s->drive->row(tr("Back up automatically"), autoSw, tr("Every hour while the drive is connected"));

    s->backups->show();
    QString last = tr("Never");
    if (st.value("last").toLongLong() > 0) last = whenText(st.value("last").toLongLong());
    auto *now = new QPushButton(s->running ? tr("Backing Up…") : tr("Back Up Now"));
    now->setEnabled(connected && !s->running);
    s->backups->row(tr("Latest backup"), now, last);
    if (st.value("state") == "failed" && !st.value("error").isEmpty() && !s->running)
        s->backups->addWidget(secondary(tr("The last backup did not finish: %1").arg(st.value("error"))));
    if (s->running) {
        auto *bar = new QProgressBar;
        bar->setRange(0, 0);
        bar->setTextVisible(false);
        bar->setFixedHeight(6);
        s->backups->addWidget(bar);
    }
    QObject::connect(now, &QPushButton::clicked, s->page, [s] {
        s->running = true;
        auto *p = new QProcess(s->page);
        QObject::connect(p, &QProcess::finished, s->page, [s, p] {
            p->deleteLater();
            s->running = false;
            s->refresh();
        });
        p->start("zuno-backup", {"now"});
        s->refresh();
    });

    auto *restore = new QPushButton(tr("Open Backups…"));
    restore->setEnabled(connected);
    QObject::connect(restore, &QPushButton::clicked, s->page, [s] {
        QProcess p;
        p.start("zuno-backup", {"path"});
        p.waitForFinished(30000);
        const QString dir = QString::fromUtf8(p.readAllStandardOutput()).trimmed();
        if (p.exitCode() != 0 || dir.isEmpty()) {
            QMessageBox::information(s->page, tr("Connect the backup drive"), tr("Connect the backup drive to get files back."));
            return;
        }
        QDesktopServices::openUrl(QUrl::fromLocalFile(dir));
    });
    s->backups->row(tr("Get files back"), restore,
                    tr("Each backup is a dated folder of your files. Copy what you need back into your home folder."));
}

}  // namespace

Page *backupPage() {
    auto *page = new Page(tr("Backup"), Glyph::History, QColor(0x30, 0xb0, 0x7a));
    auto s = std::make_shared<BackupState>();
    s->page = page;
    s->drive = page->group(tr("Backup Drive"));
    s->backups = page->group(tr("Backups"));
    s->refresh = [s] { if (s->page) showBackups(s); };
    showBackups(s);
    page->note(tr("Your home folder is backed up: documents, pictures, settings and Windows apps. Android apps and "
                  "Flatpak apps are not; they can be installed again from the App Center. "
                  "Backups are not encrypted, so keep the drive somewhere safe."));
    // A backup started by the hourly timer shows here when it finishes.
    auto *poll = new QTimer(page);
    poll->setInterval(15000);
    QObject::connect(poll, &QTimer::timeout, page, [s, last = QDateTime()]() mutable {
        const QDateTime m = QFileInfo(statusPath()).lastModified();
        if (m != last && !s->running) {
            if (last.isValid()) s->refresh();
            last = m;
        }
    });
    poll->start();
    return page;
}

}  // namespace zuno::settings
