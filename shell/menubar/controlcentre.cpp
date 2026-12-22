#include "controlcentre.hpp"

#include "glyphs.hpp"
#include "theme.hpp"

#include <QDBusArgument>
#include <QDBusConnection>
#include <QDBusMetaType>
#include <QDBusInterface>
#include <QDBusObjectPath>
#include <QDBusVariant>
#include <QDir>
#include <QFile>
#include <QGridLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QProcess>
#include <QRegularExpression>
#include <QSlider>
#include <QStandardPaths>
#include <QTimer>
#include <QVBoxLayout>

namespace zuno {
namespace {

using namespace theme;

const QString NM = "org.freedesktop.NetworkManager";
const QString NMPath = "/org/freedesktop/NetworkManager";
const QString BluezAdapter = "/org/bluez/hci0";

QVariant getProp(const QDBusConnection &bus, const QString &svc, const QString &path, const QString &iface,
                 const QString &name) {
    QDBusInterface p(svc, path, "org.freedesktop.DBus.Properties", bus);
    if (!p.isValid()) return {};
    QDBusMessage r = p.call("Get", iface, name);
    if (r.type() != QDBusMessage::ReplyMessage || r.arguments().isEmpty()) return {};
    return r.arguments().first().value<QDBusVariant>().variant();
}

bool setProp(const QDBusConnection &bus, const QString &svc, const QString &path, const QString &iface,
             const QString &name, const QVariant &v) {
    QDBusInterface p(svc, path, "org.freedesktop.DBus.Properties", bus);
    QDBusMessage r = p.call("Set", iface, name, QVariant::fromValue(QDBusVariant(v)));
    return r.type() == QDBusMessage::ReplyMessage;
}

bool hasWifiDevice() {
    QDBusInterface nm(NM, NMPath, NM, QDBusConnection::systemBus());
    if (!nm.isValid()) return false;
    QDBusMessage r = nm.call("GetDevices");
    if (r.type() != QDBusMessage::ReplyMessage) return false;
    const auto devs = qdbus_cast<QList<QDBusObjectPath>>(r.arguments().first());
    for (const auto &d : devs)
        if (getProp(QDBusConnection::systemBus(), NM, d.path(), NM + ".Device", "DeviceType").toUInt() == 2)
            return true;
    return false;
}

QString wifiNetwork() {
    const auto primary = getProp(QDBusConnection::systemBus(), NM, NMPath, NM, "PrimaryConnection")
                             .value<QDBusObjectPath>().path();
    if (primary.isEmpty() || primary == "/") return {};
    const QString iface = NM + ".Connection.Active";
    if (getProp(QDBusConnection::systemBus(), NM, primary, iface, "Type").toString() != "802-11-wireless") return {};
    return getProp(QDBusConnection::systemBus(), NM, primary, iface, "Id").toString();
}

// "Volume: 0.40" or "Volume: 0.40 [MUTED]"; nothing when there is no output.
std::optional<std::pair<int, bool>> readVolume() {
    if (QStandardPaths::findExecutable("wpctl").isEmpty()) return std::nullopt;
    QProcess p;
    p.start("wpctl", {"get-volume", "@DEFAULT_AUDIO_SINK@"});
    if (!p.waitForFinished(1500) || p.exitCode() != 0) return std::nullopt;
    const QString out = QString::fromUtf8(p.readAllStandardOutput());
    const auto m = QRegularExpression("Volume:\\s*([0-9.]+)").match(out);
    if (!m.hasMatch()) return std::nullopt;
    return std::pair{qRound(m.captured(1).toDouble() * 100), out.contains("MUTED")};
}

}  // namespace

// ------------------------------------------------------------------ toggle row

class ToggleRow : public QWidget {
public:
    ToggleRow(Glyph g, const QString &title, QWidget *parent) : QWidget(parent), glyph(g), title(title) {
        setFixedHeight(46);
        setCursor(Qt::PointingHandCursor);
    }
    std::function<void(bool)> onToggle;
    void set(bool on_, const QString &status_) { on = on_; status = status_; update(); }

protected:
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        const QRectF circle(2, 7, 32, 32);
        p.setPen(Qt::NoPen);
        p.setBrush(on ? accent() : (dark() ? QColor(255, 255, 255, 40) : QColor(0, 0, 0, 22)));
        p.drawEllipse(circle);
        drawGlyph(p, circle.adjusted(7, 7, -7, -7), glyph, on ? Qt::white : text());
        p.setPen(text());
        p.setFont(uiFont(13, QFont::DemiBold));
        p.drawText(QRectF(44, 6, width() - 44, 18), Qt::AlignLeft | Qt::AlignVCenter, title);
        p.setPen(secondaryText());
        p.setFont(uiFont(12));
        p.drawText(QRectF(44, 24, width() - 44, 16), Qt::AlignLeft | Qt::AlignVCenter,
                   QFontMetrics(p.font()).elidedText(status, Qt::ElideRight, width() - 48));
    }
    void mouseReleaseEvent(QMouseEvent *e) override {
        if (e->button() == Qt::LeftButton && rect().contains(e->position().toPoint()) && onToggle) onToggle(!on);
    }

private:
    Glyph glyph;
    QString title, status;
    bool on = false;
};

