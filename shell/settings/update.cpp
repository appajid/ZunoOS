// Settings > Software Update: is a newer ZunoOS published, and installing it.
//
// Updates are files on the GitHub releases page of the repository named in
// /usr/lib/zunoos/update.conf ("repo=owner/name"). A release tagged v1.5.0
// carries zunoos-1.5.0-arm64.raucb and zunoos-1.5.0-arm64.raucb.sha256.
// Installing is done by zuno-system-update (through pkexec): it checks the
// download, RAUC checks the signature and writes the other system slot, and
// the next start uses it. If that start fails, the computer goes back.
#include "pages.hpp"
#include "theme.hpp"

#include <QFile>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QMessageBox>
#include <QNetworkAccessManager>
#include <QNetworkProxyFactory>
#include <QNetworkReply>
#include <QPointer>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QRegularExpression>
#include <QSysInfo>
#include <QTimer>

#include <climits>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString readText(const QString &path) {
    QFile f(path);
    return f.open(QIODevice::ReadOnly) ? QString::fromUtf8(f.readAll()).trimmed() : QString();
}

QString confValue(const QString &key) {
    for (const QString &l : readText(qEnvironmentVariable("ZUNO_UPDATE_CONF", "/usr/lib/zunoos/update.conf")).split('\n'))
        if (l.startsWith(key + "=")) return l.mid(key.size() + 1).trimmed();
    return {};
}

QString runningSlot() {
    static const QRegularExpression re("rauc\\.slot=([AB])");
    return re.match(readText("/proc/cmdline")).captured(1);
}

// The slot the next start will use: the first in ORDER that is good and not on trial.
QString nextSlot() {
    QHash<QString, QString> env;
    QProcess p;
    p.start("grub-editenv", {"/boot-state/grub/grubenv", "list"});
    p.waitForFinished(3000);
    for (const QString &l : QString::fromUtf8(p.readAllStandardOutput()).split('\n')) env[l.section('=', 0, 0)] = l.section('=', 1);
    for (const QString &s : env.value("ORDER", "A B").split(' ', Qt::SkipEmptyParts))
        if (env.value(s + "_OK") == "1" && env.value(s + "_TRY") != "1") return s;
    return {};
}

// "1.10.0" is newer than "1.9.2"; at the same number a release is newer than
// its release candidates, which are newer than betas, which are newer than
// development builds: 1.5.0-dev.3 < 1.5.0-beta.1 < 1.5.0-rc.1 < 1.5.0.
bool newer(const QString &a, const QString &b) {
    auto parts = [](const QString &v) {
        QList<int> n;
        for (const QString &p : v.section('-', 0, 0).split('.')) n << p.toInt();
        while (n.size() < 3) n << 0;
        const QString pre = v.section('-', 1);   // "beta.2", or empty for a release
        static const QStringList kinds{"dev", "beta", "rc"};
        n << (pre.isEmpty() ? 99 : qMax(0, kinds.indexOf(pre.section('.', 0, 0))));
        n << (pre.isEmpty() ? 0 : pre.section('.', -1).toInt());
        return n;
    };
    const QList<int> x = parts(a), y = parts(b);
    for (int i = 0; i < x.size(); ++i)
        if (x[i] != y[i]) return x[i] > y[i];
    return false;
}

struct UpdateState {
    QPointer<Page> page;
    QLabel *status = nullptr, *notes = nullptr, *step = nullptr;
    QPushButton *check = nullptr, *install = nullptr, *restart = nullptr;
    QProgressBar *bar = nullptr;
    QNetworkAccessManager *net = nullptr;
    QString url, sha, version;
};

void showRestart(std::shared_ptr<UpdateState> s, const QString &text) {
    s->status->setText(text);
    s->install->hide();
    s->bar->hide();
    s->step->hide();
    s->check->hide();
    s->restart->show();
}

