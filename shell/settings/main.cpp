// zuno-settings              open System Settings
// zuno-settings --page NAME  open at a page (appearance, displays, about, ...)
// zuno-settings --setup     the Setup Assistant, shown at first sign-in
// zuno-settings --apply      apply saved display and input settings; the
//                            session runs this at sign-in
#include "pages.hpp"
#include "prefs.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QHBoxLayout>
#include <QLineEdit>
#include <QListWidget>
#include <QPainter>
#include <QPainterPath>
#include <QStackedWidget>
#include <QVBoxLayout>

using namespace zuno;
using namespace zuno::settings;

namespace {

// Sidebar icon: a coloured rounded square with a white symbol, as on macOS.
QIcon sidebarIcon(Glyph g, const QColor &tint) {
    QIcon icon;
    for (int px : {22, 44}) {
        QPixmap pm(px, px);
        pm.fill(Qt::transparent);
        QPainter p(&pm);
        p.setRenderHint(QPainter::Antialiasing);
        p.fillPath(theme::squircle(QRectF(0, 0, px, px)), tint);
        drawGlyph(p, QRectF(px * 0.18, px * 0.18, px * 0.64, px * 0.64), g, Qt::white);
        icon.addPixmap(pm);
    }
    return icon;
}

QString slug(const QString &title) { return title.toLower().section(' ', 0, 0); }

}  // namespace

int main(int argc, char **argv) {
    if (argc > 1 && QByteArray(argv[1]) == "--apply") {
        QGuiApplication app(argc, argv);   // no window: apply and exit
        prefs::apply();
        return 0;
    }
    QApplication::setDesktopFileName("zuno-settings");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-settings");
    app.setApplicationDisplayName(QObject::tr("System Settings"));
    theme::apply(app);
    if (const QStringList a = app.arguments(); a.contains("--setup")) {
        const int i = a.indexOf("--step");
        return runSetup(app, i >= 0 ? a.value(i + 1).toInt() : 0);
    }

    QWidget window;
    window.setWindowTitle(QObject::tr("System Settings"));
    window.resize(880, 620);
    window.setMinimumSize(700, 480);
    auto *row = new QHBoxLayout(&window);
    row->setContentsMargins(0, 0, 0, 0);
    row->setSpacing(0);

    auto *side = new QWidget;
    side->setObjectName("side");
    side->setFixedWidth(230);
    side->setAttribute(Qt::WA_StyledBackground);
    const bool d = theme::dark();
    side->setStyleSheet(QStringLiteral(
        "#side { background: %1; border-right: 1px solid %2; }"
        "QLineEdit { background: %3; border: 1px solid %2; border-radius: 7px; padding: 5px 8px; }"
        "QListWidget { background: transparent; border: none; outline: 0; }"
        "QListWidget::item { padding: 5px 6px; border-radius: 7px; }"
        "QListWidget::item:selected { background: %4; color: white; }")
        .arg(d ? "#28282d" : "#ebebef", d ? "#3a3a40" : "#d9d9de", d ? "#1f1f23" : "#ffffff", theme::accent().name()));
    auto *sv = new QVBoxLayout(side);
    sv->setContentsMargins(12, 14, 12, 12);
    sv->setSpacing(10);
    auto *search = new QLineEdit;
    search->setPlaceholderText(QObject::tr("Search"));
    search->setClearButtonEnabled(true);
    sv->addWidget(search);
    auto *list = new QListWidget;
    list->setIconSize({22, 22});
    list->setFont(theme::uiFont(13));
    sv->addWidget(list, 1);
    row->addWidget(side);

    auto *stack = new QStackedWidget;
    row->addWidget(stack, 1);

    const QList<Page *> pages = allPages();
    for (Page *p : pages) {
        stack->addWidget(p);
        auto *it = new QListWidgetItem(sidebarIcon(p->glyph, p->tint), p->title, list);
        it->setSizeHint({0, 34});
    }
    QObject::connect(list, &QListWidget::currentRowChanged, stack, [stack, list](int r) {
        if (r >= 0 && !list->item(r)->isHidden()) stack->setCurrentIndex(r);
    });
    // Search matches page titles and the settings on each page.
    QObject::connect(search, &QLineEdit::textChanged, list, [list, pages](const QString &q) {
        int first = -1;
        for (int i = 0; i < pages.size(); ++i) {
            bool hit = q.trimmed().isEmpty();
            for (const QString &w : pages[i]->words()) hit = hit || w.contains(q.trimmed(), Qt::CaseInsensitive);
            list->item(i)->setHidden(!hit);
            if (hit && first < 0) first = i;
        }
        if (first >= 0 && list->item(list->currentRow()) && list->item(list->currentRow())->isHidden())
            list->setCurrentRow(first);
    });

    int start = 0;
    const QStringList args = app.arguments();
    if (int i = args.indexOf("--page"); i >= 0 && i + 1 < args.size())
        for (int k = 0; k < pages.size(); ++k)
            if (slug(pages[k]->title) == args[i + 1].toLower()) start = k;
    list->setCurrentRow(start);

    // A new appearance restarts Settings at the same page, so it shows the change.
    theme::restartOnAppearanceChange(app, [list, pages] {
        const int r = qMax(0, list->currentRow());
        return QStringList{"--page", r < pages.size() ? slug(pages[r]->title) : QString()};
    });
    window.show();
    return app.exec();
}
