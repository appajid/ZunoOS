#pragma once
#include "glyphs.hpp"

#include <QWidget>

class QSlider;
class QTimer;
class QVBoxLayout;

namespace zuno {


class ToggleRow;

// The Control Centre: quick settings under the menu bar. Each control works
// through the service that owns the setting, and a control whose hardware or
// service is missing is left out rather than shown dead.
class ControlCentre : public QWidget {
    Q_OBJECT
public:
    explicit ControlCentre(QWidget *parent);
    void popup(const QPoint &topRight);

protected:
    void paintEvent(QPaintEvent *) override;

private:
    void refresh();
    QWidget *card(QWidget *content);
    QWidget *sliderCard(const QString &title, Glyph g, QSlider *&slider);

    ToggleRow *wifi, *bluetooth, *dnd;
    QWidget *connectCard, *focusCard, *displayCard, *soundCard;
    QSlider *brightness, *volume;
    QTimer *volumeDelay, *brightnessDelay;
    QString backlight;     // /sys/class/backlight/<name>
    int maxBrightness = 0;
};

}  // namespace zuno