void installUpdate(std::shared_ptr<UpdateState> s) {
    s->install->setEnabled(false);
    s->check->setEnabled(false);
    s->bar->setRange(0, 100);
    s->bar->setValue(0);
    s->bar->show();
    s->step->setText(tr("Downloading…"));
    s->step->show();
    auto *p = new QProcess(s->page);
    QObject::connect(p, &QProcess::readyReadStandardOutput, s->page, [s, p] {
        while (p->canReadLine()) {
            const QString l = QString::fromUtf8(p->readLine()).trimmed();
            if (l.startsWith("PROGRESS ")) s->bar->setValue(l.mid(9).toInt());
            else if (l == "STEP install") {
                s->step->setText(tr("Installing… You can keep working; this takes a few minutes."));
                s->bar->setRange(0, 0);
            } else if (l == "STEP activate") s->step->setText(tr("Finishing…"));
            else if (l == "OK") showRestart(s, tr("ZunoOS %1 is ready. Restart to start using it.").arg(s->version));
            else if (l.startsWith("ERROR ")) {
                s->bar->hide();
                s->install->setEnabled(true);
                s->check->setEnabled(true);
                s->step->setText(tr("The update was not installed: %1. Nothing on this computer was changed.").arg(l.mid(6)));
            }
        }
    });
    QObject::connect(p, &QProcess::finished, s->page, [s, p](int code) {
        p->deleteLater();
        if (code == 126 || code == 127) {   // the password was not given
            s->bar->hide();
            s->step->setText(tr("An administrator's password is needed to install updates."));
            s->install->setEnabled(true);
            s->check->setEnabled(true);
        }
    });
    p->start("pkexec", {"/usr/lib/zunoos/zuno-system-update", "install", s->url, s->sha});
}

void checkForUpdate(std::shared_ptr<UpdateState> s, const QString &repo, const QString &current, const QString &arch) {
    s->check->setEnabled(false);
    s->status->setText(tr("Checking for updates…"));
    QNetworkRequest r(QUrl(qEnvironmentVariable("ZUNO_GITHUB_API", "https://api.github.com") + "/repos/" + repo + "/releases?per_page=30"));
    r.setRawHeader("Accept", "application/vnd.github+json");
    r.setRawHeader("User-Agent", "ZunoOS-Update");
    QNetworkReply *reply = s->net->get(r);
    QObject::connect(reply, &QNetworkReply::finished, s->page, [s, reply, current, arch] {
        reply->deleteLater();
        s->check->setEnabled(true);
        if (reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt() == 404) {
            s->status->setText(tr("ZunoOS is up to date."));
            return;
        }
        if (reply->error() != QNetworkReply::NoError) {
            s->status->setText(tr("Could not check for updates. Check the internet connection."));
            return;
        }
        // The newest release, beta included, that is newer than this system.
        QJsonObject rel;
        QString version;
        for (const QJsonValue &v : QJsonDocument::fromJson(reply->readAll()).array()) {
            const QJsonObject o = v.toObject();
            if (o["draft"].toBool()) continue;
            const QString ver = o["tag_name"].toString().remove(QRegularExpression("^v"));
            if (!QRegularExpression("^\\d+\\.\\d+\\.\\d+(-(dev|beta|rc)\\.\\d+)?$").match(ver).hasMatch()) continue;
            if (newer(ver, current) && (version.isEmpty() || newer(ver, version))) {
                version = ver;
                rel = o;
            }
        }
        if (version.isEmpty()) {
            s->status->setText(tr("ZunoOS is up to date."));
            return;
        }
        const QString file = QString("zunoos-%1-%2.raucb").arg(version, arch);
        QString url, shaUrl;
        for (const QJsonValue &a : rel["assets"].toArray()) {
            const QJsonObject o = a.toObject();
            if (o["name"].toString() == file) url = o["browser_download_url"].toString();
            if (o["name"].toString() == file + ".sha256") shaUrl = o["browser_download_url"].toString();
        }
        if (url.isEmpty() || shaUrl.isEmpty()) {
            s->status->setText(tr("ZunoOS %1 is out, but not yet for this kind of computer.").arg(version));
            return;
        }
        // The checksum file: "<64 hex>  zunoos-….raucb".
        QNetworkRequest sr{QUrl(shaUrl)};
        sr.setRawHeader("User-Agent", "ZunoOS-Update");
        QNetworkReply *sh = s->net->get(sr);
        QObject::connect(sh, &QNetworkReply::finished, s->page, [s, sh, url, version, rel] {
            sh->deleteLater();
            const QString sha = QString::fromUtf8(sh->readAll()).section(' ', 0, 0).trimmed().toLower();
            if (sh->error() != QNetworkReply::NoError || !QRegularExpression("^[0-9a-f]{64}$").match(sha).hasMatch()) {
                s->status->setText(tr("Could not check for updates. Try again later."));
                return;
            }
            s->url = url;
            s->sha = sha;
            s->version = version;
            s->status->setText(tr("ZunoOS %1 is available.").arg(version));
            // Release notes are written in Markdown on GitHub; show them as plain text.
            QString body = rel["body"].toString().trimmed();
            body.replace(QRegularExpression("\\[([^\\]]+)\\]\\([^)]*\\)"), "\\1");   // [text](link) -> text
            body.remove(QRegularExpression("\\*\\*|__|`"));
            body.replace(QRegularExpression("^#+\\s*", QRegularExpression::MultilineOption), "");
            s->notes->setText(body.left(600));
            s->notes->setVisible(!body.isEmpty());
            s->install->show();
        });
    });
}

}  // namespace

