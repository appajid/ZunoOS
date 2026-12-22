// zuno-notify: the notification service for a ZunoOS session.
#include "notify.hpp"
#include "panel.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QDBusConnection>
#include <cstdio>

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-notify");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-notify");
    app.setQuitOnLastWindowClosed(false);
    zuno::theme::apply(app);
    zuno::theme::restartOnAppearanceChange(app);

    zuno::Notifier notifier;
    zuno::makeCorner(&notifier, "zuno-notify");
    new zuno::NotificationsAdaptor(&notifier);
    new zuno::ZunoNotificationsAdaptor(&notifier);

    QDBusConnection bus = QDBusConnection::sessionBus();
    if (!bus.registerObject("/org/freedesktop/Notifications", &notifier)) return 1;
    if (!bus.registerService("org.freedesktop.Notifications")) {
        std::fprintf(stderr, "zuno-notify: another notification service is running\n");
        return 1;
    }
    bus.registerService("org.zunoos.Notifications1");
    return app.exec();
}
