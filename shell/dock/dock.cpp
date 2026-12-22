#include "dock.hpp"

#include "theme.hpp"
#include "toplevels.hpp"

#include <QDir>
#include <QEnterEvent>
#include <QFileInfo>
#include <QFileSystemWatcher>
#include <QMenu>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QRegion>
#include <QSettings>
#include <QStandardPaths>
#include <QTimer>
#include <QWindow>
#include <cmath>

namespace zuno {
namespace {

using namespace theme;

constexpr int kBottomGap = 6;     // space between plate and screen edge
constexpr int kLabelSpace = 34;   // room above magnified icons for the name bubble
constexpr int kBounceMs = 1200;
constexpr double kReach = 2.6;    // magnification reach, in icon widths

QString userDockConf() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos/dock.conf";
}

QString trashFiles() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/Trash/files";
}

}  // namespace

int Dock::reservedHeight() { return dockIcon() + 2 * kDockPad + kBottomGap; }
int Dock::surfaceHeight() { return dockIconMax() + 2 * kDockPad + kBottomGap + kLabelSpace; }

Dock::Dock(QWidget *parent) : QWidget(parent), toplevels(new Toplevels) {
    toplevels->setParent(this);
    setMouseTracking(true);
    clock.start();
    animation = new QTimer(this);
    animation->setInterval(16);
    connect(animation, &QTimer::timeout, this, [this] {
        bool bouncing = false;
        for (Item &it : items) {
            if (it.bounceStart < 0) continue;
            if (clock.elapsed() - it.bounceStart > kBounceMs || !it.windows.isEmpty()) it.bounceStart = -1;
            else bouncing = true;
        }
        if (!bouncing) animation->stop();
        update();
    });
    connect(toplevels, &Toplevels::windowsChanged, this, &Dock::rebuild);

    QDir().mkpath(trashFiles());
    trashWatch = new QFileSystemWatcher({trashFiles()}, this);
    connect(trashWatch, &QFileSystemWatcher::directoryChanged, this, [this] { update(); });
    rebuild();
}

QStringList Dock::loadPinned() const {
    auto read = [](const QString &path) {
        QStringList ids;
        for (const QString &v : QSettings(path, QSettings::IniFormat).value("pinned").toStringList())
            if (!v.trimmed().isEmpty()) ids << v.trimmed();
        return ids;
    };
    if (QFileInfo::exists(userDockConf()))
        return read(userDockConf());
    for (const QString &dir : QStandardPaths::standardLocations(QStandardPaths::GenericConfigLocation)) {
        const QString p = dir + "/zunoos/dock.conf";
        if (QFileInfo::exists(p)) return read(p);
    }
    if (QFileInfo::exists("/etc/xdg/zunoos/dock.conf"))
        return read("/etc/xdg/zunoos/dock.conf");
    return {};
}

void Dock::rebuild() {
    QHash<QString, qint64> bounces;
    for (const Item &it : items)
        if (it.bounceStart >= 0) bounces.insert(it.app.id, it.bounceStart);

    QList<Item> pinned, running;
    for (const QString &id : loadPinned()) {
        if (auto a = findApp(id)) pinned << Item{.kind = Kind::App, .app = *a, .pinned = true};
    }
    for (Toplevel *t : toplevels->windows()) {
        auto own = [&](QList<Item> &list) -> bool {
            for (Item &it : list)
                if (it.app.matches(t->appId) || it.app.id == t->appId) {
                    it.windows << t;
                    return true;
                }
            return false;
        };
        if (own(pinned) || own(running)) continue;
        Item it;
        if (auto a = appForWindow(t->appId)) it.app = *a;
        else it.app = App{.id = t->appId, .name = t->title.isEmpty() ? t->appId : t->title, .iconName = t->appId};
        it.windows << t;
        running << it;
    }
    items.clear();
    if (auto lp = findApp("zuno-spotlight"))   // Launchpad, always first
        items << Item{.kind = Kind::Launchpad, .app = *lp};
    items << pinned;
    if (!running.isEmpty()) {
        items << Item{.kind = Kind::Separator};
        items << running;
    }
    if (findApp("pcmanfm-qt")) {
        items << Item{.kind = Kind::Separator};
        items << Item{.kind = Kind::Trash, .app = App{.id = "trash", .name = tr("Trash")}};
    }
    for (Item &it : items)
        if (bounces.contains(it.app.id) && it.windows.isEmpty()) it.bounceStart = bounces.value(it.app.id);
    update();
    updateMask();
}

bool Dock::trashFull() const {
    return !QDir(trashFiles()).isEmpty(QDir::AllEntries | QDir::Hidden | QDir::NoDotAndDotDot);
}