Page *softwareUpdatePage() {
    auto *page = new Page(tr("Software Update"), Glyph::Disk, QColor(0x8e, 0x8e, 0x93));
    const QString current = readText(qEnvironmentVariable("ZUNO_SYSTEM_VERSION", "/usr/lib/zunoos/system-version"));
    const QString repo = confValue("repo");
    const QString arch = confValue("arch").isEmpty() ? (QSysInfo::currentCpuArchitecture() == "arm64" ? "arm64" : "amd64")
                                                     : confValue("arch");
    const QString slot = runningSlot();

    auto *g = page->group();
    g->row(tr("ZunoOS"), new QLabel(current.isEmpty() ? tr("Unknown version") : current));
    if (!slot.isEmpty())
        g->row(tr("Running system"), new QLabel(slot == "A" ? tr("System A") : tr("System B")),
               tr("Updates go to the other system, so this one keeps working if anything goes wrong."));

    auto s = std::make_shared<UpdateState>();
    s->page = page;
    s->net = new QNetworkAccessManager(page);
    QNetworkProxyFactory::setUseSystemConfiguration(true);
    auto *u = page->group(tr("Updates"));
    s->status = new QLabel;
    s->status->setFont(theme::uiFont(14, QFont::DemiBold));
    s->status->setWordWrap(true);
    u->addWidget(s->status);
    s->notes = secondary({});
    s->notes->setWordWrap(true);
    s->notes->hide();
    u->addWidget(s->notes);
    s->bar = new QProgressBar;
    s->bar->setTextVisible(false);
    s->bar->setFixedHeight(6);
    s->bar->hide();
    u->addWidget(s->bar);
    s->step = secondary({});
    s->step->setWordWrap(true);
    s->step->hide();
    u->addWidget(s->step);
    auto *buttons = new QWidget;
    auto *h = new QHBoxLayout(buttons);
    h->setContentsMargins(0, 4, 0, 4);
    s->check = new QPushButton(tr("Check for Updates"));
    s->install = new QPushButton(tr("Update Now"));
    s->restart = new QPushButton(tr("Restart Now"));
    s->install->hide();
    s->restart->hide();
    h->addWidget(s->check);
    h->addWidget(s->install);
    h->addWidget(s->restart);
    h->addStretch();
    u->addWidget(buttons);

    const bool keyed = QFile::exists("/usr/lib/zunoos/trust/update/keyring.pem") || qEnvironmentVariableIsSet("ZUNO_UPDATE_CONF");
    if (repo.isEmpty() || current.isEmpty() || !keyed) {
        s->status->setText(tr("Updates are not set up for this version of ZunoOS."));
        s->check->hide();
        page->note(tr("A ZunoOS made with an update key and a release address can update itself here."));
        return page;
    }
    QObject::connect(s->check, &QPushButton::clicked, page, [s, repo, current, arch] { checkForUpdate(s, repo, current, arch); });
    QObject::connect(s->install, &QPushButton::clicked, page, [s] { installUpdate(s); });
    QObject::connect(s->restart, &QPushButton::clicked, page, [] { QProcess::startDetached("systemctl", {"reboot"}); });

    // An update installed earlier is waiting for a restart.
    if (!slot.isEmpty() && !nextSlot().isEmpty() && nextSlot() != slot) {
        showRestart(s, tr("An update is installed. Restart to start using it."));
    } else {
        s->status->setText(tr("Check whether a newer ZunoOS is out."));
        QTimer::singleShot(300, page, [s, repo, current, arch] { checkForUpdate(s, repo, current, arch); });
    }
    page->note(tr("Updates come from %1 on GitHub and are signed; ZunoOS installs only updates signed with its key.").arg(repo));
    return page;
}

}  // namespace zuno::settings
