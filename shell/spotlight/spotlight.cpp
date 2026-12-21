#include "spotlight.hpp"

#include "calc.hpp"
#include "filesearch.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QClipboard>
#include <QDesktopServices>
#include <QDir>
#include <QFileIconProvider>
#include <QFileInfo>
#include <QFileSystemWatcher>
#include <QFrame>
#include <QKeyEvent>
#include <QLineEdit>
#include <QListWidget>
#include <QMimeDatabase>
#include <QPainter>
#include <QScrollBar>
#include <QStandardPaths>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>

namespace zuno {
namespace {

using namespace theme;

enum Role { KindRole = Qt::UserRole, PayloadRole };
constexpr int kPanelWidth = 680;
constexpr int kRowHeight = 40;
constexpr int kMaxRows = 11;
constexpr int kAppResults = 6;

int score(const App &a, const QString &q) {
    const QString name = a.name;
    if (name.startsWith(q, Qt::CaseInsensitive)) return 100 - qMin(name.size(), 40);
    for (const QString &w : name.split(' ', Qt::SkipEmptyParts))
        if (w.startsWith(q, Qt::CaseInsensitive)) return 70;
    if (name.contains(q, Qt::CaseInsensitive)) return 50;
    for (const QString &k : a.keywords)
        if (k.startsWith(q, Qt::CaseInsensitive)) return 40;
    if (a.id.contains(q, Qt::CaseInsensitive)) return 20;
    return 0;
}

QIcon fileIcon(const QString &path) {
    const QMimeType mt = QMimeDatabase().mimeTypeForFile(path);
    QIcon i = QIcon::fromTheme(mt.iconName());
    if (i.isNull()) i = QIcon::fromTheme(mt.genericIconName());
    if (i.isNull()) i = QFileIconProvider().icon(QFileInfo(path));
    return i;
}

QString prettyPath(const QString &path) {
    QString dir = QFileInfo(path).path();
    if (dir.startsWith(QDir::homePath())) dir.replace(0, QDir::homePath().size(), "~");
    return dir;
}

}  // namespace

Spotlight::Spotlight(QWidget *parent) : QWidget(parent) {
    setWindowTitle("Spotlight");
    setFocusPolicy(Qt::StrongFocus);
    const bool d = dark();
    const QString fg = text().name(), sub = secondaryText().name();

    // ---- Spotlight panel
    panel = new QFrame(this);
    panel->setObjectName("panel");
    panel->setStyleSheet(QStringLiteral(
        "#panel { background: %1; border: 1px solid %2; border-radius: 14px; }"
        "QLineEdit { background: transparent; border: none; color: %3; font-size: 22px; padding: 10px 14px; }"
        "QListWidget { background: transparent; border: none; border-top: 1px solid %2; outline: 0; color: %3; padding: 6px; }"
        "QListWidget::item { border-radius: 7px; padding: 0 8px; }"
        "QListWidget::item:selected { background: %4; color: white; }")
        .arg(d ? "rgba(38,38,44,245)" : "rgba(250,250,252,248)", d ? "#4a4a52" : "#d4d4da", fg,
             accent().name()));
    auto *col = new QVBoxLayout(panel);
    col->setContentsMargins(4, 4, 4, 4);
    col->setSpacing(0);
    query = new QLineEdit(panel);
    query->setPlaceholderText(tr("Spotlight Search"));
    query->setFont(uiFont(22));
    query->installEventFilter(this);
    col->addWidget(query);
    results = new QListWidget(panel);
    results->setIconSize({30, 30});
    results->setUniformItemSizes(false);
    results->setVerticalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    results->setFocusPolicy(Qt::NoFocus);
    col->addWidget(results);
    connect(query, &QLineEdit::textChanged, this, &Spotlight::updateSearch);
    connect(results, &QListWidget::itemActivated, this, &Spotlight::open);
    connect(results, &QListWidget::itemClicked, this, &Spotlight::open);

    files = new FileSearch(this);
    connect(files, &FileSearch::results, this, &Spotlight::fileResults);
    fileDelay = new QTimer(this);
    fileDelay->setSingleShot(true);
    fileDelay->setInterval(150);   // wait for a pause in typing before walking folders
    connect(fileDelay, &QTimer::timeout, this, [this] { files->search(query->text()); });

    // ---- Launchpad
    gridQuery = new QLineEdit(this);
    gridQuery->setPlaceholderText(tr("Search"));
    gridQuery->setAlignment(Qt::AlignCenter);
    gridQuery->setFixedSize(260, 34);
    gridQuery->setStyleSheet(
        "QLineEdit { background: rgba(255,255,255,40); border: 1px solid rgba(255,255,255,60);"
        " border-radius: 9px; color: white; font-size: 14px; padding: 0 10px; }");
    gridQuery->installEventFilter(this);
    grid = new QListWidget(this);
    grid->setViewMode(QListView::IconMode);
    grid->setResizeMode(QListView::Adjust);
    grid->setMovement(QListView::Static);
    grid->setIconSize({96, 96});
    grid->setGridSize({150, 132});
    grid->setWordWrap(true);
    grid->setSpacing(6);
    grid->setUniformItemSizes(true);
    grid->setFrameShape(QFrame::NoFrame);
    grid->setFocusPolicy(Qt::NoFocus);
    grid->setVerticalScrollBarPolicy(Qt::ScrollBarAsNeeded);
    grid->viewport()->installEventFilter(this);   // click on empty space closes
    grid->setStyleSheet(
        "QListWidget { background: transparent; color: white; font-size: 13px; outline: 0; }"
        "QListWidget::item { border-radius: 14px; }"
        "QListWidget::item:selected, QListWidget::item:hover { background: rgba(255,255,255,38); }");
    connect(gridQuery, &QLineEdit::textChanged, this, &Spotlight::updateGrid);
    connect(grid, &QListWidget::itemClicked, this, &Spotlight::open);
    connect(grid, &QListWidget::itemActivated, this, &Spotlight::open);

    // New or removed apps appear the next time either view opens.
    auto *watch = new QFileSystemWatcher(this);
    for (const QString &dir : QStandardPaths::standardLocations(QStandardPaths::ApplicationsLocation))
        if (QFileInfo(dir).isDir()) watch->addPath(dir);
    connect(watch, &QFileSystemWatcher::directoryChanged, this, [this] { appsStale = true; });
}

void Spotlight::reloadApps() {
    if (!appsStale) return;
    apps = allApps();
    apps.erase(std::remove_if(apps.begin(), apps.end(),
                              [](const App &a) { return a.id.startsWith("zuno-spotlight"); }),
               apps.end());
    appsStale = false;
}

void Spotlight::toggle(Mode m) {
    if (isVisible() && mode == m) dismiss();
    else showMode(m);
}

void Spotlight::showMode(Mode m) {
    mode = m;
    reloadApps();
    const bool search = m == Mode::Search;
    panel->setVisible(search);
    gridQuery->setVisible(!search);
    grid->setVisible(!search);
    query->clear();
    gridQuery->clear();
    if (search) updateSearch();
    else updateGrid();
    layoutPanels();
    show();
    raise();
    activateWindow();
    (search ? query : gridQuery)->setFocus();
    // The first map of the surface can finish after show() returns; ask for
    // focus again once the compositor has configured it.
    QTimer::singleShot(50, this, [this, search] {
        activateWindow();
        (search ? query : gridQuery)->setFocus(Qt::ActiveWindowFocusReason);
    });
    update();
}

void Spotlight::dismiss() {
    hide();
    fileDelay->stop();
    files->search({});   // cancel a walk in progress
}

void Spotlight::addHeader(const QString &title) {
    auto *h = new QListWidgetItem(title.toUpper(), results);
    h->setFlags(Qt::NoItemFlags);
    h->setFont(uiFont(11, QFont::DemiBold));
    h->setForeground(secondaryText());
    h->setSizeHint({0, 26});
    h->setData(KindRole, "header");
}

void Spotlight::updateSearch() {
    results->clear();
    fileRow = -1;
    const QString q = query->text().trimmed();
    if (q.isEmpty()) {
        results->hide();
        layoutPanels();
        return;
    }
    if (auto v = calculate(q)) {
        addHeader(tr("Calculator"));
        auto *it = new QListWidgetItem(QIcon(App{.id = "calc", .iconName = "zuno-calculator"}.tile(32, devicePixelRatioF())),
                                       QStringLiteral("= %1").arg(formatNumber(*v)), results);
        it->setData(KindRole, "calc");
        it->setData(PayloadRole, formatNumber(*v));
        it->setToolTip(tr("Press Return to copy"));
        it->setFont(uiFont(17, QFont::DemiBold));
        it->setSizeHint({0, kRowHeight + 6});
    }
    QList<std::pair<int, const App *>> ranked;
    for (const App &a : apps)
        if (int s = score(a, q)) ranked << std::pair{s, &a};
    std::stable_sort(ranked.begin(), ranked.end(), [](auto &x, auto &y) { return x.first > y.first; });
    if (!ranked.isEmpty()) addHeader(tr("Applications"));
    for (int k = 0; k < ranked.size() && k < kAppResults; ++k) {
        const App *a = ranked[k].second;
        auto *it = new QListWidgetItem(QIcon(a->tile(32, devicePixelRatioF())), a->name, results);
        it->setData(KindRole, "app");
        it->setData(PayloadRole, a->id);
        it->setFont(uiFont(14));
        it->setSizeHint({0, kRowHeight});
    }
    fileRow = results->count();
    for (int k = 0; k < results->count(); ++k)
        if (results->item(k)->flags() & Qt::ItemIsSelectable) {
            results->setCurrentRow(k);
            break;
        }
    results->setVisible(results->count() > 0);
    layoutPanels();
    fileDelay->start();
}

void Spotlight::fileResults(const QString &q, const QStringList &paths) {
    if (q != query->text() || fileRow < 0 || paths.isEmpty() || !isVisible()) return;
    const bool hadSelection = results->currentRow() >= 0;
    while (results->count() > fileRow) delete results->takeItem(fileRow);
    addHeader(tr("Documents and folders"));
    for (const QString &p : paths) {
        auto *it = new QListWidgetItem(fileIcon(p), QFileInfo(p).fileName() + "   —  " + prettyPath(p), results);
        it->setData(KindRole, "file");
        it->setData(PayloadRole, p);
        it->setFont(uiFont(14));
        it->setSizeHint({0, kRowHeight});
    }
    if (!hadSelection) results->setCurrentRow(fileRow + 1);
    results->show();
    layoutPanels();
}

void Spotlight::updateGrid() {
    grid->clear();
    const QString q = gridQuery->text().trimmed();
    for (const App &a : apps) {
        if (!q.isEmpty() && !score(a, q)) continue;
        auto *it = new QListWidgetItem(QIcon(a.tile(96, devicePixelRatioF())), a.name, grid);
        it->setData(KindRole, "app");
        it->setData(PayloadRole, a.id);
        it->setTextAlignment(Qt::AlignHCenter | Qt::AlignTop);
        it->setSizeHint({146, 128});
    }
    if (!q.isEmpty() && grid->count()) grid->setCurrentRow(0);
}

void Spotlight::open(QListWidgetItem *item) {
    if (!item || !(item->flags() & Qt::ItemIsEnabled)) return;
    const QString kind = item->data(KindRole).toString();
    const QString payload = item->data(PayloadRole).toString();
    if (kind == "app") {
        for (const App &a : apps)
            if (a.id == payload) a.launch();
    } else if (kind == "file") {
        QDesktopServices::openUrl(QUrl::fromLocalFile(payload));
    } else if (kind == "calc") {
        QApplication::clipboard()->setText(payload);
    } else {
        return;
    }
    dismiss();
}

void Spotlight::openCurrent() {
    QListWidget *list = mode == Mode::Search ? results : grid;
    open(list->currentItem());
}

bool Spotlight::eventFilter(QObject *obj, QEvent *e) {
    if (obj == grid->viewport() && e->type() == QEvent::MouseButtonPress) {
        auto *me = static_cast<QMouseEvent *>(e);
        if (!grid->itemAt(me->position().toPoint())) {
            dismiss();
            return true;
        }
    }
    if ((obj == query || obj == gridQuery) && e->type() == QEvent::KeyPress) {
        auto *ke = static_cast<QKeyEvent *>(e);
        QListWidget *list = mode == Mode::Search ? results : grid;
        const int step = mode == Mode::Search ? 1 : 1;
        switch (ke->key()) {
        case Qt::Key_Escape:
            if (!static_cast<QLineEdit *>(obj)->text().isEmpty()) static_cast<QLineEdit *>(obj)->clear();
            else dismiss();
            return true;
        case Qt::Key_Return:
        case Qt::Key_Enter:
            openCurrent();
            return true;
        case Qt::Key_Down:
        case Qt::Key_Up: {
            const int dir = ke->key() == Qt::Key_Down ? step : -step;
            int row = list->currentRow();
            for (int n = 0; n < list->count(); ++n) {
                row = (row + dir + list->count()) % list->count();
                if (list->item(row)->flags() & Qt::ItemIsSelectable) break;
            }
            if (list->count()) list->setCurrentRow(row);
            return true;
        }
        default:
            break;
        }
    }
    return QWidget::eventFilter(obj, e);
}

void Spotlight::keyPressEvent(QKeyEvent *e) {
    if (e->key() == Qt::Key_Escape) dismiss();
    else QWidget::keyPressEvent(e);
}

void Spotlight::mousePressEvent(QMouseEvent *e) {
    // A click outside the Spotlight panel closes it, as on macOS.
    if (mode == Mode::Search && !panel->geometry().contains(e->position().toPoint())) dismiss();
    else if (mode == Mode::Launchpad) dismiss();
}

void Spotlight::layoutPanels() {
    if (mode == Mode::Search) {
        int rows = 0;
        for (int k = 0; k < results->count(); ++k) rows += results->item(k)->sizeHint().height();
        const int listH = results->isVisible() ? qMin(rows, kMaxRows * kRowHeight) + 14 : 0;
        results->setFixedHeight(listH);
        const int w = qMin(kPanelWidth, width() - 40);
        const int h = 60 + listH;
        panel->setGeometry((width() - w) / 2, height() / 4, w, h);
    } else {
        gridQuery->move((width() - gridQuery->width()) / 2, 64);
        const int cols = qMax(1, qMin(7, (width() - 160) / 150));
        const int gw = cols * 150 + 24;
        grid->setGeometry((width() - gw) / 2, 130, gw, height() - 190);
    }
}

void Spotlight::resizeEvent(QResizeEvent *) { layoutPanels(); }

void Spotlight::paintEvent(QPaintEvent *) {
    QPainter p(this);
    if (mode == Mode::Launchpad) p.fillRect(rect(), QColor(18, 18, 28, 205));
    else p.fillRect(rect(), QColor(0, 0, 0, 1));   // keep the whole surface clickable
}

}  // namespace zuno
