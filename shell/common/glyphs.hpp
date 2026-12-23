#pragma once
#include <QColor>
#include <QPixmap>
#include <QRectF>

class QPainter;

namespace zuno {

// Simple line symbols drawn in code, on a 24-unit grid, so they stay sharp
// at any size and take the text colour of light or dark mode.
enum class Glyph { Wifi, Bluetooth, Moon, Sun, Speaker, Switches, Appearance, Dock, Display, Keyboard,
                   Mouse, Bell, Disk, Info, Search, Clock, Battery, Lock, Check, Person, Globe, Access, History, Printer, Hand };
void drawGlyph(QPainter &p, const QRectF &r, Glyph g, const QColor &c);
QPixmap glyphPixmap(Glyph g, int px, const QColor &c, qreal dpr = 1.0);

}  // namespace zuno
