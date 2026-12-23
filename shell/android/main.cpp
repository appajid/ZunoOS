// zuno-android: installs Android apps (.apk) with Waydroid.
//
//   zuno-android FILE.apk     the sheet that opens on double-click
//
// The first time, Android support is set up: zuno-android-setup (run through
// pkexec, so it asks for the admin password) downloads the Android system and
// starts the container. After that, installing an app needs no password.
// Waydroid adds a Launchpad entry for each Android app by itself
// (~/.local/share/applications/waydroid.PACKAGE.desktop).
#include "theme.hpp"

#include <QApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QLabel>
#include <QMessageBox>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QRegularExpression>
#include <QSet>
#include <QStandardPaths>
#include <QTimer>
#include <QVBoxLayout>

using namespace zuno;

namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString appsDir() { return QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation); }

bool hasWaydroid() { return !QStandardPaths::findExecutable("waydroid").isEmpty(); }

bool androidReady() {
    return QFileInfo::exists(qEnvironmentVariable("ZUNO_TEST_WAYDROID_IMAGES", "/var/lib/waydroid/images") + "/system.img");
}

QSet<QString> androidEntries() {
    const QStringList l = QDir(appsDir()).entryList({"waydroid.*.desktop"}, QDir::Files);
    return QSet<QString>(l.begin(), l.end());
}

QString desktopValue(const QString &file, const QString &key) {
    QFile f(file);
    if (!f.open(QIODevice::ReadOnly)) return {};
    for (const QString &l : QString::fromUtf8(f.readAll()).split('\n'))
        if (l.startsWith(key + "=")) return l.mid(key.size() + 1);
    return {};
}

QString run(const QStringList &args, int ms = 20000) {
    QProcess p;
    p.start("waydroid", args);
    p.waitForFinished(ms);
    return QString::fromUtf8(p.readAllStandardOutput() + p.readAllStandardError());
}

class Sheet : public QWidget {
public:
    QString apk;
    QLabel *title = new QLabel, *text = new QLabel, *detail = new QLabel;
    QProgressBar *bar = new QProgressBar;
    QHBoxLayout *buttons = new QHBoxLayout;
    QSet<QString> before;
    QString setupLog;   // everything the setup printed, for when it fails

    explicit Sheet(const QString &file) : apk(file) {
        setWindowTitle(tr("Android App"));
        auto *v = new QVBoxLayout(this);
        v->setSizeConstraint(QLayout::SetFixedSize);
        v->setContentsMargins(24, 22, 24, 18);
        v->setSpacing(14);
        auto *head = new QHBoxLayout;
        head->setSpacing(16);
        auto *icon = new QLabel;
        icon->setPixmap(QIcon::fromTheme("zuno-android-app", QIcon::fromTheme("android-package-archive")).pixmap(72, 72));
        icon->setFixedSize(72, 72);
        head->addWidget(icon, 0, Qt::AlignTop);
        auto *col = new QVBoxLayout;
        title->setFont(theme::uiFont(16, QFont::DemiBold));
        text->setFont(theme::uiFont(13));
        detail->setFont(theme::uiFont(11));
        detail->setStyleSheet("color:gray;");
        for (QLabel *l : {title, text, detail}) {
            l->setWordWrap(true);
            l->setFixedWidth(370);
            col->addWidget(l);
        }
        detail->hide();
        head->addLayout(col, 1);
        v->addLayout(head);
        bar->setRange(0, 0);
        bar->setTextVisible(false);
        bar->setFixedHeight(6);
        bar->hide();
        v->addWidget(bar);
        buttons->addStretch();
        v->addLayout(buttons);
    }

    QPushButton *button(const QString &t, bool primary = false) {
        auto *b = new QPushButton(t);
        b->setMinimumWidth(90);
        if (primary)
            b->setStyleSheet(QString("QPushButton{background:%1;color:white;border:none;border-radius:6px;padding:5px 14px;}")
                                 .arg(theme::accent().name()));
        buttons->addWidget(b);
        return b;
    }
    void clearButtons() {
        while (buttons->count() > 1) {
            QLayoutItem *i = buttons->takeAt(1);
            delete i->widget();
            delete i;
        }
    }
    void busy(const QString &head, const QString &what) {
        clearButtons();
        title->setText(head);
        text->setText(what);
        bar->show();
    }
    void stop(const QString &head, const QString &what) {
        bar->hide();
        detail->hide();
        clearButtons();
        title->setText(head);
        text->setText(what);
        connect(button(tr("OK"), true), &QPushButton::clicked, this, &QWidget::close);
    }

