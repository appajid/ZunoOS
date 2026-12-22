#include "panel.hpp"

#include <QWindow>

#ifdef ZUNO_LAYER_SHELL
#include <LayerShellQt/Window>
#endif

namespace zuno {

void makePanel(QWidget *w, Edge edge, int exclusive, bool fullWidth, const char *ns) {
    w->setAttribute(Qt::WA_TranslucentBackground);
    w->setWindowFlag(Qt::FramelessWindowHint);
    w->winId();  // create the native window before show()
#ifdef ZUNO_LAYER_SHELL
    using LS = LayerShellQt::Window;
    if (auto *ls = LS::get(w->windowHandle())) {
        // LayerShellQt declares the flag type but not operator| for its
        // enum, so add each anchor on its own.
        LS::Anchors a(edge == Edge::Top ? LS::AnchorTop : LS::AnchorBottom);
        if (fullWidth) {
            a |= LS::AnchorLeft;
            a |= LS::AnchorRight;
        }
        ls->setAnchors(a);
        ls->setLayer(LS::LayerTop);
        ls->setExclusiveZone(exclusive);
        ls->setKeyboardInteractivity(LS::KeyboardInteractivityNone);  // panels never take focus
        ls->setScope(QString::fromLatin1(ns));
    }
#else
    Q_UNUSED(edge);
    Q_UNUSED(exclusive);
    Q_UNUSED(fullWidth);
    Q_UNUSED(ns);
#endif
}

void makeOverlay(QWidget *w, const char *ns) {
    w->setAttribute(Qt::WA_TranslucentBackground);
    w->setWindowFlag(Qt::FramelessWindowHint);
    w->winId();
#ifdef ZUNO_LAYER_SHELL
    using LS = LayerShellQt::Window;
    if (auto *ls = LS::get(w->windowHandle())) {
        ls->setAnchors(LS::Anchors{LS::AnchorTop, LS::AnchorBottom, LS::AnchorLeft, LS::AnchorRight});
        ls->setLayer(LS::LayerOverlay);
        ls->setExclusiveZone(-1);
        ls->setKeyboardInteractivity(LS::KeyboardInteractivityExclusive);
        ls->setScope(QString::fromLatin1(ns));
    }
#else
    Q_UNUSED(ns);
#endif
}

void makeCorner(QWidget *w, const char *ns) {
    w->setAttribute(Qt::WA_TranslucentBackground);
    w->setWindowFlag(Qt::FramelessWindowHint);
    w->winId();
#ifdef ZUNO_LAYER_SHELL
    using LS = LayerShellQt::Window;
    if (auto *ls = LS::get(w->windowHandle())) {
        ls->setAnchors(LS::Anchors{LS::AnchorTop, LS::AnchorRight});
        ls->setLayer(LS::LayerOverlay);
        ls->setExclusiveZone(0);   // stays clear of the menu bar's reserved strip
        ls->setKeyboardInteractivity(LS::KeyboardInteractivityNone);
        ls->setScope(QString::fromLatin1(ns));
    }
#else
    Q_UNUSED(ns);
#endif
}

}  // namespace zuno
