#include "menubar.hpp"

#include "apps.hpp"
#include "controlcentre.hpp"
#include "status.hpp"
#include "theme.hpp"
#include "toplevels.hpp"

#include <QApplication>
#include <QDateTime>
#include <QDBusInterface>
#include <QDBusReply>
#include <QDialog>
#include <QFile>
#include <QHBoxLayout>
#include <QLabel>
#include <QMenu>
#include <QSettings>
#include <QMessageBox>
#include <QPainter>
#include <QProcess>
#include <QStandardPaths>
#include <QSvgRenderer>
#include <QSysInfo>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>

namespace zuno {
namespace {

QIcon symbolIcon() {
    // Render the ribbon symbol into a square icon at several sizes.
    QIcon icon;
    QSvgRenderer svg(QStringLiteral(":/zuno/symbol.svg"));
    svg.setViewBox(QRectF(380, 200, 520, 400));   // crop to the ribbons
    for (int s : {16, 18, 32, 36, 64, 128}) {
        QPixmap pm(s, s);
        pm.fill(Qt::transparent);
        QPainter p(&pm);
        const QSizeF d = svg.defaultSize();
        const double scale = s / qMax(d.width(), d.height());
        const QSizeF out = d * scale;
        svg.render(&p, QRectF((s - out.width()) / 2, (s - out.height()) / 2, out.width(), out.height()));
        icon.addPixmap(pm);
    }
    return icon;
}

QToolButton *barButton(QWidget *parent) {
    auto *b = new QToolButton(parent);
    b->setAutoRaise(true);
    b->setPopupMode(QToolButton::InstantPopup);
    b->setToolButtonStyle(Qt::ToolButtonTextOnly);
    b->setFixedHeight(theme::kMenuBarHeight - 4);
    b->setStyleSheet(QStringLiteral(
        "QToolButton { border: none; border-radius: 5px; padding: 0 8px; color: %1; }"
        "QToolButton:hover, QToolButton:pressed, QToolButton:open { background: %2; }"
        "QToolButton::menu-indicator { image: none; width: 0; }")
        .arg(theme::text().name(), theme::dark() ? "rgba(255,255,255,40)" : "rgba(0,0,0,28)"));
    return b;
}

QString osRelease(const QString &key) {
    QFile f("/etc/os-release");
    if (!f.open(QIODevice::ReadOnly)) return {};
    for (const QByteArray &line : f.readAll().split('\n'))
        if (line.startsWith(key.toLatin1() + '='))
            return QString::fromUtf8(line.mid(key.size() + 1)).remove('"');
    return {};
}

QString cpuName() {
    QFile f("/proc/cpuinfo");
    if (f.open(QIODevice::ReadOnly))
        for (const QByteArray &line : f.readAll().split('\n'))
            if (line.startsWith("model name"))
                return QString::fromUtf8(line).section(QLatin1Char(':'), 1).simplified();
    return QSysInfo::currentCpuArchitecture();
}

QString memory() {
    QFile f("/proc/meminfo");
    if (f.open(QIODevice::ReadOnly)) {
        const QByteArray first = f.readLine();   // MemTotal:  8000000 kB
        const double kb = first.simplified().split(' ').value(1).toDouble();
        return QObject::tr("%1 GB").arg(QString::number(kb / 1024 / 1024, 'f', 1));
    }
    return {};
}

}  // namespace

MenuBar::MenuBar(QWidget *parent) : QWidget(parent), toplevels(new Toplevels) {
    toplevels->setParent(this);
    auto *row = new QHBoxLayout(this);
    row->setContentsMargins(8, 2, 10, 2);
    row->setSpacing(2);

    auto *zuno = barButton(this);
    zuno->setToolButtonStyle(Qt::ToolButtonIconOnly);
    zuno->setIcon(symbolIcon());
    zuno->setIconSize({18, 18});
    zuno->setToolTip(tr("ZunoOS"));
    zuno->setMenu(buildZunoMenu());
    row->addWidget(zuno);

    appButton = barButton(this);
    appButton->setFont(theme::uiFont(13, QFont::Bold));
    appMenu = new QMenu(this);
    connect(appMenu, &QMenu::aboutToShow, this, &MenuBar::fillAppMenu);
    appButton->setMenu(appMenu);
    row->addWidget(appButton);
    row->addStretch(1);

    row->addWidget(new NetworkItem(this));
    row->addWidget(new BatteryItem(this));

    // Control Centre: quick settings, as on macOS.
    auto *cc = new ControlCentre(this);
    auto *ccButton = barButton(this);
    ccButton->setToolButtonStyle(Qt::ToolButtonIconOnly);
    ccButton->setToolTip(tr("Control Centre"));
    {
        QIcon icon;
        for (int px : {16, 32}) {
            QPixmap pm(px, px);
            pm.fill(Qt::transparent);
            QPainter p(&pm);
            drawGlyph(p, QRectF(0, 0, px, px), Glyph::Switches, theme::text());
            icon.addPixmap(pm);
        }
        ccButton->setIcon(icon);
        ccButton->setIconSize({16, 16});
    }
    connect(ccButton, &QToolButton::clicked, this, [cc, ccButton] {
        if (cc->isVisible()) cc->hide();
        else cc->popup(ccButton->mapToGlobal(QPoint(ccButton->width(), ccButton->height() + 4)));
    });
    row->addWidget(ccButton);

    clock = new QLabel(this);
    clock->setFont(theme::uiFont(13));
    clock->setContentsMargins(8, 0, 0, 0);
    QPalette pal = clock->palette();
    pal.setColor(QPalette::WindowText, theme::text());
    clock->setPalette(pal);
    row->addWidget(clock);

    connect(toplevels, &Toplevels::windowsChanged, this, &MenuBar::updateActiveApp);
    updateActiveApp();
    updateClock();
}

QMenu *MenuBar::buildZunoMenu() {
    auto *m = new QMenu(this);
    m->addAction(tr("About This Computer"), this, &MenuBar::showAbout);
    m->addSeparator();
    // Only offer apps that are installed.
    for (const auto &[id, label] : {std::pair{"zuno-settings", tr("System Settings…")},
                                    std::pair{"zuno-appcenter", tr("App Center…")}}) {
        if (auto app = findApp(id)) {
            const App a = *app;
            m->addAction(label, this, [a] { a.launch(); });
        }
    }
    m->addSeparator();

    QDBusInterface login("org.freedesktop.login1", "/org/freedesktop/login1",
                         "org.freedesktop.login1.Manager", QDBusConnection::systemBus());
    auto can = [&](const char *method) {
        QDBusReply<QString> r = login.call(method);
        return r.isValid() && (r.value() == "yes" || r.value() == "challenge");
    };
    if (can("CanSuspend"))
        m->addAction(tr("Sleep"), this, [this] { power("Suspend", {}); });
    if (can("CanReboot"))
        m->addAction(tr("Restart…"), this, [this] {
            power("Reboot", tr("Are you sure you want to restart your computer now?"));
        });
    if (can("CanPowerOff"))
        m->addAction(tr("Shut Down…"), this, [this] {
            power("PowerOff", tr("Are you sure you want to shut down your computer now?"));
        });
    m->addSeparator();
    if (!QStandardPaths::findExecutable("zuno-lock").isEmpty())
        m->addAction(tr("Lock Screen"), this, [] { QProcess::startDetached("zuno-lock", {}); });
    const QString user = qEnvironmentVariable("USER");
    m->addAction(tr("Log Out %1…").arg(user), this, [this] {
        if (QMessageBox::question(this, tr("Log Out"),
                                  tr("Are you sure you want to quit all apps and log out now?")) ==
            QMessageBox::Yes)
            QProcess::startDetached("labwc", {"--exit"});
    });
    return m;
}

void MenuBar::power(const QString &method, const QString &question) {
    if (!question.isEmpty() &&
        QMessageBox::question(this, tr("ZunoOS"), question) != QMessageBox::Yes)
        return;
    QDBusInterface login("org.freedesktop.login1", "/org/freedesktop/login1",
                         "org.freedesktop.login1.Manager", QDBusConnection::systemBus());
    QDBusMessage r = login.call(method, true);
    if (r.type() == QDBusMessage::ErrorMessage)
        QMessageBox::warning(this, tr("ZunoOS"), r.errorMessage());
}

void MenuBar::showAbout() {
    auto *d = new QDialog(this);
    d->setAttribute(Qt::WA_DeleteOnClose);
    d->setWindowTitle(tr("About This Computer"));
    auto *col = new QVBoxLayout(d);
    col->setContentsMargins(36, 28, 36, 28);
    col->setSpacing(6);
    auto *logo = new QLabel(d);
    logo->setPixmap(symbolIcon().pixmap(128, 128));
    logo->setAlignment(Qt::AlignCenter);
    col->addWidget(logo);
    auto *name = new QLabel(osRelease("NAME").isEmpty() ? "ZunoOS" : osRelease("NAME"), d);
    name->setFont(theme::uiFont(24, QFont::Bold));
    name->setAlignment(Qt::AlignCenter);
    col->addWidget(name);
    QString version = osRelease("IMAGE_VERSION");
    if (version.isEmpty()) version = osRelease("VERSION");
    auto *ver = new QLabel(tr("Version %1").arg(version), d);
    ver->setAlignment(Qt::AlignCenter);
    col->addWidget(ver);
    col->addSpacing(14);
    const QList<std::pair<QString, QString>> rows = {
        {tr("Processor"), cpuName()},
        {tr("Memory"), memory()},
        {tr("Architecture"), QSysInfo::currentCpuArchitecture()},
        {tr("Kernel"), QSysInfo::kernelVersion()},
    };
    for (const auto &[k, v] : rows) {
        auto *l = new QLabel(QStringLiteral("<span style='color:%1'>%2</span>&nbsp;&nbsp;%3")
                                 .arg(theme::secondaryText().name(), k.toHtmlEscaped(), v.toHtmlEscaped()), d);
        l->setAlignment(Qt::AlignCenter);
        l->setTextInteractionFlags(Qt::TextSelectableByMouse);
        col->addWidget(l);
    }
    d->show();
}

void MenuBar::updateActiveApp() {
    Toplevel *active = toplevels->active();
    if (active) lastActive = active;
    else if (QApplication::activeWindow() || QApplication::activePopupWidget()) active = lastActive;
    if (!active) {
        currentAppId.clear();
        appButton->setText(tr("Desktop"));
        appButton->setEnabled(false);
        return;
    }
    currentAppId = active->appId;
    const auto app = appForWindow(currentAppId);
    appButton->setText(app ? app->name : currentAppId);
    appButton->setEnabled(true);
}

void MenuBar::fillAppMenu() {
    appMenu->clear();
    if (currentAppId.isEmpty()) return;
    const QString name = appButton->text();
    const QString appId = currentAppId;
    auto windowsOf = [this, appId] {
        QList<Toplevel *> out;
        for (Toplevel *t : toplevels->windows())
            if (t->appId == appId) out << t;
        return out;
    };
    appMenu->addAction(tr("Hide %1").arg(name), this, [windowsOf] {
        for (Toplevel *t : windowsOf()) t->minimize();
    });
    appMenu->addSeparator();
    appMenu->addAction(tr("Quit %1").arg(name), this, [windowsOf] {
        for (Toplevel *t : windowsOf()) t->requestClose();
    });
}

void MenuBar::updateClock() {
    const QDateTime now = QDateTime::currentDateTime();
    const QLocale loc;
    QString fmt = loc.timeFormat(QLocale::ShortFormat);
    fmt.remove(QStringLiteral(":ss"));    // the C locale's short format has seconds
    // Settings > Date & Time can choose a 12- or 24-hour clock.
    const QVariant h24 = QSettings(theme::appearanceFile(), QSettings::IniFormat).value("Clock/hours24");
    if (h24.isValid()) fmt = h24.toBool() ? QStringLiteral("HH:mm") : QStringLiteral("h:mm AP");
    clock->setText(loc.toString(now, "ddd d MMM") + "  " + loc.toString(now.time(), fmt));
    const int msToNextMinute = 60000 - (now.time().second() * 1000 + now.time().msec()) + 50;
    QTimer::singleShot(msToNextMinute, this, &MenuBar::updateClock);
}

void MenuBar::paintEvent(QPaintEvent *) {
    QPainter p(this);
    p.fillRect(rect(), theme::barBackground());
    p.setPen(theme::dark() ? QColor(0, 0, 0, 90) : QColor(0, 0, 0, 25));
    p.drawLine(0, height() - 1, width(), height() - 1);
}

}  // namespace zuno
