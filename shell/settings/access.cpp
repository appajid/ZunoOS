// Settings > Accessibility: text size, pointer size, zooming the screen, and
// less motion. Text size and motion are read by the ZunoOS apps from
// appearance.conf (they restart to show the change); pointer size and the zoom
// keys go to labwc through prefs (input.conf).
#include "pages.hpp"
#include "prefs.hpp"
#include "theme.hpp"

#include <QComboBox>
#include <QSettings>

namespace zuno::settings {
namespace {
QString tr(const char *s) { return QObject::tr(s); }

QVariant look(const QString &key, const QVariant &fallback) {
    return QSettings(theme::appearanceFile(), QSettings::IniFormat).value(key, fallback);
}
void setLook(const QString &key, const QVariant &v) {
    {
        QSettings s(theme::appearanceFile(), QSettings::IniFormat);
        s.setValue(key, v);
    }
    prefs::apply();   // other Qt apps' text size goes through labwc's environment
}

QComboBox *choices(const QList<std::pair<QString, int>> &items, int current) {
    auto *box = new QComboBox;
    box->setMinimumWidth(180);
    for (auto &[name, value] : items) {
        box->addItem(name, value);
        if (value == current) box->setCurrentIndex(box->count() - 1);
    }
    return box;
}
}  // namespace

Page *accessibilityPage() {
    auto *page = new Page(tr("Accessibility"), Glyph::Access, QColor(0x0a, 0x84, 0xff));

    auto *vision = page->group(tr("Vision"));
    auto *text = choices({{tr("Default"), 100}, {tr("Large"), 115}, {tr("Larger"), 130}, {tr("Largest"), 150}},
                         look("Accessibility/textScale", 100).toInt());
    vision->row(tr("Text size"), text, tr("In the menu bar, Dock, Settings and other ZunoOS apps."));
    QObject::connect(text, &QComboBox::activated, page, [text] { setLook("Accessibility/textScale", text->currentData()); });

    auto *pointer = choices({{tr("Normal"), 24}, {tr("Large"), 32}, {tr("Extra large"), 48}},
                            prefs::input("a11y/cursorSize", 24).toInt());
    vision->row(tr("Pointer size"), pointer, tr("Takes effect the next time you log in."));
    QObject::connect(pointer, &QComboBox::activated, page, [pointer] { prefs::setInput("a11y/cursorSize", pointer->currentData()); });

    auto *zoom = new Switch;
    zoom->setChecked(prefs::input("a11y/zoomKeys", true).toBool());
    vision->row(tr("Zoom with the keyboard"), zoom,
                tr("Super + = zooms in, Super + − zooms out, Super + 0 turns zoom on or off."));
    QObject::connect(zoom, &Switch::toggled, page, [](bool on) { prefs::setInput("a11y/zoomKeys", on); });

    auto *motion = page->group(tr("Motion"));
    auto *reduce = new Switch;
    reduce->setChecked(look("Accessibility/reduceMotion", false).toBool());
    motion->row(tr("Reduce motion"), reduce, tr("The Dock no longer magnifies icons under the pointer."));
    QObject::connect(reduce, &Switch::toggled, page, [](bool on) { setLook("Accessibility/reduceMotion", on); });

    page->note(tr("A screen reader is not part of ZunoOS yet."));
    return page;
}

}  // namespace zuno::settings
