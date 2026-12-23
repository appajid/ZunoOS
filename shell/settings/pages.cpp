// The Settings pages. Each returns nullptr when the service or hardware
// behind it is missing, so the sidebar never lists a page that cannot work.
#include "pages.hpp"

#include "apps.hpp"
#include "prefs.hpp"
#include "theme.hpp"

#include <QButtonGroup>
#include <QComboBox>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QDBusReply>
#include <QDBusVariant>
#include <QDir>
#include <QFile>
#include <QFileDialog>
#include <QFileInfo>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QImageReader>
#include <QLabel>
#include <QLineEdit>
#include <QPainter>
#include <QPainterPath>
#include <QProcess>
#include <QProcessEnvironment>
#include <QProgressBar>
#include <QSettings>
#include <QSlider>
#include <QStandardPaths>
#include <QStorageInfo>
#include <QSvgRenderer>
#include <QSysInfo>
#include <QToolButton>
#include <QVBoxLayout>

namespace zuno::settings {
namespace {

using namespace theme;

QSettings &appearance() {
    static QSettings s(appearanceFile(), QSettings::IniFormat);
    return s;
}
void setAppearance(const QString &key, const QVariant &v) {
    appearance().setValue(key, v);
    appearance().sync();   // the shell restarts when this file changes
    prefs::apply();        // window title bars follow Light or Dark
}

QString osRelease(const QString &key) {
    QFile f("/etc/os-release");
    if (!f.open(QIODevice::ReadOnly)) return {};
    for (const QByteArray &line : f.readAll().split('\n'))
        if (line.startsWith(key.toLatin1() + '=')) return QString::fromUtf8(line.mid(key.size() + 1)).remove('"');
    return {};
}

QString human(qint64 bytes) {
    const double gb = bytes / 1e9;
    return gb >= 10 ? QObject::tr("%1 GB").arg(qRound(gb)) : QObject::tr("%1 GB").arg(QString::number(gb, 'f', 1));
}

// A picture card for Light, Dark and Auto.
QToolButton *modeButton(const QString &label, int kind) {
    auto *b = new QToolButton;
    b->setCheckable(true);
    b->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
    b->setText(label);
    QPixmap pm(QSize(84, 56) * 2);
    pm.setDevicePixelRatio(2);
    pm.fill(Qt::transparent);
    {
        QPainter p(&pm);
        p.setRenderHint(QPainter::Antialiasing);
        auto win = [&](QRectF r, bool d) {
            QPainterPath path;
            path.addRoundedRect(r, 6, 6);
            p.fillPath(path, d ? QColor(40, 40, 46) : QColor(248, 248, 250));
            p.fillRect(QRectF(r.left() + 8, r.top() + 12, r.width() * 0.45, 4), d ? QColor(110, 110, 120) : QColor(200, 200, 208));
            p.fillRect(QRectF(r.left() + 8, r.top() + 20, r.width() * 0.3, 4), accent());
            p.setPen(QPen(QColor(0, 0, 0, 40), 1));
            p.drawPath(path);
        };
        if (kind == 2) {
            p.setClipRect(QRectF(0, 0, 42, 56));
            win(QRectF(2, 2, 80, 52), false);
            p.setClipRect(QRectF(42, 0, 42, 56));
            win(QRectF(2, 2, 80, 52), true);
        } else {
            win(QRectF(2, 2, 80, 52), kind == 1);
        }
    }
    b->setIcon(QIcon(pm));
    b->setIconSize({84, 56});
    b->setStyleSheet(QStringLiteral(
        "QToolButton { border: 2px solid transparent; border-radius: 9px; padding: 4px; }"
        "QToolButton:checked { border-color: %1; }").arg(accent().name()));
    return b;
}

QToolButton *swatch(const QColor &c, bool checked) {
    auto *b = new QToolButton;
    b->setCheckable(true);
    b->setChecked(checked);
    b->setFixedSize(26, 26);
    b->setCursor(Qt::PointingHandCursor);
    b->setStyleSheet(QStringLiteral(
        "QToolButton { background: %1; border-radius: 13px; border: 2px solid transparent; }"
        "QToolButton:checked { border: 3px solid %2; }").arg(c.name(), dark() ? "#1f1f23" : "#ffffff"));
    return b;
}

QSlider *slider(int lo, int hi, int value) {
    auto *s = new QSlider(Qt::Horizontal);
    s->setRange(lo, hi);
    s->setValue(value);
    s->setFixedWidth(220);
    return s;
}

}  // namespace

// ------------------------------------------------------------------ Appearance

Page *appearancePage() {
    auto *page = new Page(QObject::tr("Appearance"), Glyph::Appearance, QColor(0x3a, 0x3a, 0x42));
    auto *g = page->group();

    auto *modes = new QWidget;
    auto *mh = new QHBoxLayout(modes);
    mh->setContentsMargins(0, 0, 0, 0);
    auto *group = new QButtonGroup(modes);
    const QString mode = appearance().value("mode", "light").toString();
    const QStringList keys{"light", "dark", "auto"};
    const QStringList labels{QObject::tr("Light"), QObject::tr("Dark"), QObject::tr("Auto")};
    for (int i = 0; i < 3; ++i) {
        // Auto needs a portal that reports the colour scheme.
        auto *b = modeButton(labels[i], i);
        b->setChecked(mode == keys[i]);
        group->addButton(b, i);
        mh->addWidget(b);
    }
    QObject::connect(group, &QButtonGroup::idClicked, modes, [keys](int id) {
        setAppearance("mode", keys[id]);
        // The desktop picture switches to its night partner in Dark mode.
        QProcess::execute("pkill", {"-x", "swaybg"});
        QProcess wp;
        auto env = QProcessEnvironment::systemEnvironment();
        if (keys[id] != "auto") env.insert("ZUNO_DARK", keys[id] == "dark" ? "1" : "0");
        else env.remove("ZUNO_DARK");
        wp.setProcessEnvironment(env);
        wp.setProgram("zuno-wallpaper");
        wp.startDetached();
    });
    g->row(QObject::tr("Appearance"), modes);

    auto *colors = new QWidget;
    auto *ch = new QHBoxLayout(colors);
    ch->setContentsMargins(0, 0, 0, 0);
    ch->setSpacing(8);
    auto *cg = new QButtonGroup(colors);
    const QList<QColor> choices = accentChoices();
    for (int i = 0; i < choices.size(); ++i) {
        auto *b = swatch(choices[i], choices[i] == accent());
        cg->addButton(b, i);
        ch->addWidget(b);
    }
    QObject::connect(cg, &QButtonGroup::idClicked, colors,
                     [choices](int id) { setAppearance("accent", choices[id].name()); });
    g->row(QObject::tr("Accent colour"), colors);

    // Desktop picture
    auto *wg = page->group(QObject::tr("Wallpaper"));
    auto *grid = new QWidget;
    auto *gl = new QGridLayout(grid);
    gl->setContentsMargins(0, 6, 0, 6);
    gl->setSpacing(10);
    const QString conf = prefs::configDir() + "/wallpaper";
    QString current;
    if (QFile f(conf); f.open(QIODevice::ReadOnly)) current = QString::fromUtf8(f.readAll()).trimmed();
    QStringList pictures;
    for (const QString &dir : QStandardPaths::locateAll(QStandardPaths::GenericDataLocation, "zunoos/wallpapers",
                                                        QStandardPaths::LocateDirectory))
        for (const QFileInfo &fi : QDir(dir).entryInfoList({"*.jpg", "*.png"}, QDir::Files, QDir::Name))
            if (!fi.fileName().startsWith("default") && !fi.fileName().contains("thumb")) pictures << fi.filePath();
    auto *pg = new QButtonGroup(grid);
    auto setWallpaper = [conf](const QString &path) {
        QDir().mkpath(QFileInfo(conf).path());
        QFile f(conf);
        if (f.open(QIODevice::WriteOnly)) f.write(path.toUtf8() + '\n');
        f.close();
        // swaybg draws the picture; start it again with the new one.
        QProcess::execute("pkill", {"-x", "swaybg"});
        QProcess::startDetached("zuno-wallpaper", {});
    };
    int n = 0;
    for (const QString &pic : pictures) {
        auto *b = new QToolButton;
        b->setCheckable(true);
        b->setChecked(pic == current);
        QImageReader r(pic);
        r.setScaledSize(QSize(144, 90) * 2);
        QPixmap pm = QPixmap::fromImage(r.read());
        pm.setDevicePixelRatio(2);
        b->setIcon(QIcon(pm));
        b->setIconSize({144, 90});
        b->setStyleSheet(QStringLiteral("QToolButton { border: 3px solid transparent; border-radius: 8px; padding: 0; }"
                                        "QToolButton:checked { border-color: %1; }").arg(accent().name()));
        pg->addButton(b, n);
        gl->addWidget(b, n / 3, n % 3);
        QObject::connect(b, &QToolButton::clicked, b, [setWallpaper, pic] { setWallpaper(pic); });
        ++n;
    }
    auto *choose = new QToolButton;
    choose->setText(QObject::tr("Choose a picture…"));
    QObject::connect(choose, &QToolButton::clicked, choose, [setWallpaper, choose] {
        const QString f = QFileDialog::getOpenFileName(choose, QObject::tr("Choose a picture"),
                                                       QStandardPaths::writableLocation(QStandardPaths::PicturesLocation),
                                                       QObject::tr("Pictures (*.jpg *.jpeg *.png *.webp)"));
        if (!f.isEmpty()) setWallpaper(f);
    });
    gl->addWidget(choose, n / 3 + 1, 0, 1, 3, Qt::AlignLeft);
    wg->addWidget(grid);
    return page;
}

// ------------------------------------------------------------------ Desktop & Dock

Page *dockPage() {
    if (!findApp("zuno-dock") && QStandardPaths::findExecutable("zuno-dock").isEmpty()) return nullptr;
    auto *page = new Page(QObject::tr("Desktop & Dock"), Glyph::Dock, QColor(0x2c, 0x2c, 0x34));
    auto *g = page->group(QObject::tr("Dock"));
    auto *size = slider(32, 80, dockIcon());
    QObject::connect(size, &QSlider::sliderReleased, size, [size] { setAppearance("Dock/size", size->value()); });
    g->row(QObject::tr("Size"), size);
    auto *mag = new Switch;
    mag->setChecked(appearance().value("Dock/magnify", true).toBool());
    QObject::connect(mag, &Switch::toggled, mag, [](bool on) { setAppearance("Dock/magnify", on); });
    g->row(QObject::tr("Magnification"), mag, QObject::tr("Icons grow as the pointer passes over them."));
    page->note(QObject::tr("To keep an app in the Dock, right-click its icon and choose Keep in Dock."));
    return page;
}

// ------------------------------------------------------------------ Displays

Page *displaysPage() {
    const auto outs = prefs::outputs();
    if (outs.isEmpty()) return nullptr;   // wlr-randr missing or no display
    auto *page = new Page(QObject::tr("Displays"), Glyph::Display, QColor(0x1f, 0x6f, 0xe0));
    for (const prefs::Output &o : outs) {
        auto *g = page->group(o.description.isEmpty() ? o.name : o.description);
        auto *res = new QComboBox;
        QStringList seen;
        for (const prefs::Mode &m : o.modes) {
            const QString key = m.hz > 0 ? QStringLiteral("%1x%2@%3Hz").arg(m.w).arg(m.h).arg(m.hz, 0, 'f', 3)
                                         : QStringLiteral("%1x%2").arg(m.w).arg(m.h);
            QString text = QStringLiteral("%1 × %2").arg(m.w).arg(m.h);
            if (m.hz > 0) text += QStringLiteral("  ·  %1 Hz").arg(qRound(m.hz));
            if (m.preferred) text += QObject::tr("  (recommended)");
            if (seen.contains(text)) continue;
            seen << text;
            res->addItem(text, key);
            if (m.current) res->setCurrentIndex(res->count() - 1);
        }
        const QString name = o.name;
        QObject::connect(res, &QComboBox::activated, res, [res, name] {
            prefs::setOutput(name, res->currentData().toString(), 0);
        });
        if (res->count()) g->row(QObject::tr("Resolution"), res);
        else delete res;
        auto *scale = new QComboBox;
        for (double s : {1.0, 1.25, 1.5, 1.75, 2.0}) {
            scale->addItem(QStringLiteral("%1%").arg(qRound(s * 100)), s);
            if (qAbs(s - o.scale) < 0.01) scale->setCurrentIndex(scale->count() - 1);
        }
        QObject::connect(scale, &QComboBox::activated, scale, [scale, name] {
            prefs::setOutput(name, {}, scale->currentData().toDouble());
        });
        g->row(QObject::tr("Size of text and objects"), scale, QObject::tr("Larger makes everything easier to read."));
    }
    return page;
}

// ------------------------------------------------------------------ Keyboard

Page *keyboardPage() {
    auto *page = new Page(QObject::tr("Keyboard"), Glyph::Keyboard, QColor(0x6e, 0x6e, 0x78));
    auto *g = page->group();
    auto *rate = slider(10, 60, prefs::input("repeatRate", 25).toInt());
    QObject::connect(rate, &QSlider::sliderReleased, rate, [rate] { prefs::setInput("repeatRate", rate->value()); });
    g->row(QObject::tr("Key repeat rate"), rate);
    auto *delay = slider(150, 1000, prefs::input("repeatDelay", 600).toInt());
    delay->setInvertedAppearance(true);   // right means a shorter wait, as on macOS
    QObject::connect(delay, &QSlider::sliderReleased, delay, [delay] { prefs::setInput("repeatDelay", delay->value()); });
    g->row(QObject::tr("Delay until repeat"), delay);

    auto *lg = page->group(QObject::tr("Text input"));
    auto *layout = new QComboBox;
    // Layouts from the X keyboard database, most used in India first.
    QList<std::pair<QString, QString>> all;
    if (QFile f("/usr/share/X11/xkb/rules/evdev.lst"); f.open(QIODevice::ReadOnly)) {
        bool in = false;
        for (const QByteArray &raw : f.readAll().split('\n')) {
            const QString line = QString::fromUtf8(raw);
            if (line.startsWith("! ")) { in = line == "! layout"; continue; }
            const QString t = line.simplified();   // "us English (US)"
            if (in && !t.isEmpty()) all << std::pair{t.section(' ', 0, 0), t.section(' ', 1)};
        }
    }
    const QStringList first{"us", "in", "gb"};
    std::stable_sort(all.begin(), all.end(), [&](auto &a, auto &b) {
        const int ia = first.indexOf(a.first), ib = first.indexOf(b.first);
        if ((ia >= 0) != (ib >= 0)) return ia >= 0;
        if (ia >= 0) return ia < ib;
        return QString::localeAwareCompare(a.second, b.second) < 0;
    });
    const QString cur = prefs::input("layout", "us").toString();
    for (auto &[code, name] : all) {
        layout->addItem(name, code);
        if (code == cur) layout->setCurrentIndex(layout->count() - 1);
    }
    if (!layout->count()) return page;   // no layout list: only the repeat settings
    layout->setMaxVisibleItems(16);
    QObject::connect(layout, &QComboBox::activated, layout, [layout] { prefs::setInput("layout", layout->currentData()); });
    lg->row(QObject::tr("Keyboard layout"), layout);
    page->note(QObject::tr("Indian scripts, such as Telugu and Hindi, are typed with an input method; it arrives in a later version."));
    return page;
}

// ------------------------------------------------------------------ Mouse & Touchpad

Page *mousePage() {
    auto *page = new Page(QObject::tr("Mouse & Touchpad"), Glyph::Mouse, QColor(0x6e, 0x6e, 0x78));
    auto *m = page->group(QObject::tr("Mouse"));
    auto *ms = slider(-100, 100, qRound(prefs::input("mouseSpeed", 0.0).toDouble() * 100));
    QObject::connect(ms, &QSlider::sliderReleased, ms, [ms] { prefs::setInput("mouseSpeed", ms->value() / 100.0); });
    m->row(QObject::tr("Pointer speed"), ms);
    auto *mn = new Switch;
    mn->setChecked(prefs::input("mouseNatural", false).toBool());
    QObject::connect(mn, &Switch::toggled, mn, [](bool on) { prefs::setInput("mouseNatural", on); });
    m->row(QObject::tr("Natural scrolling"), mn, QObject::tr("Content moves with your fingers."));

    auto *t = page->group(QObject::tr("Touchpad"));
    auto *ts = slider(-100, 100, qRound(prefs::input("touchpadSpeed", 0.0).toDouble() * 100));
    QObject::connect(ts, &QSlider::sliderReleased, ts, [ts] { prefs::setInput("touchpadSpeed", ts->value() / 100.0); });
    t->row(QObject::tr("Pointer speed"), ts);
    auto *tap = new Switch;
    tap->setChecked(prefs::input("tapToClick", true).toBool());
    QObject::connect(tap, &Switch::toggled, tap, [](bool on) { prefs::setInput("tapToClick", on); });
    t->row(QObject::tr("Tap to click"), tap);
    auto *tn = new Switch;
    tn->setChecked(prefs::input("touchpadNatural", true).toBool());
    QObject::connect(tn, &Switch::toggled, tn, [](bool on) { prefs::setInput("touchpadNatural", on); });
    t->row(QObject::tr("Natural scrolling"), tn, QObject::tr("Content moves with your fingers."));
    return page;
}

// ------------------------------------------------------------------ Notifications

Page *notificationsPage() {
    const QString svc = "org.zunoos.Notifications1", path = "/org/freedesktop/Notifications";
    QDBusInterface props(svc, path, "org.freedesktop.DBus.Properties");
    QDBusReply<QDBusVariant> r = props.call("Get", svc, "DoNotDisturb");
    if (!r.isValid()) return nullptr;
    auto *page = new Page(QObject::tr("Notifications"), Glyph::Bell, QColor(0xe5, 0x3c, 0x3c));
    auto *g = page->group();
    auto *dnd = new Switch;
    dnd->setChecked(r.value().variant().toBool());
    QObject::connect(dnd, &Switch::toggled, dnd, [svc, path](bool on) {
        QDBusInterface p(svc, path, "org.freedesktop.DBus.Properties");
        p.call("Set", svc, "DoNotDisturb", QVariant::fromValue(QDBusVariant(on)));
    });
    g->row(QObject::tr("Do Not Disturb"), dnd, QObject::tr("Hide notifications, except urgent ones such as a low battery."));
    return page;
}

// ------------------------------------------------------------------ Storage

Page *storagePage() {
    auto *page = new Page(QObject::tr("Storage"), Glyph::Disk, QColor(0x8e, 0x8e, 0x93));
    // On an installed system the image is read-only and personal data lives
    // on the encrypted data partition (/state); on others, show the home disk.
    QList<std::pair<QString, QString>> volumes;
    if (QStorageInfo("/state").isValid() && QStorageInfo("/state").rootPath() == "/state")
        volumes << std::pair{QObject::tr("Your files and apps"), QString("/state")};
    else
        volumes << std::pair{QObject::tr("This disk"), QDir::homePath()};
    for (auto &[label, path] : volumes) {
        QStorageInfo s(path);
        auto *g = page->group(label);
        auto *bar = new QProgressBar;
        bar->setRange(0, 1000);
        const qint64 used = s.bytesTotal() - s.bytesAvailable();
        bar->setValue(s.bytesTotal() ? int(used * 1000 / s.bytesTotal()) : 0);
        bar->setTextVisible(false);
        bar->setFixedHeight(10);
        bar->setStyleSheet(QStringLiteral("QProgressBar { background: %1; border: none; border-radius: 5px; }"
                                          "QProgressBar::chunk { background: %2; border-radius: 5px; }")
                               .arg(dark() ? "#3a3a40" : "#e6e6eb", accent().name()));
        auto *box = new QWidget;
        auto *v = new QVBoxLayout(box);
        v->setContentsMargins(0, 10, 0, 10);
        v->addWidget(new QLabel(QObject::tr("%1 available of %2").arg(human(s.bytesAvailable()), human(s.bytesTotal()))));
        v->addWidget(bar);
        g->addWidget(box);
    }
    return page;
}

// ------------------------------------------------------------------ About

Page *aboutPage() {
    auto *page = new Page(QObject::tr("About"), Glyph::Info, QColor(0x8e, 0x8e, 0x93));
    auto *head = page->group();
    auto *hero = new QWidget;
    auto *hv = new QVBoxLayout(hero);
    hv->setContentsMargins(0, 18, 0, 18);
    auto *logo = new QLabel;
    logo->setPixmap(App{.id = "about", .iconName = "zuno-welcome"}.tile(96, logo->devicePixelRatioF()));
    logo->setAlignment(Qt::AlignCenter);
    hv->addWidget(logo);
    auto *name = new QLabel(osRelease("NAME").isEmpty() ? QStringLiteral("ZunoOS") : osRelease("NAME"));
    name->setFont(uiFont(22, QFont::Bold));
    name->setAlignment(Qt::AlignCenter);
    hv->addWidget(name);
    QString version = osRelease("IMAGE_VERSION");
    if (version.isEmpty()) version = osRelease("VERSION_ID");
    auto *ver = secondary(QObject::tr("Version %1").arg(version));
    ver->setAlignment(Qt::AlignCenter);
    hv->addWidget(ver);
    head->addWidget(hero);

    auto *g = page->group();
    // Computer name: editable through systemd-hostnamed where it runs.
    QDBusInterface host("org.freedesktop.hostname1", "/org/freedesktop/hostname1", "org.freedesktop.hostname1",
                        QDBusConnection::systemBus());
    if (host.isValid()) {
        auto *edit = new QLineEdit(QSysInfo::machineHostName());
        edit->setFixedWidth(220);
        QObject::connect(edit, &QLineEdit::editingFinished, edit, [edit] {
            const QString n = edit->text().trimmed();
            if (n.isEmpty() || n == QSysInfo::machineHostName()) return;
            QDBusInterface h("org.freedesktop.hostname1", "/org/freedesktop/hostname1", "org.freedesktop.hostname1",
                             QDBusConnection::systemBus());
            h.call("SetStaticHostname", n, true);
        });
        g->row(QObject::tr("Name"), edit);
    } else {
        g->row(QObject::tr("Name"), new QLabel(QSysInfo::machineHostName()));
    }
    QString cpu = QSysInfo::currentCpuArchitecture();
    if (QFile f("/proc/cpuinfo"); f.open(QIODevice::ReadOnly))
        for (const QByteArray &line : f.readAll().split('\n'))
            if (line.startsWith("model name")) { cpu = QString::fromUtf8(line).section(':', 1).simplified(); break; }
    g->row(QObject::tr("Processor"), new QLabel(cpu));
    if (QFile f("/proc/meminfo"); f.open(QIODevice::ReadOnly)) {
        const double kb = f.readLine().simplified().split(' ').value(1).toDouble();
        g->row(QObject::tr("Memory"), new QLabel(QObject::tr("%1 GB").arg(QString::number(kb / 1024 / 1024, 'f', 1))));
    }
    g->row(QObject::tr("Architecture"), new QLabel(QSysInfo::currentCpuArchitecture()));
    g->row(QObject::tr("Kernel"), new QLabel(QSysInfo::kernelVersion()));
    return page;
}

QList<Page *> allPages() {
    QList<Page *> out;
    for (auto make : {networkPage, bluetoothPage, notificationsPage, soundPage, appearancePage, dockPage,
                      displaysPage, keyboardPage, mousePage, printersPage, powerPage, regionPage, dateTimePage, accessibilityPage, privacyPage, usersPage, softwareUpdatePage, backupPage, storagePage, aboutPage})
        if (Page *p = make()) out << p;
    return out;
}

}  // namespace zuno::settings
