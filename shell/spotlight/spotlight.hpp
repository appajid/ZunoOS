#pragma once
#include "apps.hpp"

#include <QWidget>

class QLineEdit;
class QListWidget;
class QListWidgetItem;
class QTimer;
class QFrame;

namespace zuno {

class FileSearch;

// One resident process shows both Spotlight (search panel) and Launchpad
// (full-screen app grid). It starts hidden with the session.
class Spotlight : public QWidget {
    Q_OBJECT
public:
    enum class Mode { Search, Launchpad };
    explicit Spotlight(QWidget *parent = nullptr);
    void toggle(Mode mode);

protected:
    void paintEvent(QPaintEvent *) override;
    void mousePressEvent(QMouseEvent *) override;
    void keyPressEvent(QKeyEvent *) override;
    bool eventFilter(QObject *, QEvent *) override;
    void resizeEvent(QResizeEvent *) override;

private:
    void showMode(Mode mode);
    void dismiss();
    void reloadApps();
    void updateSearch();
    void updateGrid();
    void fileResults(const QString &query, const QStringList &paths);
    void openCurrent();
    void open(QListWidgetItem *item);
    void addHeader(const QString &title);
    void layoutPanels();

    Mode mode = Mode::Search;
    QList<App> apps;
    bool appsStale = true;

    // Spotlight
    QFrame *panel;
    QLineEdit *query;
    QListWidget *results;
    FileSearch *files;
    QTimer *fileDelay;
    int fileRow = -1;   // where file results go in the list

    // Launchpad
    QLineEdit *gridQuery;
    QListWidget *grid;
};

}  // namespace zuno
