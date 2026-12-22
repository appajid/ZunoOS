// zuno-installer: install ZunoOS from the live USB onto a disk.
#include "installer.hpp"
#include "theme.hpp"

#include <QApplication>

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-installer");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-installer");
    app.setApplicationDisplayName(QObject::tr("Install ZunoOS"));
    zuno::theme::apply(app);
    zuno::Installer w;
    w.show();
    return app.exec();
}
