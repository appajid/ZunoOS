#include "toplevels.hpp"

#include <QGuiApplication>
#include <QTimer>
#include <qpa/qplatformnativeinterface.h>

namespace zuno {

Toplevel::Toplevel(struct ::zwlr_foreign_toplevel_handle_v1 *h, QObject *parent)
    : QObject(parent), QtWayland::zwlr_foreign_toplevel_handle_v1(h) {}

Toplevel::~Toplevel() {
    if (isInitialized()) destroy();
}

void Toplevel::activate() {
    auto *ni = QGuiApplication::platformNativeInterface();
    auto *seat = static_cast<wl_seat *>(ni ? ni->nativeResourceForIntegration("wl_seat") : nullptr);
    if (seat) QtWayland::zwlr_foreign_toplevel_handle_v1::activate(seat);
}

void Toplevel::zwlr_foreign_toplevel_handle_v1_state(wl_array *state) {
    pending.activated = pending.minimized = pending.maximized = false;
    pending.stateSet = true;
    const auto *v = static_cast<const uint32_t *>(state->data);
    for (size_t i = 0; i < state->size / sizeof(uint32_t); ++i) {
        switch (v[i]) {
        case state_activated: pending.activated = true; break;
        case state_minimized: pending.minimized = true; break;
        case state_maximized: pending.maximized = true; break;
        default: break;
        }
    }
}

void Toplevel::zwlr_foreign_toplevel_handle_v1_done() {
    if (!pending.title.isNull()) title = pending.title;
    if (!pending.appId.isNull()) appId = pending.appId;
    if (pending.stateSet) {
        activated = pending.activated;
        minimized = pending.minimized;
        maximized = pending.maximized;
    }
    pending.title.clear();
    pending.title = QString();
    pending.appId = QString();
    pending.stateSet = false;
    emit changed();
}

void Toplevel::zwlr_foreign_toplevel_handle_v1_closed() {
    emit gone();
    deleteLater();
}

Toplevels::Toplevels() : QWaylandClientExtensionTemplate<Toplevels>(3) {
    // Bind once the event loop runs. A direct call works on Qt 6.4 and 6.8 alike;
    // invoking it by name relies on it being a slot, which changed between them.
    QTimer::singleShot(0, this, [this] { initialize(); });
}

void Toplevels::zwlr_foreign_toplevel_manager_v1_toplevel(struct ::zwlr_foreign_toplevel_handle_v1 *h) {
    auto *t = new Toplevel(h, this);
    list << t;
    connect(t, &Toplevel::changed, this, &Toplevels::windowsChanged);
    connect(t, &Toplevel::gone, this, [this, t] {
        list.removeAll(t);
        emit windowsChanged();
    });
}

QList<Toplevel *> Toplevels::windows() const {
    QList<Toplevel *> out;
    for (const auto &p : list)
        if (p && !p->appId.isEmpty() && !p->appId.startsWith("zuno-menubar") && !p->appId.startsWith("zuno-dock"))
            out << p.data();
    return out;
}

Toplevel *Toplevels::active() const {
    for (Toplevel *t : windows())
        if (t->activated) return t;
    return nullptr;
}

}  // namespace zuno
