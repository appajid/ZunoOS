// zuno-spotlight            show or hide Spotlight (Super+Space)
// zuno-spotlight --launchpad  show or hide Launchpad
// zuno-spotlight --daemon     start hidden; the session does this at login
//
// One process per user serves both. A second invocation passes its request
// to the running one over a local socket and exits at once.
#include "panel.hpp"
#include "spotlight.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QLocalServer>
#include <QLocalSocket>
#include <QScreen>
#include <unistd.h>

int main(int argc, char **argv) {
    QByteArray request = "search";
    bool daemon = false;
    for (int i = 1; i < argc; ++i) {
        const QByteArray a = argv[i];
        if (a == "--launchpad") request = "launchpad";
        else if (a == "--daemon") daemon = true;
    }
    const QString name = QStringLiteral("zuno-spotlight-%1").arg(getuid());
    {
        QLocalSocket s;
        s.connectToServer(name);
        if (s.waitForConnected(300)) {
            if (!daemon) {
                s.write(request + '\n');
                s.waitForBytesWritten(300);
            }
            return 0;
        }
    }

    QApplication::setDesktopFileName("zuno-spotlight");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-spotlight");
    app.setQuitOnLastWindowClosed(false);
    zuno::theme::apply(app);
    zuno::theme::restartOnAppearanceChange(app);

    QLocalServer::removeServer(name);
    QLocalServer server;
    server.setSocketOptions(QLocalServer::UserAccessOption);
    if (!server.listen(name)) return 1;

    zuno::Spotlight spot;
    spot.resize(app.primaryScreen()->geometry().size());
    zuno::makeOverlay(&spot, "zuno-spotlight");

    QObject::connect(&server, &QLocalServer::newConnection, [&] {
        while (QLocalSocket *c = server.nextPendingConnection()) {
            QObject::connect(c, &QLocalSocket::readyRead, c, [c, &spot] {
                const QByteArray what = c->readLine().trimmed();
                spot.toggle(what == "launchpad" ? zuno::Spotlight::Mode::Launchpad
                                                : zuno::Spotlight::Mode::Search);
                c->disconnectFromServer();
            });
            QObject::connect(c, &QLocalSocket::disconnected, c, &QObject::deleteLater);
        }
    });
    if (!daemon)
        spot.toggle(request == "launchpad" ? zuno::Spotlight::Mode::Launchpad : zuno::Spotlight::Mode::Search);
    return app.exec();
}
