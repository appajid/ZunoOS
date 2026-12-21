#pragma once
#include <QObject>
#include <QList>
#include <QPointer>
#include <QtWaylandClient/QWaylandClientExtension>

#include "qwayland-wlr-foreign-toplevel-management-unstable-v1.h"

namespace zuno {

// One open window, as labwc reports it through wlr-foreign-toplevel.
class Toplevel : public QObject, public QtWayland::zwlr_foreign_toplevel_handle_v1 {
    Q_OBJECT
public:
    explicit Toplevel(struct ::zwlr_foreign_toplevel_handle_v1 *h, QObject *parent);
    ~Toplevel() override;

    QString title, appId;
    bool activated = false, minimized = false, maximized = false;

    void activate();
    void minimize() { set_minimized(); }
    void requestClose() { close(); }

signals:
    void changed();
    void gone();

protected:
    void zwlr_foreign_toplevel_handle_v1_title(const QString &t) override { pending.title = t; }
    void zwlr_foreign_toplevel_handle_v1_app_id(const QString &a) override { pending.appId = a; }
    void zwlr_foreign_toplevel_handle_v1_state(wl_array *state) override;
    void zwlr_foreign_toplevel_handle_v1_done() override;
    void zwlr_foreign_toplevel_handle_v1_closed() override;

private:
    struct { QString title, appId; bool activated = false, minimized = false, maximized = false; bool stateSet = false; } pending;
};

// Tracks all open windows. Empty if the compositor lacks the protocol.
class Toplevels : public QWaylandClientExtensionTemplate<Toplevels>,
                  public QtWayland::zwlr_foreign_toplevel_manager_v1 {
    Q_OBJECT
public:
    Toplevels();
    QList<Toplevel *> windows() const;
    Toplevel *active() const;

signals:
    void windowsChanged();

protected:
    void zwlr_foreign_toplevel_manager_v1_toplevel(struct ::zwlr_foreign_toplevel_handle_v1 *h) override;

private:
    QList<QPointer<Toplevel>> list;
};

}  // namespace zuno