void Dock::layoutItems() {
    // Base layout: icons at dockIcon(), separators narrow, all centred.
    const double gap = 4;
    QList<double> base;
    double total = 0;
    for (const Item &it : items) {
        base << (it.kind == Kind::Separator ? 9.0 : double(dockIcon()));
        total += base.last() + gap;
    }
    total -= gap;
    const double bottom = height() - kBottomGap - kDockPad;
    double x = (width() - total) / 2;

    // Magnification: each icon grows by a cosine of its distance to the pointer.
    QList<double> size;
    double grown = 0;
    for (int i = 0; i < items.size(); ++i) {
        const double centre = x + base[i] / 2;
        double s = base[i];
        if (items[i].kind != Kind::Separator && mouseX >= 0) {
            const double d = std::abs(mouseX - centre) / (dockIcon() * kReach);
            if (d < 1) s = dockIcon() + (dockIconMax() - dockIcon()) * (0.5 + 0.5 * std::cos(d * M_PI));
        }
        size << s;
        grown += s - base[i];
        x += base[i] + gap;
    }
    x = (width() - total - grown) / 2;
    for (int i = 0; i < items.size(); ++i) {
        double lift = 0;
        if (items[i].bounceStart >= 0) {
            const double t = (clock.elapsed() - items[i].bounceStart) % 600 / 600.0;
            lift = std::sin(t * M_PI) * 18;
        }
        items[i].rect = QRectF(x, bottom - size[i] - lift, size[i], size[i]);
        x += size[i] + gap;
    }
    plate = QRectF((width() - total - grown) / 2 - kDockPad, height() - kBottomGap - dockIcon() - 2 * kDockPad,
                   total + grown + 2 * kDockPad, dockIcon() + 2 * kDockPad);
}

void Dock::updateMask() {
    // Only the Dock's own area takes input, so the transparent rest of the
    // full-width surface does not block the windows behind it. The area is
    // the widest the Dock can grow while magnifying, and it changes only
    // when the apps in the Dock change: on Wayland, Qt does not paint
    // outside the mask, so changing it while icons move left stale pixels
    // (black patches) behind.
    const double saved = mouseX;
    mouseX = -1;
    layoutItems();
    mouseX = saved;
    const int grow = 6 * (dockIconMax() - dockIcon()) + 80;   // magnified icons and the name label
    QRect area(qRound(plate.left()) - grow / 2, 0, qRound(plate.width()) + grow, height());
    area &= rect();
    if (windowHandle()) windowHandle()->setMask(QRegion(area));
}

void Dock::resizeEvent(QResizeEvent *) {
    layoutItems();
    updateMask();
}

void Dock::paintEvent(QPaintEvent *) {
    layoutItems();
    QPainter p(this);
    p.setRenderHints(QPainter::Antialiasing | QPainter::SmoothPixmapTransform);

    // plate
    QPainterPath path;
    path.addRoundedRect(plate, 18, 18);
    p.fillPath(path, dockBackground());
    p.setPen(QPen(dockBorder(), 1));
    p.drawPath(path);

    const int hovered = hitTest({mouseX, plate.center().y()});
    for (int i = 0; i < items.size(); ++i) {
        const Item &it = items[i];
        if (it.kind == Kind::Separator) {
            p.setPen(QPen(theme::dark() ? QColor(255, 255, 255, 60) : QColor(0, 0, 0, 40), 1));
            const double cx = it.rect.center().x();
            p.drawLine(QPointF(cx, plate.top() + 10), QPointF(cx, plate.bottom() - 10));
            continue;
        }
        // Icons are drawn from one large cached image and scaled, so
        // magnification stays smooth and cheap.
        const QPixmap pm = it.kind == Kind::Trash
            ? QIcon::fromTheme(trashFull() ? "user-trash-full" : "user-trash")
                  .pixmap(QSize(dockIconMax(), dockIconMax()) * devicePixelRatioF())
            : it.app.tile(dockIconMax(), devicePixelRatioF());
        p.drawPixmap(it.rect, pm, pm.rect());
        if (pressed == i) {
            p.setPen(Qt::NoPen);
            p.setBrush(QColor(0, 0, 0, 60));
            p.drawRoundedRect(it.rect.adjusted(4, 4, -4, -4), 12, 12);
        }
        if (!it.windows.isEmpty()) {
            p.setPen(Qt::NoPen);
            p.setBrush(theme::dark() ? QColor(230, 230, 235) : QColor(40, 40, 45));
            p.drawEllipse(QPointF(it.rect.center().x(), plate.bottom() - 4), 2.2, 2.2);
        }
    }

    // name bubble over the hovered icon
    if (hovered >= 0 && pressed < 0 && items[hovered].kind != Kind::Separator) {
        const QString name = items[hovered].app.name;
        p.setFont(uiFont(13));
        const QFontMetrics fm(p.font());
        const QRectF r(0, 0, fm.horizontalAdvance(name) + 22, 24);
        QRectF bubble = r.translated(items[hovered].rect.center().x() - r.width() / 2,
                                     items[hovered].rect.top() - r.height() - 8);
        bubble.moveLeft(qBound(2.0, bubble.left(), width() - bubble.width() - 2));
        QPainterPath b;
        b.addRoundedRect(bubble, 7, 7);
        p.fillPath(b, theme::dark() ? QColor(50, 50, 56, 235) : QColor(245, 245, 247, 240));
        p.setPen(theme::text());
        p.drawText(bubble, Qt::AlignCenter, name);
    }
}

