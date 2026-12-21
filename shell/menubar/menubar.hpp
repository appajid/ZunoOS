#pragma once
#include <QPointer>
#include <QWidget>

#include "toplevels.hpp"

class QLabel;
class QToolButton;
class QMenu;

namespace zuno {


class MenuBar : public QWidget {
    Q_OBJECT
public:
    explicit MenuBar(QWidget *parent = nullptr);

protected:
    void paintEvent(QPaintEvent *) override;

private slots:
    void updateActiveApp();
    void updateClock();
    void fillAppMenu();

private:
    QMenu *buildZunoMenu();
    void power(const QString &method, const QString &question);
    void showAbout();

    Toplevels *toplevels;
    QPointer<Toplevel> lastActive;   // kept while the bar or its menus have focus
    QToolButton *appButton;
    QMenu *appMenu;
    QLabel *clock;
    QString currentAppId;
};

}  // namespace zuno
