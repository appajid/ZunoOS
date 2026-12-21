#include "status.hpp"
#include "theme.hpp"

#include <QDBusConnection>
#include <QDBusInterface>
#include <QDBusObjectPath>
#include <QPainter>
#include <QPainterPath>
#include <QTimer>

namespace zuno {
namespace {

QVariant prop(const QString &service, const QString &path, const QString &iface, const QString &name) {
    QDBusInterface p(service, path, "org.freedesktop.DBus.Properties", QDBusConnection::systemBus());
    if (!p.isValid()) return {};
    QDBusMessage r = p.call("Get", iface, name);
    if (r.type() != QDBusMessage::ReplyMessage || r.arguments().isEmpty()) return {};
    return r.arguments().first().value<QDBusVariant>().variant();
}

void watchProperties(QObject *target, const QString &service, const char *slot) {
    QDBusConnection::systemBus().connect(service, {}, "org.freedesktop.DBus.Properties",
                                         "PropertiesChanged", target, slot);
}

}  // namespace

// ---------------------------------------------------------------- battery

BatteryItem::BatteryItem(QWidget *parent) : QWidget(parent) {
    setToolTip(tr("Battery"));
    watchProperties(this, "org.freedesktop.UPower", SLOT(refresh()));
    auto *t = new QTimer(this);   // UPower signals are enough; this covers a restarted daemon
    connect(t, &QTimer::timeout, this, &BatteryItem::refresh);
    t->start(60000);
    refresh();
}

void BatteryItem::refresh() {
    const QString dev = "/org/freedesktop/UPower/devices/DisplayDevice";
    const QString iface = "org.freedesktop.UPower.Device";
    const bool present = prop("org.freedesktop.UPower", dev, iface, "IsPresent").toBool() &&
                         prop("org.freedesktop.UPower", dev, iface, "Type").toUInt() == 2;
    setVisible(present);
    if (!present) return;
    percent = prop("org.freedesktop.UPower", dev, iface, "Percentage").toDouble();
    const uint state = prop("org.freedesktop.UPower", dev, iface, "State").toUInt();
    charging = state == 1 || state == 4;  // charging, fully charged
    setToolTip(tr("Battery %1%%2").arg(qRound(percent)).arg(charging ? tr(", charging") : QString()));
    update();
}

void BatteryItem::paintEvent(QPaintEvent *) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    const QColor fg = theme::text();
    const QRectF body(6.5, 9.5, 22, 11);
    p.setPen(QPen(QColor(fg.red(), fg.green(), fg.blue(), 150), 1));
    p.setBrush(Qt::NoBrush);
    p.drawRoundedRect(body, 3, 3);
    p.setPen(Qt::NoPen);
    p.setBrush(QColor(fg.red(), fg.green(), fg.blue(), 150));
    p.drawRoundedRect(QRectF(29.5, 13, 2, 4), 1, 1);
    QColor fill = percent <= 10 && !charging ? QColor(230, 60, 50) : fg;
    if (charging) fill = QColor(52, 199, 89);
    p.setBrush(fill);
    const double w = qMax(1.5, 19.0 * percent / 100.0);
    p.drawRoundedRect(QRectF(8, 11, w, 8), 1.5, 1.5);
}

// ---------------------------------------------------------------- network

NetworkItem::NetworkItem(QWidget *parent) : QWidget(parent) {
    watchProperties(this, "org.freedesktop.NetworkManager", SLOT(refresh()));
    auto *t = new QTimer(this);   // Wi-Fi strength changes without a NetworkManager-level signal
    connect(t, &QTimer::timeout, this, &NetworkItem::refresh);
    t->start(15000);
    refresh();
}

void NetworkItem::refresh() {
    const QString nm = "org.freedesktop.NetworkManager";
    const QVariant state = prop(nm, "/org/freedesktop/NetworkManager", nm, "State");
    if (!state.isValid()) {
        setVisible(false);
        return;
    }
    setVisible(true);
    kind = Kind::None;
    strength = 0;
    QString tip = tr("Not connected");
    const auto primary = prop(nm, "/org/freedesktop/NetworkManager", nm, "PrimaryConnection")
                             .value<QDBusObjectPath>().path();
    if (state.toUInt() >= 60 && !primary.isEmpty() && primary != "/") {
        const QString type = prop(nm, primary, nm + ".Connection.Active", "Type").toString();
        const QString id = prop(nm, primary, nm + ".Connection.Active", "Id").toString();
        if (type == "802-11-wireless") {
            kind = Kind::Wifi;
            const auto devs = prop(nm, primary, nm + ".Connection.Active", "Devices")
                                  .value<QList<QDBusObjectPath>>();
            if (!devs.isEmpty()) {
                const auto ap = prop(nm, devs.first().path(), nm + ".Device.Wireless", "ActiveAccessPoint")
                                    .value<QDBusObjectPath>().path();
                strength = prop(nm, ap, nm + ".AccessPoint", "Strength").toUInt();
            }
            tip = tr("Wi-Fi: %1").arg(id);
        } else {
            kind = Kind::Wired;
            tip = tr("Connected: %1").arg(id);
        }
    }
    setToolTip(tip);
    update();
}

void NetworkItem::paintEvent(QPaintEvent *) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    const QColor fg = theme::text();
    QColor dim = fg;
    dim.setAlpha(70);
    const QPointF c(13, 20);
    if (kind == Kind::Wired) {
        // two linked squares
        p.setPen(QPen(fg, 1.4));
        p.setBrush(Qt::NoBrush);
        p.drawRoundedRect(QRectF(5, 8, 7, 7), 1.5, 1.5);
        p.drawRoundedRect(QRectF(14, 13, 7, 7), 1.5, 1.5);
        p.drawLine(QPointF(10.5, 15), QPointF(15.5, 13));
        return;
    }
    // Wi-Fi fan: three arcs and a dot; empty when not connected
    const int bars = kind == Kind::Wifi ? (strength > 66 ? 3 : strength > 33 ? 2 : 1) : 0;
    for (int i = 0; i < 3; ++i) {
        const double r = 4.5 + i * 4.0;
        QPainterPath path;
        path.moveTo(c);
        path.arcTo(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 45, 90);
        path.closeSubpath();
        if (i > 0) {
            const double ri = r - 2.4;
            QPainterPath inner;
            inner.moveTo(c);
            inner.arcTo(QRectF(c.x() - ri, c.y() - ri, 2 * ri, 2 * ri), 40, 100);
            inner.closeSubpath();
            path = path.subtracted(inner);
        }
        p.fillPath(path, i < bars ? fg : dim);
    }
    if (kind == Kind::None) {
        p.setPen(QPen(fg, 1.4));
        p.drawLine(QPointF(5, 7), QPointF(21, 21));
    }
}

}  // namespace zuno