// ------------------------------------------------------------------ panel

ControlCentre::ControlCentre(QWidget *parent) : QWidget(parent, Qt::Popup) {
    setAttribute(Qt::WA_TranslucentBackground);
    setFixedWidth(330);
    // Rows of cards; a hidden card takes no space, so the rest close up.
    auto *grid = new QVBoxLayout(this);
    grid->setContentsMargins(12, 12, 12, 12);
    grid->setSpacing(10);
    auto *top = new QHBoxLayout;
    top->setSpacing(10);

    auto *conn = new QWidget;
    auto *cl = new QVBoxLayout(conn);
    cl->setContentsMargins(0, 0, 0, 0);
    cl->setSpacing(2);
    wifi = new ToggleRow(Glyph::Wifi, tr("Wi-Fi"), conn);
    bluetooth = new ToggleRow(Glyph::Bluetooth, tr("Bluetooth"), conn);
    cl->addWidget(wifi);
    cl->addWidget(bluetooth);
    connectCard = card(conn);
    dnd = new ToggleRow(Glyph::Moon, tr("Do Not Disturb"), nullptr);
    focusCard = card(dnd);
    top->addWidget(connectCard, 1);
    top->addWidget(focusCard, 1, Qt::AlignTop);
    grid->addLayout(top);
    displayCard = sliderCard(tr("Display"), Glyph::Sun, brightness);
    soundCard = sliderCard(tr("Sound"), Glyph::Speaker, volume);
    grid->addWidget(displayCard);
    grid->addWidget(soundCard);

    wifi->onToggle = [this](bool on) {
        setProp(QDBusConnection::systemBus(), NM, NMPath, NM, "WirelessEnabled", on);
        QTimer::singleShot(300, this, &ControlCentre::refresh);
    };
    bluetooth->onToggle = [this](bool on) {
        setProp(QDBusConnection::systemBus(), "org.bluez", BluezAdapter, "org.bluez.Adapter1", "Powered", on);
        QTimer::singleShot(300, this, &ControlCentre::refresh);
    };
    dnd->onToggle = [this](bool on) {
        setProp(QDBusConnection::sessionBus(), "org.zunoos.Notifications1", "/org/freedesktop/Notifications",
                "org.zunoos.Notifications1", "DoNotDisturb", on);
        refresh();
    };

    // Apply slider moves after a short pause, so dragging does not flood the services.
    volumeDelay = new QTimer(this);
    volumeDelay->setSingleShot(true);
    volumeDelay->setInterval(60);
    connect(volumeDelay, &QTimer::timeout, this, [this] {
        QProcess::startDetached("wpctl", {"set-volume", "@DEFAULT_AUDIO_SINK@",
                                          QString::number(volume->value() / 100.0, 'f', 2)});
        if (volume->value() > 0) QProcess::startDetached("wpctl", {"set-mute", "@DEFAULT_AUDIO_SINK@", "0"});
    });
    connect(volume, &QSlider::valueChanged, volumeDelay, qOverload<>(&QTimer::start));
    brightnessDelay = new QTimer(this);
    brightnessDelay->setSingleShot(true);
    brightnessDelay->setInterval(60);
    connect(brightnessDelay, &QTimer::timeout, this, [this] {
        if (backlight.isEmpty() || maxBrightness <= 0) return;
        // logind lets the person at the seat set brightness without a password.
        const uint v = qMax(1, brightness->value() * maxBrightness / 100);
        QDBusInterface s("org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
                         "org.freedesktop.login1.Session", QDBusConnection::systemBus());
        s.call(QDBus::NoBlock, "SetBrightness", "backlight", backlight, v);
    });
    connect(brightness, &QSlider::valueChanged, brightnessDelay, qOverload<>(&QTimer::start));
}

QWidget *ControlCentre::card(QWidget *content) {
    auto *c = new QWidget(this);
    c->setObjectName("card");
    c->setAttribute(Qt::WA_StyledBackground);
    c->setStyleSheet(QStringLiteral("#card { background: %1; border-radius: 14px; }")
                         .arg(dark() ? "rgba(255,255,255,22)" : "rgba(255,255,255,200)"));
    auto *l = new QVBoxLayout(c);
    l->setContentsMargins(8, 6, 8, 6);
    content->setParent(c);
    l->addWidget(content);
    return c;
}

