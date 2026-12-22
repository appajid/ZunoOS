#pragma once
#include "apps.hpp"

#include <QElapsedTimer>
#include <QWidget>

class QFileSystemWatcher;
class QTimer;

namespace zuno {

class Toplevels;
class Toplevel;

class Dock : public QWidget {
    Q_OBJECT
public:
    explicit Dock(QWidget *parent = nullptr);
    static int surfaceHeight();
    static int reservedHeight();

protected:
    void paintEvent(QPaintEvent *) override;
    void mouseMoveEvent(QMouseEvent *) override;
    void mousePressEvent(QMouseEvent *) override;
    void mouseReleaseEvent(QMouseEvent *) override;
    void enterEvent(QEnterEvent *) override;
    void leaveEvent(QEvent *) override;
    void resizeEvent(QResizeEvent *) override;

private:
    enum class Kind { App, Launchpad, Separator, Trash };
    struct Item {
        Kind kind = Kind::App;
        App app;
        bool pinned = false;
        QList<Toplevel *> windows;
        // layout, recomputed on every paint
        QRectF rect;
        qint64 bounceStart = -1;
    };

    void rebuild();
    void layoutItems();
    void fitToItems();
    int hitTest(const QPointF &pos) const;
    void activate(Item &item);
    void showMenu(int index, const QPoint &globalPos);
    QStringList loadPinned() const;
    bool trashFull() const;

    Toplevels *toplevels;
    QList<Item> items;
    QRectF plate;
    double mouseX = -1;
    int pressed = -1;
    QElapsedTimer clock;
    QTimer *animation;
    QFileSystemWatcher *trashWatch;
};

}  // namespace zuno