    void start() {
        title->setText(tr("Install “%1”?").arg(QFileInfo(apk).completeBaseName()));
        if (!hasWaydroid()) {
            stop(title->text(), tr("This is an app for Android, but Android support is missing from this computer."));
            return;
        }
        if (!androidReady()) {
            text->setText(tr("This is an app for Android. To run it, ZunoOS needs Android support: a one-time download "
                             "of about 800 MB, which needs your password."));
            connect(button(tr("Cancel")), &QPushButton::clicked, this, &QWidget::close);
            connect(button(tr("Get Android Support"), true), &QPushButton::clicked, this, [this] { setup(); });
            return;
        }
        ask();
    }

    void setup() {
        busy(tr("Getting Android support…"), tr("Downloading the Android system. This takes several minutes; you can "
                                               "keep working meanwhile."));
        detail->show();
        auto *p = new QProcess(this);
        p->setProcessChannelMode(QProcess::MergedChannels);
        // Show the last line Waydroid printed, for example its download progress.
        connect(p, &QProcess::readyRead, this, [this, p] {
            const QString chunk = QString::fromUtf8(p->readAll());
            setupLog += chunk;
            const QStringList lines = chunk.split(QRegularExpression("[\r\n]"), Qt::SkipEmptyParts);
            if (!lines.isEmpty()) detail->setText(lines.last().trimmed().left(80));
        });
        connect(p, &QProcess::finished, this, [this, p](int code) {
            p->deleteLater();
            bar->hide();
            detail->hide();
            if (code == 0 && androidReady()) {
                ask();
                return;
            }
            if (code == 126 || code == 127) {
                stop(tr("Android support could not be set up"), tr("The password was not given."));
                return;
            }
            // Keep what the setup printed, and show the line that says what went wrong.
            const QString logDir = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + "/zunoos";
            QDir().mkpath(logDir);
            if (QFile f(logDir + "/android-setup.log"); f.open(QIODevice::WriteOnly | QIODevice::Truncate)) f.write(setupLog.toUtf8());
            QString reason;
            for (const QString &l : setupLog.split(QRegularExpression("[\r\n]"), Qt::SkipEmptyParts))
                if (l.contains(QRegularExpression("error|failed|not found|no such|denied|unable", QRegularExpression::CaseInsensitiveOption)))
                    reason = l.trimmed();
            stop(tr("Android support could not be set up"),
                 tr("Check the internet connection, then open the app again."));
            detail->setText(tr("Details: %1\nFull log: %2").arg(reason.isEmpty() ? tr("exit code %1").arg(code) : reason.left(160),
                                                               logDir + "/android-setup.log"));
            detail->setTextInteractionFlags(Qt::TextSelectableByMouse);
            detail->show();
        });
        p->start("pkexec", {"/usr/lib/zunoos/zuno-android-setup"});
    }

    void ask() {
        clearButtons();
        title->setText(tr("Install “%1”?").arg(QFileInfo(apk).completeBaseName()));
        text->setText(tr("This is an app for Android. It runs in its own window, like any other app."));
        connect(button(tr("Cancel")), &QPushButton::clicked, this, &QWidget::close);
        connect(button(tr("Install"), true), &QPushButton::clicked, this, [this] { session(); });
    }

    // Android must be running before an app can be installed.
    void session() {
        busy(tr("Starting Android…"), tr("The first start takes a minute."));
        if (!run({"status"}).contains("RUNNING")) QProcess::startDetached("waydroid", {"session", "start"});
        auto *timer = new QTimer(this);
        auto *clock = new QElapsedTimer;
        clock->start();
        connect(timer, &QTimer::timeout, this, [this, timer, clock] {
            if (run({"status"}, 5000).contains("RUNNING")) {
                timer->stop();
                timer->deleteLater();
                delete clock;
                // Android apps open in their own windows, not one Android screen.
                run({"prop", "set", "persist.waydroid.multi_windows", "true"});
                install();
            } else if (clock->elapsed() > 180000) {
                timer->stop();
                timer->deleteLater();
                delete clock;
                stop(tr("Android did not start"), tr("Try again. If it keeps happening, restart the computer."));
            }
        });
        timer->start(2000);
    }

