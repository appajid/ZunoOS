#pragma once
#include <QWidget>

class QDBusInterface;

namespace zuno {

// Battery level from UPower's display device. Hidden when there is no battery.
class BatteryItem : public QWidget {
    Q_OBJECT
public:
    explicit BatteryItem(QWidget *parent = nullptr);
    QSize sizeHint() const override { return {38, 28}; }

protected:
    void paintEvent(QPaintEvent *) override;

private slots:
    void refresh();

private:
    double percent = 0;
    bool charging = false;
};

// Connection state from NetworkManager. Hidden when NetworkManager is absent.
class NetworkItem : public QWidget {
    Q_OBJECT
public:
    explicit NetworkItem(QWidget *parent = nullptr);
    QSize sizeHint() const override { return {26, 28}; }

protected:
    void paintEvent(QPaintEvent *) override;

private slots:
    void refresh();

private:
    enum class Kind { None, Wired, Wifi } kind = Kind::None;
    int strength = 0;   // 0-100 for Wi-Fi
};

}  // namespace zuno
