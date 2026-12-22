// The Setup Assistant: a few steps the first time someone signs in.
//   zuno-settings --setup [--step N]
// Welcome, Wi-Fi (only when the computer has Wi-Fi), Appearance, Dock, Done.
// The Wi-Fi, Appearance and Dock steps are the same pages as in Settings.
// When it ends, or is closed, ~/.config/zunoos/setup-done is written and the
// session does not open it again.
#include "pages.hpp"
#include "prefs.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QCloseEvent>
#include <QDir>
#include <QFile>
#include <QHBoxLayout>
#include <QLabel>
#include <QPainter>
#include <QProcess>
#include <QPushButton>
#include <QStackedWidget>
#include <QStandardPaths>
#include <QSvgRenderer>
#include <QVBoxLayout>

#include <unistd.h>
#include <pwd.h>

namespace zuno::settings {
namespace {

using namespace theme;

QString doneFile() { return prefs::configDir() + "/setup-done"; }

void markDone() {
    QDir().mkpath(prefs::configDir());
    QFile f(doneFile());
    if (f.open(QIODevice::WriteOnly)) f.write("1\n");
}

QString firstName() {
    if (const passwd *pw = getpwuid(getuid())) {
        const QString full = QString::fromLocal8Bit(pw->pw_gecos).section(',', 0, 0).trimmed();
        if (!full.isEmpty()) return full.section(' ', 0, 0);
        return QString::fromLocal8Bit(pw->pw_name);
    }
    return {};
}

QPixmap logo(int s) {
    QSvgRenderer svg(QStringLiteral(":/zuno/symbol.svg"));
    svg.setViewBox(QRectF(380, 200, 520, 400));   // the ribbons only
    const qreal dpr = 2;
    QPixmap pm(QSize(s, s) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    const QSizeF d = svg.defaultSize();
    const QSizeF out = d * (s / qMax(d.width(), d.height()));
    svg.render(&p, QRectF((s - out.width()) / 2, (s - out.height()) / 2, out.width(), out.height()));
    return pm;
}

bool hasWifi() {
    if (QStandardPaths::findExecutable("nmcli").isEmpty()) return false;
    QProcess p;
    p.start("nmcli", {"-t", "-f", "TYPE", "device"});
    return p.waitForFinished(2000) && QString::fromUtf8(p.readAllStandardOutput()).split('\n').contains("wifi");
}

// A centred step with a large symbol, heading and text.
QWidget *message(const QPixmap &art, const QString &heading, const QString &text, QWidget *extra = nullptr) {
    auto *w = new QWidget;
    w->setObjectName("pagebody");
    w->setStyleSheet(QStringLiteral("#pagebody { background: %1; }").arg(dark() ? "#1f1f23" : "#f3f3f6"));
    auto *v = new QVBoxLayout(w);
    v->setContentsMargins(60, 30, 60, 20);
    v->setSpacing(14);
    v->addStretch(2);
    auto *a = new QLabel;
    a->setPixmap(art);
    a->setAlignment(Qt::AlignCenter);
    v->addWidget(a);
    auto *h = new QLabel(heading);
    h->setFont(uiFont(28, QFont::Bold));
    h->setAlignment(Qt::AlignCenter);
    v->addWidget(h);
    auto *t = new QLabel(text);
    t->setFont(uiFont(14));
    t->setWordWrap(true);
    t->setAlignment(Qt::AlignCenter);
    t->setStyleSheet(QStringLiteral("color: %1;").arg(dark() ? "#a0a0a8" : "#6e6e76"));
    v->addWidget(t);
    if (extra) v->addWidget(extra, 0, Qt::AlignHCenter);
    v->addStretch(3);
    return w;
}

// Short tips for the last step: a key or place, and what it does.
QWidget *tips() {
    auto *w = new QWidget;
    auto *v = new QVBoxLayout(w);
    v->setContentsMargins(0, 12, 0, 0);
    v->setSpacing(10);
    const QList<std::pair<QString, QString>> list{
        {QObject::tr("Super + Space"), QObject::tr("Search for apps, files and settings")},
        {QObject::tr("First Dock icon"), QObject::tr("All your apps (Launchpad)")},
        {QObject::tr("Top right corner"), QObject::tr("Wi-Fi, sound and Dark mode")},
        {QObject::tr("ZunoOS menu"), QObject::tr("System Settings, restart and shut down")},
    };
    for (auto &[key, what] : list) {
        auto *h = new QHBoxLayout;
        h->setSpacing(14);
        auto *k = new QLabel(key);
        k->setFont(uiFont(13, QFont::DemiBold));
        k->setMinimumWidth(150);
        k->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
        auto *d = new QLabel(what);
        d->setFont(uiFont(13));
        h->addWidget(k);
        h->addWidget(d);
        v->addLayout(h);
    }
    return w;
}

class Assistant : public QWidget {
public:
    QStackedWidget *stack = new QStackedWidget;
    QPushButton *back = new QPushButton(QObject::tr("Back"));
    QPushButton *next = new QPushButton(QObject::tr("Continue"));
    QLabel *dots = new QLabel;

    void go(int i) {
        i = qBound(0, i, stack->count() - 1);
        stack->setCurrentIndex(i);
        back->setVisible(i > 0 && i < stack->count() - 1);
        next->setText(i == 0 ? QObject::tr("Get Started") : i == stack->count() - 1 ? QObject::tr("Start Using ZunoOS")
                                                                                     : QObject::tr("Continue"));
        // One dot per step, the current one in the accent colour.
        const qreal dpr = 2;
        const int n = stack->count();
        QPixmap pm(QSize(n * 14, 10) * dpr);
        pm.setDevicePixelRatio(dpr);
        pm.fill(Qt::transparent);
        QPainter p(&pm);
        p.setRenderHint(QPainter::Antialiasing);
        p.setPen(Qt::NoPen);
        for (int k = 0; k < n; ++k) {
            p.setBrush(k == i ? accent() : (dark() ? QColor(255, 255, 255, 50) : QColor(0, 0, 0, 40)));
            p.drawEllipse(QRectF(k * 14 + 1, 1, 8, 8));
        }
        p.end();
        dots->setPixmap(pm);
    }

protected:
    void closeEvent(QCloseEvent *e) override {
        // Closed by the person (title bar): "not now", and it does not come
        // back. A restart for Light or Dark also closes the window; that one
        // is not spontaneous and must not end setup.
        if (e->spontaneous()) markDone();
        e->accept();
    }
};

}  // namespace

int runSetup(QApplication &app, int startStep) {
    app.setApplicationDisplayName(QObject::tr("Setup Assistant"));
    auto *w = new Assistant;
    w->setWindowTitle(QObject::tr("Welcome to ZunoOS"));
    w->setFixedSize(760, 580);
    auto *v = new QVBoxLayout(w);
    v->setContentsMargins(0, 0, 0, 0);
    v->setSpacing(0);
    v->addWidget(w->stack, 1);

    const QString name = firstName();
    w->stack->addWidget(message(logo(150), name.isEmpty() ? QObject::tr("Welcome") : QObject::tr("Welcome, %1").arg(name),
                                QObject::tr("Let’s set up a few things. It takes about a minute, and you can change "
                                            "all of it later in System Settings.")));
    if (hasWifi())
        if (Page *p = networkPage()) w->stack->addWidget(p);
    w->stack->addWidget(appearancePage());
    if (Page *p = dockPage()) w->stack->addWidget(p);
    w->stack->addWidget(message(logo(110), QObject::tr("You’re all set"),
                                QObject::tr("A few things worth knowing:"), tips()));

    // The bar at the bottom: step dots on the left, buttons on the right.
    auto *bar = new QWidget;
    bar->setObjectName("bar");
    bar->setAttribute(Qt::WA_StyledBackground);
    bar->setStyleSheet(QStringLiteral("#bar { background: %1; border-top: 1px solid %2; }")
                           .arg(dark() ? "#26262b" : "#ebebef", dark() ? "#3a3a40" : "#d9d9de"));
    auto *h = new QHBoxLayout(bar);
    h->setContentsMargins(22, 12, 22, 12);
    h->addWidget(w->dots);
    h->addStretch();
    w->back->setMinimumWidth(90);
    w->next->setMinimumWidth(140);
    w->next->setDefault(true);
    w->next->setStyleSheet(QStringLiteral("QPushButton { background: %1; color: white; border: none; border-radius: 6px; "
                                          "padding: 6px 16px; font-weight: 600; }")
                               .arg(accent().name()));
    h->addWidget(w->back);
    h->addWidget(w->next);
    v->addWidget(bar);

    QObject::connect(w->back, &QPushButton::clicked, w, [w] { w->go(w->stack->currentIndex() - 1); });
    QObject::connect(w->next, &QPushButton::clicked, w, [w] {
        if (w->stack->currentIndex() == w->stack->count() - 1) {
            markDone();
            w->close();
            return;
        }
        w->go(w->stack->currentIndex() + 1);
    });
    w->go(startStep);

    // Light or Dark restarts the window; it comes back on the same step.
    theme::restartOnAppearanceChange(app, [w] {
        return QStringList{"--setup", "--step", QString::number(w->stack->currentIndex())};
    });
    w->show();
    return app.exec();
}

}  // namespace zuno::settings