QWidget *ControlCentre::sliderCard(const QString &title, Glyph g, QSlider *&slider) {
    auto *box = new QWidget;
    auto *col = new QVBoxLayout(box);
    col->setContentsMargins(4, 2, 4, 4);
    col->setSpacing(6);
    auto *label = new QLabel(title, box);
    label->setFont(uiFont(13, QFont::DemiBold));
    QPalette pal = label->palette();
    pal.setColor(QPalette::WindowText, text());
    label->setPalette(pal);
    col->addWidget(label);
    auto *row = new QHBoxLayout;
    auto *icon = new QLabel(box);
    QPixmap pm(QSize(18, 18) * devicePixelRatioF());
    pm.setDevicePixelRatio(devicePixelRatioF());
    pm.fill(Qt::transparent);
    {
        QPainter p(&pm);
        drawGlyph(p, QRectF(0, 0, 18, 18), g, secondaryText());
    }
    icon->setPixmap(pm);
    row->addWidget(icon);
    slider = new QSlider(Qt::Horizontal, box);
    slider->setRange(0, 100);
    slider->setStyleSheet(QStringLiteral(
        "QSlider::groove:horizontal { height: 22px; border-radius: 11px; background: %1; }"
        "QSlider::sub-page:horizontal { border-radius: 11px; background: %2; }"
        "QSlider::handle:horizontal { width: 22px; margin: 0; border-radius: 11px; background: white;"
        " border: 1px solid rgba(0,0,0,40); }")
        .arg(dark() ? "rgba(255,255,255,40)" : "rgba(0,0,0,30)", dark() ? "#e8e8ee" : "#ffffff"));
    row->addWidget(slider, 1);
    col->addLayout(row);
    return card(box);
}

void ControlCentre::refresh() {
    // Wi-Fi: only with a wireless device and NetworkManager.
    const bool haveWifi = hasWifiDevice();
    wifi->setVisible(haveWifi);
    if (haveWifi) {
        const bool on = getProp(QDBusConnection::systemBus(), NM, NMPath, NM, "WirelessEnabled").toBool();
        const QString net = wifiNetwork();
        wifi->set(on, !on ? tr("Off") : net.isEmpty() ? tr("Not connected") : net);
    }
    // Bluetooth: only with an adapter.
    const QVariant powered = getProp(QDBusConnection::systemBus(), "org.bluez", BluezAdapter, "org.bluez.Adapter1", "Powered");
    bluetooth->setVisible(powered.isValid());
    if (powered.isValid()) bluetooth->set(powered.toBool(), powered.toBool() ? tr("On") : tr("Off"));
    connectCard->setVisible(haveWifi || powered.isValid());

    const QVariant quiet = getProp(QDBusConnection::sessionBus(), "org.zunoos.Notifications1",
                                   "/org/freedesktop/Notifications", "org.zunoos.Notifications1", "DoNotDisturb");
    focusCard->setVisible(quiet.isValid());
    if (quiet.isValid()) dnd->set(quiet.toBool(), quiet.toBool() ? tr("On") : tr("Off"));

    // Display brightness: the first backlight device, if the machine has one.
    backlight.clear();
    const QStringList lights = QDir("/sys/class/backlight").entryList(QDir::Dirs | QDir::NoDotAndDotDot);
    if (!lights.isEmpty()) {
        backlight = lights.first();
        auto read = [&](const char *f) {
            QFile file(QStringLiteral("/sys/class/backlight/%1/%2").arg(backlight, f));
            return file.open(QIODevice::ReadOnly) ? file.readAll().trimmed().toInt() : 0;
        };
        maxBrightness = read("max_brightness");
        if (maxBrightness > 0) {
            const QSignalBlocker b(brightness);
            brightness->setValue(read("brightness") * 100 / maxBrightness);
        }
    }
    displayCard->setVisible(!backlight.isEmpty() && maxBrightness > 0);

    const auto vol = readVolume();
    soundCard->setVisible(vol.has_value());
    if (vol) {
        const QSignalBlocker b(volume);
        volume->setValue(vol->second ? 0 : qMin(100, vol->first));
    }
    adjustSize();
}

void ControlCentre::popup(const QPoint &topRight) {
    refresh();
    move(topRight.x() - width(), topRight.y());
    show();
}

void ControlCentre::paintEvent(QPaintEvent *) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    QPainterPath path;
    path.addRoundedRect(QRectF(rect()).adjusted(0.5, 0.5, -0.5, -0.5), 18, 18);
    p.fillPath(path, dark() ? QColor(40, 40, 46, 245) : QColor(236, 236, 241, 245));
    p.setPen(QPen(dark() ? QColor(255, 255, 255, 35) : QColor(0, 0, 0, 30), 1));
    p.drawPath(path);
}

}  // namespace zuno
