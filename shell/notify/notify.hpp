#pragma once
#include <QDBusAbstractAdaptor>
#include <QDBusContext>
#include <QMap>
#include <QPointer>
#include <QVariantMap>
#include <QWidget>

class QVBoxLayout;

namespace zuno {

class Banner;

// The notification service (org.freedesktop.Notifications) and its banners.
// Banners stack in the top-right corner and leave after a few seconds unless
// the sender asks otherwise. Do Not Disturb keeps them quiet; it is shared
// with the Control Centre through org.zunoos.Notifications1.
class Notifier : public QWidget {
    Q_OBJECT
public:
    explicit Notifier(QWidget *parent = nullptr);

    uint notify(const QString &app, uint replaces, const QString &icon, const QString &summary,
                const QString &body, const QStringList &actions, const QVariantMap &hints, int timeout);
    void close(uint id, uint reason);
    bool doNotDisturb() const { return dnd; }
    void setDoNotDisturb(bool on);

    enum Reason : uint { Expired = 1, Dismissed = 2, Closed = 3 };
    static constexpr int kMaxBanners = 3;
    static constexpr int kWidth = 360;

signals:
    void NotificationClosed(uint id, uint reason);
    void ActionInvoked(uint id, const QString &key);
    void doNotDisturbChanged(bool on);

private:
    void relayout();
    uint nextId = 1;
    bool dnd = false;
    QMap<uint, QPointer<Banner>> banners;
    QVBoxLayout *column;
};

class NotificationsAdaptor : public QDBusAbstractAdaptor {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.freedesktop.Notifications")
public:
    explicit NotificationsAdaptor(Notifier *n);

public slots:
    QStringList GetCapabilities();
    uint Notify(const QString &app_name, uint replaces_id, const QString &app_icon, const QString &summary,
                const QString &body, const QStringList &actions, const QVariantMap &hints, int expire_timeout);
    void CloseNotification(uint id);
    QString GetServerInformation(QString &vendor, QString &version, QString &spec_version);

signals:
    void NotificationClosed(uint id, uint reason);
    void ActionInvoked(uint id, const QString &action_key);

private:
    Notifier *n;
};

class ZunoNotificationsAdaptor : public QDBusAbstractAdaptor {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.zunoos.Notifications1")
    Q_PROPERTY(bool DoNotDisturb READ doNotDisturb WRITE setDoNotDisturb)
public:
    explicit ZunoNotificationsAdaptor(Notifier *n);
    bool doNotDisturb() const;
    void setDoNotDisturb(bool on);

signals:
    void DoNotDisturbChanged(bool on);

private:
    Notifier *n;
};

}  // namespace zuno
