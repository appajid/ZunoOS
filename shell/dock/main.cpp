#include "dock.hpp"
#include "panel.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QScreen>

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-dock");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-dock");
    app.setQuitOnLastWindowClosed(false);
    zuno::theme::apply(app);
    zuno::theme::restartOnAppearanceChange(app);

    zuno::Dock dock;
    dock.setFixedSize(app.primaryScreen()->geometry().width(), zuno::Dock::surfaceHeight());
    zuno::makePanel(&dock, zuno::Edge::Bottom, zuno::Dock::reservedHeight(), true, "zuno-dock");
    dock.show();
    return app.exec();
}
