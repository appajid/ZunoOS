#include "menubar.hpp"
#include "panel.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QScreen>

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-menubar");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-menubar");
    app.setQuitOnLastWindowClosed(false);
    zuno::theme::apply(app);
    zuno::theme::restartOnAppearanceChange(app);

    zuno::MenuBar bar;
    const int h = zuno::theme::kMenuBarHeight;
    bar.setFixedSize(app.primaryScreen()->geometry().width(), h);
    zuno::makePanel(&bar, zuno::Edge::Top, h, true, "zuno-menubar");
    bar.show();
    return app.exec();
}
