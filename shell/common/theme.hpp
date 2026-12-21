#pragma once
#include <QColor>
#include <QFont>
#include <QPainterPath>
#include <QRectF>

class QApplication;

// One place for the ZunoOS look used by the shell parts.
namespace zuno::theme {

bool dark();                    // follows org.freedesktop.appearance color-scheme
QColor barBackground();          // menu bar, translucent
QColor dockBackground();         // dock plate, translucent
QColor dockBorder();
QColor text();
QColor secondaryText();
QColor accent();
QFont uiFont(int px, int weight = QFont::Normal);

void apply(QApplication &app);   // font, palette and menu style

// The rounded square every app icon sits in (a superellipse, as in the
// ZunoOS icon set). `r` is the tile, not the whole icon canvas.
QPainterPath squircle(const QRectF &r);

constexpr int kMenuBarHeight = 28;
constexpr int kDockIcon = 48;
constexpr int kDockIconMax = 72;
constexpr int kDockPad = 8;

}  // namespace zuno::theme
