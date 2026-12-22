#pragma once
#include <QColor>
#include <QFont>
#include <QStringList>
#include <functional>
#include <QPainterPath>
#include <QRectF>

class QApplication;

// One place for the ZunoOS look used by the shell parts.
namespace zuno::theme {

// The user's choice is in ~/.config/zunoos/appearance.conf:
//   [General] mode=light|dark|auto   accent=#RRGGBB
// "auto" follows the desktop portal's colour scheme.
QString appearanceFile();
bool dark();
QColor barBackground();          // menu bar, translucent
QColor dockBackground();         // dock plate, translucent
QColor dockBorder();
QColor text();
QColor secondaryText();
QColor accent();
QFont uiFont(int px, int weight = QFont::Normal);

void apply(QApplication &app);   // font, palette and menu style

// Restart this program when the appearance changes, so every widget picks up
// the new colours. The shell parts are small and start in a fraction of a second.
void restartOnAppearanceChange(QApplication &app, std::function<QStringList()> args = {});

// The accent colours offered in Settings, from the ZunoOS logo.
QList<QColor> accentChoices();

// The rounded square every app icon sits in (a superellipse, as in the
// ZunoOS icon set). `r` is the tile, not the whole icon canvas.
QPainterPath squircle(const QRectF &r);

constexpr int kMenuBarHeight = 28;
// Dock icon size and magnification, from the [Dock] part of appearance.conf.
int dockIcon();      // 32 to 80, default 48
int dockIconMax();   // the hovered size; equal to dockIcon() without magnification
constexpr int kDockPad = 8;

}  // namespace zuno::theme
