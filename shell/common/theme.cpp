#include "theme.hpp"

#include <QApplication>
#include <QDir>
#include <QFileInfo>
#include <QFileSystemWatcher>
#include <QProcess>
#include <QSettings>
#include <QStandardPaths>
#include <QTimer>
#include <QDBusInterface>
#include <QDBusReply>
#include <QDBusVariant>
#include <QIcon>
#include <QPalette>
#include <QtMath>

// Resources in a static library must be registered by hand.
static void initShellResources() { Q_INIT_RESOURCE(shell); }

namespace zuno::theme {

QString appearanceFile() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos/appearance.conf";
}

namespace {
QSettings &conf() {
    static QSettings s(appearanceFile(), QSettings::IniFormat);
    return s;
}
bool portalDark() {
    QDBusInterface portal("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                          "org.freedesktop.portal.Settings");
    if (!portal.isValid()) return false;
    QDBusReply<QDBusVariant> r = portal.call("Read", "org.freedesktop.appearance", "color-scheme");
    if (!r.isValid()) return false;
    QVariant v = r.value().variant();
    if (v.canConvert<QDBusVariant>()) v = v.value<QDBusVariant>().variant();
    return v.toUInt() == 1;
}
}  // namespace

bool dark() {
    static int cached = -1;
    if (cached >= 0) return cached;
    if (qEnvironmentVariableIsSet("ZUNO_DARK")) return cached = qEnvironmentVariableIntValue("ZUNO_DARK") != 0;
    const QString mode = conf().value("mode", "light").toString();
    cached = mode == "dark" || (mode == "auto" && portalDark());
    return cached;
}

int dockIcon() { return qBound(32, conf().value("Dock/size", 48).toInt(), 80); }
int dockIconMax() {
    // Accessibility > Reduce motion turns the Dock's magnification off.
    const bool magnify = conf().value("Dock/magnify", true).toBool() && !conf().value("Accessibility/reduceMotion", false).toBool();
    return magnify ? qMin(dockIcon() * 3 / 2, 112) : dockIcon();
}

QList<QColor> accentChoices() {
    return {QColor(0x34, 0x40, 0xFF), QColor(0x70, 0x32, 0xFF), QColor(0xE1, 0x00, 0xC8), QColor(0xFF, 0x65, 0x30),
            QColor(0xFB, 0xB0, 0x00), QColor(0x18, 0xB0, 0x8A), QColor(0x00, 0x8C, 0xFF), QColor(0x8E, 0x8E, 0x93)};
}

void restartOnAppearanceChange(QApplication &app, std::function<QStringList()> argsFn) {
    const QString file = appearanceFile();
    QDir().mkpath(QFileInfo(file).path());
    auto *w = new QFileSystemWatcher(&app);
    w->addPath(QFileInfo(file).path());   // the file may not exist yet, or be replaced
    if (QFileInfo::exists(file)) w->addPath(file);
    const QByteArray before = [&] { QFile f(file); return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray(); }();
    auto check = [&app, file, before, argsFn] {
        // One save can bring several change notices; restart only once, or
        // each notice would start another copy (four Docks, stacked).
        static bool restarting = false;
        if (restarting) return;
        QFile f(file);
        const QByteArray now = f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
        if (now == before) return;
        restarting = true;
        // Start the new copy once this one has gone: Spotlight and the
        // notification service allow only one copy at a time.
        QStringList args{"-c", "sleep 0.5; exec \"$0\" \"$@\"", QApplication::applicationFilePath()};
        args << (argsFn ? argsFn() : QApplication::arguments().mid(1));
        QProcess::startDetached("/bin/sh", args);
        app.quit();
    };
    // Settings writes the file in one go; wait a moment so the write is complete.
    QObject::connect(w, &QFileSystemWatcher::directoryChanged, &app, [check] { QTimer::singleShot(150, check); });
    QObject::connect(w, &QFileSystemWatcher::fileChanged, &app, [check] { QTimer::singleShot(150, check); });
}

QColor barBackground() { return dark() ? QColor(30, 30, 34, 200) : QColor(246, 246, 248, 210); }
QColor dockBackground() { return dark() ? QColor(40, 40, 46, 170) : QColor(250, 250, 252, 150); }
QColor dockBorder() { return dark() ? QColor(255, 255, 255, 40) : QColor(255, 255, 255, 120); }
QColor text() { return dark() ? QColor(240, 240, 245) : QColor(22, 22, 26); }
QColor secondaryText() { return dark() ? QColor(170, 170, 180) : QColor(100, 100, 110); }
QColor accent() {
    const QColor c(conf().value("accent", "#3440ff").toString());
    return c.isValid() ? c : QColor(0x34, 0x40, 0xFF);   // blue from the ZunoOS symbol
}

QFont uiFont(int px, int weight) {
    // Accessibility > Text size: 100, 115, 130 or 150 per cent.
    static const int scale = qBound(100, conf().value("Accessibility/textScale", 100).toInt(), 150);
    QFont f("Inter");
    f.setPixelSize(qRound(px * scale / 100.0));
    f.setWeight(QFont::Weight(weight));
    f.setHintingPreference(QFont::PreferNoHinting);
    return f;
}

QPainterPath squircle(const QRectF &r) {
    constexpr double n = 5.0;
    QPainterPath p;
    const QPointF c = r.center();
    for (int i = 0; i < 96; ++i) {
        const double t = 2 * M_PI * i / 96;
        const double co = qCos(t), si = qSin(t);
        const QPointF pt(c.x() + r.width() / 2 * std::copysign(std::pow(std::abs(co), 2 / n), co),
                         c.y() + r.height() / 2 * std::copysign(std::pow(std::abs(si), 2 / n), si));
        if (i == 0) p.moveTo(pt);
        else p.lineTo(pt);
    }
    p.closeSubpath();
    return p;
}

void apply(QApplication &app) {
    initShellResources();
    // The shell uses the system icon theme; without a platform theme Qt
    // falls back to hicolor, which has almost no app icons.
    if (QIcon::themeName().isEmpty() || QIcon::themeName() == "hicolor")
        QIcon::setThemeName(qEnvironmentVariable("ZUNO_ICON_THEME", "ZunoOS"));
    app.setFont(uiFont(13));
    app.setStyle("Fusion");
    QPalette p = app.palette();
    const bool d = dark();
    p.setColor(QPalette::Window, d ? QColor(44, 44, 50) : QColor(248, 248, 250));
    p.setColor(QPalette::WindowText, text());
    p.setColor(QPalette::Base, d ? QColor(30, 30, 34) : Qt::white);
    p.setColor(QPalette::Text, text());
    p.setColor(QPalette::ButtonText, text());
    p.setColor(QPalette::Button, d ? QColor(58, 58, 64) : QColor(236, 236, 240));
    p.setColor(QPalette::Highlight, accent());
    p.setColor(QPalette::HighlightedText, Qt::white);
    p.setColor(QPalette::Disabled, QPalette::Text, secondaryText());
    p.setColor(QPalette::Disabled, QPalette::WindowText, secondaryText());
    app.setPalette(p);
    app.setStyleSheet(QStringLiteral(
        "QMenu { padding: 5px; border-radius: 8px; border: 1px solid %1; }"
        "QMenu::item { padding: 4px 22px 4px 14px; border-radius: 4px; }"
        "QMenu::item:selected { background: %2; color: white; }"
        "QMenu::separator { height: 1px; margin: 5px 8px; background: %1; }")
        .arg(d ? "#55555c" : "#d0d0d6", accent().name()));
}

}  // namespace zuno::theme