    // "RUNNING" means the container is up; Android itself needs longer before
    // it can install apps. It is ready when it can list its apps.
    void install() {
        busy(tr("Starting Android…"), tr("Android is getting ready. The first start takes a few minutes."));
        auto *timer = new QTimer(this);
        auto *clock = new QElapsedTimer;
        clock->start();
        connect(timer, &QTimer::timeout, this, [this, timer, clock] {
            const bool ready = run({"app", "list"}, 10000).contains("packageName", Qt::CaseInsensitive);
            if (!ready && clock->elapsed() < 240000) return;
            timer->stop();
            timer->deleteLater();
            delete clock;
            attempt(1);
        });
        timer->start(3000);
    }

    void attempt(int n) {
        busy(tr("Installing “%1”…").arg(QFileInfo(apk).completeBaseName()), tr("This takes a moment."));
        before = androidEntries();
        auto *p = new QProcess(this);
        p->setProcessChannelMode(QProcess::MergedChannels);
        connect(p, &QProcess::finished, this, [this, p, n](int code) {
            const QString out = QString::fromUtf8(p->readAll());
            p->deleteLater();
            // Waydroid adds the Launchpad entry a moment after installing; its
            // appearing is the sign that the app really was installed.
            auto *timer = new QTimer(this);
            auto *tries = new int(0);
            connect(timer, &QTimer::timeout, this, [this, timer, tries, out, code, n] {
                // Android may add entries for its own apps too; keep the person's app.
                static const QRegularExpression system("^waydroid\\.(com\\.android\\.|org\\.lineageos\\.|com\\.google\\.android\\.)");
                QSet<QString> now;
                for (const QString &e : androidEntries() - before)
                    if (!system.match(e).hasMatch()) now << e;
                if (now.isEmpty() && ++*tries < 20) return;
                timer->stop();
                timer->deleteLater();
                delete tries;
                if (!now.isEmpty()) {
                    done(appsDir() + "/" + *now.begin());
                } else if (n < 3) {
                    QTimer::singleShot(10000, this, [this, n] { attempt(n + 1); });   // Android may still be busy
                } else {
                    failed(out, code);
                }
            });
            timer->start(1000);
        });
        p->start("waydroid", {"app", "install", apk});
    }

    void failed(const QString &out, int code) {
        const QString logDir = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + "/zunoos";
        QDir().mkpath(logDir);
        if (QFile f(logDir + "/android-install.log"); f.open(QIODevice::WriteOnly | QIODevice::Truncate))
            f.write(("waydroid app install " + apk + "\nexit code " + QString::number(code) + "\n" + out).toUtf8());
        QString reason;
        for (const QString &l : out.split('\n', Qt::SkipEmptyParts))
            if (!l.trimmed().isEmpty()) reason = l.trimmed();
        stop(tr("The app could not be installed"),
             tr("It may be made for a different kind of processor, or need Google services."));
        detail->setText(tr("Details: %1\nFull log: %2").arg(reason.isEmpty() ? tr("no message, exit code %1").arg(code)
                                                                             : reason.left(160),
                                                           logDir + "/android-install.log"));
        detail->setTextInteractionFlags(Qt::TextSelectableByMouse);
        detail->show();
    }

    void done(const QString &entry) {
        bar->hide();
        clearButtons();
        const QString name = entry.isEmpty() ? QFileInfo(apk).completeBaseName() : desktopValue(entry, "Name");
        title->setText(tr("“%1” is ready").arg(name));
        text->setText(tr("Find it in Launchpad. To remove it, use Installed in the App Center."));
        connect(button(tr("Done"), true), &QPushButton::clicked, this, &QWidget::close);
        if (!entry.isEmpty()) {
            const QString exec = desktopValue(entry, "Exec");
            connect(button(tr("Open")), &QPushButton::clicked, this, [this, exec] {
                QStringList a = QProcess::splitCommand(exec);
                if (!a.isEmpty()) QProcess::startDetached(a.takeFirst(), a);
                close();
            });
        }
    }
};

}  // namespace

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-android");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-android");
    app.setApplicationDisplayName(QObject::tr("Android App"));
    theme::apply(app);
    const QString file = app.arguments().value(1);
    if (file.isEmpty() || !QFileInfo::exists(file)) {
        QMessageBox::information(nullptr, QObject::tr("Android App"),
                                 QObject::tr("Open an Android app (.apk) from Files to install it."));
        return 0;
    }
    Sheet s(QFileInfo(file).absoluteFilePath());
    s.show();
    QTimer::singleShot(0, &s, [&s] { s.start(); });
    return app.exec();
}
