#pragma once
#include <QString>
#include <QStringList>
#include <QVariant>

// Settings that the window manager applies. They are kept in
// ~/.config/zunoos/{input,displays}.conf and turned into labwc's own files by
// apply(), at sign-in and after each change. labwc's files are rebuilt from the
// system's copy each time, so OS updates to the defaults still reach the user.
namespace zuno::prefs {

QString configDir();                       // ~/.config/zunoos
QVariant input(const QString &key, const QVariant &fallback);
void setInput(const QString &key, const QVariant &value);   // saves and applies

struct Mode { int w = 0, h = 0; double hz = 0; bool current = false, preferred = false; };
struct Output { QString name, description; bool enabled = true; double scale = 1; QList<Mode> modes; };
QList<Output> outputs();                   // from wlr-randr
bool setOutput(const QString &name, const QString &mode, double scale);   // applies and saves

void apply();                              // rebuild labwc's files, reconfigure, restore displays
void applyAppColors();                     // Light or Dark and the accent for other apps

}  // namespace zuno::prefs
