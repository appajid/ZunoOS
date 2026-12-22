// zuno-greeter: the ZunoOS login screen. greetd runs it through
// zuno-greeter-session, inside cage, as the _greetd user.
#include "greeter.hpp"
#include "theme.hpp"

#include <QApplication>

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-greeter");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-greeter");
    zuno::theme::apply(app);
    zuno::Greeter g;
    g.showFullScreen();
    return app.exec();
}