int Dock::hitTest(const QPointF &pos) const {
    if (pos.x() < 0) return -1;
    for (int i = 0; i < items.size(); ++i) {
        const QRectF &r = items[i].rect;
        if (pos.x() >= r.left() - 2 && pos.x() < r.right() + 2 && items[i].kind != Kind::Separator)
            return i;
    }
    return -1;
}

void Dock::enterEvent(QEnterEvent *e) {
    QMouseEvent move(QEvent::MouseMove, e->position(), e->globalPosition(), Qt::NoButton, Qt::NoButton, Qt::NoModifier);
    mouseMoveEvent(&move);
}

void Dock::mouseMoveEvent(QMouseEvent *e) {
    const bool inside = e->position().y() >= plate.top() - (dockIconMax() - dockIcon()) &&
                        e->position().x() >= plate.left() && e->position().x() <= plate.right();
    mouseX = inside ? e->position().x() : -1;
    update();
}

void Dock::leaveEvent(QEvent *) {
    mouseX = -1;
    pressed = -1;
    update();
}

void Dock::mousePressEvent(QMouseEvent *e) {
    pressed = hitTest(e->position());
    if (pressed >= 0 && e->button() == Qt::RightButton) {
        const int i = pressed;
        pressed = -1;
        showMenu(i, e->globalPosition().toPoint());
    }
    update();
}

void Dock::mouseReleaseEvent(QMouseEvent *e) {
    const int i = hitTest(e->position());
    if (e->button() == Qt::LeftButton && i >= 0 && i == pressed) activate(items[i]);
    pressed = -1;
    update();
}

void Dock::activate(Item &it) {
    if (it.kind == Kind::Trash) {
        if (auto fm = findApp("pcmanfm-qt")) fm->launch({"trash:///"});
        return;
    }
    if (it.kind == Kind::Launchpad) {
        it.app.launch();
        return;
    }
    if (it.windows.isEmpty()) {
        if (it.app.launch()) {
            it.bounceStart = clock.elapsed();
            animation->start();
        }
        return;
    }
    // Bring the app forward. If it is already in front, show its next window.
    Toplevel *target = it.windows.first();
    for (int k = 0; k < it.windows.size(); ++k)
        if (it.windows[k]->activated) {
            target = it.windows[(k + 1) % it.windows.size()];
            break;
        }
    target->activate();
}

void Dock::showMenu(int index, const QPoint &globalPos) {
    Item it = items[index];
    if (it.kind == Kind::Separator) return;
    QMenu menu(this);
    if (it.kind == Kind::Launchpad) return;
    if (it.kind == Kind::Trash) {
        menu.addAction(tr("Open"), this, [this, index] { activate(items[index]); });
        menu.exec(globalPos);
        return;
    }
    for (Toplevel *t : it.windows) {
        QPointer<Toplevel> w(t);
        QAction *a = menu.addAction(t->title.isEmpty() ? it.app.name : t->title, this, [w] {
            if (w) w->activate();
        });
        a->setCheckable(true);
        a->setChecked(t->activated);
    }
    if (!it.windows.isEmpty()) menu.addSeparator();
    if (!it.app.exec.isEmpty())
        menu.addAction(it.windows.isEmpty() ? tr("Open") : tr("New Window"), this,
                       [app = it.app] { app.launch(); });
    if (!it.app.path.isEmpty()) {
        menu.addSeparator();
        menu.addAction(it.pinned ? tr("Remove from Dock") : tr("Keep in Dock"), this, [this, id = it.app.id] {
            for (Item &x : items)
                if (x.kind == Kind::App && x.app.id == id) x.pinned = !x.pinned;
            // keep pinned order; newly pinned go to the end of the pinned group
            QStringList ids = loadPinned();
            if (ids.contains(id)) ids.removeAll(id);
            else ids << id;
            QDir().mkpath(QFileInfo(userDockConf()).path());
            QSettings(userDockConf(), QSettings::IniFormat).setValue("pinned", ids);
            rebuild();
        });
    }
    if (!it.windows.isEmpty()) {
        menu.addSeparator();
        QList<QPointer<Toplevel>> ws;
        for (Toplevel *t : it.windows) ws << t;
        menu.addAction(tr("Quit"), this, [ws] {
            for (const auto &w : ws)
                if (w) w->requestClose();
        });
    }
    menu.exec(globalPos);
}

}  // namespace zuno
