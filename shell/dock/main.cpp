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
    // The Dock sizes itself to its apps; anchored to the bottom edge only,
    // the compositor centres it.
    zuno::makePanel(&dock, zuno::Edge::Bottom, zuno::Dock::reservedHeight(), false, "zuno-dock");
    dock.show();
    return app.exec();
}
