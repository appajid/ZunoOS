// zuno-appcenter: find, install, update and remove apps.
// Linux apps come from Flathub through Flatpak. Windows and Android apps
// come in later versions.
//   zuno-appcenter [--app ID] [--page discover|installed|updates]
#include "catalog.hpp"
#include "theme.hpp"

#include <QApplication>
#include <QDesktopServices>
#include <QFile>
#include <QGridLayout>
#include <QScrollBar>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QMouseEvent>
#include <QNetworkAccessManager>
#include <QNetworkProxyFactory>
#include <QNetworkReply>
#include <QPainter>
#include <QResizeEvent>
#include <QMultiHash>
#include <QPointer>
#include <QPushButton>
#include <QScrollArea>
#include <QStackedWidget>
#include <QStandardPaths>
#include <QTimer>
#include <QVBoxLayout>

using namespace zuno;
using namespace zuno::appcenter;

namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString grey() { return theme::dark() ? "#a0a0a8" : "#6e6e76"; }
QString cardBg() { return theme::dark() ? "#2a2a2f" : "#ffffff"; }
QString pageBg() { return theme::dark() ? "#1f1f23" : "#f3f3f6"; }

QLabel *label(const QString &text, int px, int weight = QFont::Normal, bool secondary = false) {
    auto *l = new QLabel(text);
    l->setFont(theme::uiFont(px, weight));
    if (secondary) l->setStyleSheet("color:" + grey() + ";");
    return l;
}

// The app's icon on a rounded tile, as the Dock shows it.
QLabel *iconLabel(const QIcon &icon, int size) {
    const qreal dpr = 2;
    QPixmap pm(QSize(size, size) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    p.setRenderHint(QPainter::SmoothPixmapTransform);
    icon.paint(&p, QRect(0, 0, size, size));
    p.end();
    auto *l = new QLabel;
    l->setPixmap(pm);
    l->setFixedSize(size, size);
    return l;
}

// Get / Open / Installing… : a small rounded button.
QPushButton *pill(const QString &text, bool primary, bool enabled = true) {
    auto *b = new QPushButton(text);
    b->setEnabled(enabled);
    b->setCursor(Qt::PointingHandCursor);
    b->setFont(theme::uiFont(13, QFont::DemiBold));
    const QString bg = primary ? theme::accent().name() : (theme::dark() ? "#3a3a40" : "#e9e9ee");
    const QString fg = primary ? "white" : theme::accent().name();
    b->setStyleSheet(QString("QPushButton{background:%1;color:%2;border:none;border-radius:13px;padding:4px 16px;min-width:56px;}"
                             "QPushButton:disabled{background:%3;color:%4;}")
                         .arg(bg, fg, theme::dark() ? "#3a3a40" : "#e9e9ee", grey()));
    b->setFixedHeight(26);
    return b;
}

// One line of text that ends in "…" when there is no room for all of it.
class ElidedLabel : public QLabel {
public:
    explicit ElidedLabel(const QString &t) : full(t) {
        setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Preferred);
        setText(t);
    }
protected:
    void resizeEvent(QResizeEvent *e) override {
        QLabel::resizeEvent(e);
        setText(fontMetrics().elidedText(full, Qt::ElideRight, width()));
    }
private:
    QString full;
};

class Clickable : public QFrame {
public:
    std::function<void()> onClick;
protected:
    void mouseReleaseEvent(QMouseEvent *e) override {
        if (e->button() == Qt::LeftButton && rect().contains(e->position().toPoint()) && onClick) onClick();
    }
};

class Window : public QWidget {
public:
    Store store;
    QMultiHash<QString, QPointer<QPushButton>> progressPills;   // percentage buttons on the page now
    QLineEdit *searchBox = new QLineEdit;
    QListWidget *nav = new QListWidget;
    QStackedWidget *stack = new QStackedWidget;
    QScrollArea *browse = new QScrollArea, *detail = new QScrollArea;
    QString view = "discover";   // discover, installed, updates, search, category:X, app:ID
    QString back = "discover";
    QString searchPlatform;   // search results: "" for all, or one platform
    QNetworkAccessManager net;

    Window() {
        setWindowTitle(tr("App Center"));
        resize(1040, 700);
        setMinimumSize(820, 520);
        auto *row = new QHBoxLayout(this);
        row->setContentsMargins(0, 0, 0, 0);
        row->setSpacing(0);

        auto *side = new QWidget;
        side->setObjectName("side");
        side->setFixedWidth(220);
        side->setAttribute(Qt::WA_StyledBackground);
        const bool d = theme::dark();
        side->setStyleSheet(QString("#side{background:%1;border-right:1px solid %2;}"
                                    "QLineEdit{background:%3;border:1px solid %2;border-radius:7px;padding:5px 8px;}"
                                    "QListWidget{background:transparent;border:none;outline:0;}"
                                    "QListWidget::item{padding:5px 8px;border-radius:7px;}"
                                    "QListWidget::item:selected{background:%4;color:white;}")
                                .arg(d ? "#28282d" : "#ebebef", d ? "#3a3a40" : "#d9d9de", d ? "#1f1f23" : "#ffffff",
                                     theme::accent().name()));
        auto *sv = new QVBoxLayout(side);
        sv->setContentsMargins(12, 14, 12, 12);
        sv->setSpacing(10);
        searchBox->setPlaceholderText(tr("Search apps"));
        searchBox->setClearButtonEnabled(true);
        sv->addWidget(searchBox);
        nav->setFont(theme::uiFont(13));
        sv->addWidget(nav, 1);
        row->addWidget(side);

        for (QScrollArea *a : {browse, detail}) {
            a->setFrameShape(QFrame::NoFrame);
            a->setWidgetResizable(true);
            a->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
            stack->addWidget(a);
        }
        row->addWidget(stack, 1);

        fillNav();
        connect(nav, &QListWidget::currentRowChanged, this, [this](int r) {
            if (r < 0) return;
            const QString key = nav->item(r)->data(Qt::UserRole).toString();
            if (key.isEmpty()) return;
            searchBox->blockSignals(true);
            searchBox->clear();
            searchBox->blockSignals(false);
            show(key);
        });
        // Search as you type, after a short pause.
        auto *typing = new QTimer(this);
        typing->setSingleShot(true);
        typing->setInterval(250);
        connect(searchBox, &QLineEdit::textChanged, typing, qOverload<>(&QTimer::start));
        connect(typing, &QTimer::timeout, this, [this] {
            if (searchBox->text().trimmed().isEmpty()) {
                show("discover");
                return;
            }
            nav->blockSignals(true);
            nav->clearSelection();
            nav->setCurrentRow(-1);
            nav->blockSignals(false);
            show("search");
        });
        connect(&store, &Store::changed, this, [this] { refresh(); });
        connect(&store, &Store::progressChanged, this, [this](const QString &id, int pct) {
            for (const QPointer<QPushButton> &b : progressPills.values(id))
                if (b) b->setText(progressText(id, pct));
        });
        connect(&store, &Store::failed, this, [this](const QString &what, const QString &why) {
            QMessageBox::warning(this, what, why);
        });
    }

    void fillNav() {
        auto item = [this](const QString &text, const QString &key) {
            auto *it = new QListWidgetItem(text, nav);
            it->setData(Qt::UserRole, key);
            it->setSizeHint({0, 32});
            return it;
        };
        item(tr("Discover"), "discover");
        item(tr("Linux Apps"), "platform:linux");
        item(tr("Windows Apps"), "platform:windows");
        item(tr("Android Apps"), "platform:android");
        auto *gap = item({}, {});
        gap->setFlags(Qt::NoItemFlags);
        gap->setSizeHint({0, 14});
        item(tr("Installed"), "installed");
        item(tr("Updates"), "updates");
    }

    void updateBadge() {
        const int n = store.updates().size();
        for (int i = 0; i < nav->count(); ++i)
            if (nav->item(i)->data(Qt::UserRole).toString() == "updates")
                nav->item(i)->setText(n ? tr("Updates (%1)").arg(n) : tr("Updates"));
    }

    void show(const QString &v) {
        if (!view.startsWith("app:")) back = view;
        view = v;
        refresh();
        (v.startsWith("app:") ? detail : browse)->verticalScrollBar()->setValue(0);
    }

    void refresh() {
        progressPills.clear();
        updateBadge();
        if (view.startsWith("app:")) buildDetail(view.mid(4));
        else buildBrowse();
    }

    // A page body with a large title.
    QVBoxLayout *page(QScrollArea *area, const QString &title) {
        auto *body = new QWidget;
        body->setObjectName("body");
        body->setStyleSheet("#body{background:" + pageBg() + ";}");
        auto *v = new QVBoxLayout(body);
        v->setContentsMargins(28, 22, 28, 28);
        v->setSpacing(16);
        if (!title.isEmpty()) v->addWidget(label(title, 24, QFont::Bold));
        area->setWidget(body);   // the previous body is deleted
        stack->setCurrentWidget(area);
        return v;
    }

    QWidget *card(QWidget *content) {
        auto *c = new QFrame;
        c->setObjectName("card");
        c->setStyleSheet("#card{background:" + cardBg() + ";border-radius:12px;}");
        auto *v = new QVBoxLayout(c);
        v->setContentsMargins(16, 14, 16, 14);
        v->addWidget(content);
        return c;
    }

    // "45% of 650 MB" while installing; "45%" when the size is not known.
    QString progressText(const QString &id, int pct) const {
        if (pct >= 100) return tr("Unpacking…");
        const QString size = store.downloadSize(id);
        return size.isEmpty() ? QString("%1%").arg(pct) : tr("%1% of %2").arg(pct).arg(size);
    }

    // The action for an app: Get, Open, or what is happening now.
    QPushButton *actionFor(const QString &id) {
        if (const int pct = store.progress(id); pct >= 0) {
            auto *b = pill(progressText(id, pct), false, false);
            progressPills.insert(id, b);   // updated in place as the download goes on
            return b;
        }
        if (const AppInfo *a = store.find(id); a && !a->unavailable.isEmpty() && !store.isInstalled(id)) {
            auto *b = pill(tr("Get"), true, false);
            b->setToolTip(a->unavailable);
            return b;
        }
        if (store.isBusy(id)) return pill(store.isInstalled(id) ? tr("Working…") : tr("Installing…"), false, false);
        if (store.isInstalled(id)) {
            auto *b = pill(tr("Open"), false);
            connect(b, &QPushButton::clicked, this, [this, id] { store.open(id); });
            return b;
        }
        auto *b = pill(tr("Get"), true);
        connect(b, &QPushButton::clicked, this, [this, id] { store.install(id); });
        return b;
    }

    // One app in a grid: icon, name, one line about it, and Get or Open.
    QWidget *tile(const AppInfo &a) {
        auto *t = new Clickable;
        t->setObjectName("tile");
        t->setCursor(Qt::PointingHandCursor);
        t->setStyleSheet("#tile{background:" + cardBg() + ";border-radius:12px;}");
        t->setFixedHeight(92);
        auto *h = new QHBoxLayout(t);
        h->setContentsMargins(14, 12, 14, 12);
        h->setSpacing(12);
        h->addWidget(iconLabel(a.icon(), 56));
        auto *col = new QVBoxLayout;
        col->setSpacing(2);
        auto *name = new ElidedLabel(a.name);
        name->setFont(theme::uiFont(14, QFont::DemiBold));
        col->addWidget(name);
        if (a.platform == "android") store.wantIcon(a.id);
        const QString kind = a.platform == "windows" ? tr("Windows") : a.platform == "android" ? tr("Android") : QString();
        auto *sum = label(kind.isEmpty() ? a.summary : kind + QString::fromUtf8(" · ") + a.summary, 12, QFont::Normal, true);
        sum->setWordWrap(true);
        sum->setSizePolicy(QSizePolicy::Ignored, QSizePolicy::Fixed);
        sum->setAlignment(Qt::AlignTop | Qt::AlignLeft);
        sum->setFixedHeight(2 * QFontMetrics(sum->font()).lineSpacing());   // at most two lines
        col->addWidget(sum);
        col->addStretch();
        h->addLayout(col, 1);
        h->addWidget(actionFor(a.id), 0, Qt::AlignVCenter);
        const QString id = a.id;
        t->onClick = [this, id] { show("app:" + id); };
        return t;
    }

    void grid(QVBoxLayout *v, const QList<const AppInfo *> &apps, int limit) {
        auto *w = new QWidget;
        auto *g = new QGridLayout(w);
        g->setContentsMargins(0, 0, 0, 0);
        g->setSpacing(12);
        const int cols = width() > 1180 ? 3 : 2;
        for (int c = 0; c < cols; ++c) g->setColumnStretch(c, 1);   // equal columns
        for (int i = 0; i < apps.size() && i < limit; ++i) g->addWidget(tile(*apps[i]), i / cols, i % cols);
        w->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Maximum);   // no gaps on short pages
        v->addWidget(w);
    }

    void message(QVBoxLayout *v, const QString &head, const QString &text, QPushButton *button = nullptr) {
        auto *w = new QWidget;
        auto *c = new QVBoxLayout(w);
        c->setSpacing(8);
        c->addWidget(label(head, 15, QFont::DemiBold));
        auto *t = label(text, 13, QFont::Normal, true);
        t->setWordWrap(true);
        c->addWidget(t);
        if (button) c->addWidget(button, 0, Qt::AlignLeft);
        v->addWidget(card(w));
    }

    static QString platformName(const QString &p) {
        return p == "windows" ? tr("Windows Apps") : p == "android" ? tr("Android Apps") : tr("Linux Apps");
    }
    static QString categoryName(const QString &key) {
        for (auto &[k, name] : categories()) if (k == key) return name;
        return key;
    }

    // Large buttons for the categories of one platform.
    void categoryTiles(QVBoxLayout *v, const QString &platform) {
        v->addWidget(label(tr("Categories"), 17, QFont::Bold));
        auto *cats = new QWidget;
        auto *cg = new QGridLayout(cats);
        cg->setContentsMargins(0, 0, 0, 0);
        cg->setSpacing(10);
        int i = 0;
        for (auto &[key, name] : categories()) {
            if (store.search({}, key, platform).isEmpty()) continue;   // no empty categories
            auto *b = new QPushButton(name);
            b->setCursor(Qt::PointingHandCursor);
            b->setFont(theme::uiFont(14, QFont::DemiBold));
            b->setFixedHeight(56);
            b->setStyleSheet("QPushButton{background:" + cardBg() + ";border:none;border-radius:12px;text-align:left;padding-left:16px;}");
            const QString k = key;
            connect(b, &QPushButton::clicked, this, [this, k, platform] { show("category:" + platform + ":" + k); });
            cg->addWidget(b, i / 4, i % 4);
            cg->setColumnStretch(i % 4, 1);
            ++i;
        }
        cats->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Maximum);
        v->addWidget(cats);
    }

    // What to say when a platform's list is not here yet.
    void platformState(QVBoxLayout *v, const QString &platform) {
        if (platform == "linux" && !store.hasFlathub()) {
            auto *b = pill(store.isBusy("flathub") ? tr("Setting up…") : tr("Set Up Flathub"), true, !store.isBusy("flathub"));
            connect(b, &QPushButton::clicked, this, [this] { store.addFlathub(); });
            message(v, tr("Get apps from Flathub"),
                    tr("Flathub has thousands of apps for ZunoOS, such as GIMP, VLC, Spotify and Zoom. "
                       "Setting it up needs the internet and your password."), b);
        } else if (platform == "linux" && store.flathubCount() == 0) {
            message(v, store.isBusy("catalog") ? tr("Getting the list of apps…") : tr("No list of apps yet"),
                    store.isBusy("catalog") ? tr("This takes a minute the first time.")
                                            : tr("Connect to the internet; the list downloads by itself."));
        } else if (platform == "android" && store.count("android") == 0) {
            message(v, store.androidCatalogBusy() ? tr("Getting the list of Android apps…") : tr("No list of Android apps yet"),
                    store.androidCatalogBusy() ? tr("The list comes from F-Droid, the store of free and open-source Android apps. "
                                                    "This takes a minute the first time.")
                                               : tr("Connect to the internet; the list downloads by itself when the App Center opens."));
        } else if (platform == "windows") {
            message(v, tr("Windows programs"),
                    tr("These Windows programs usually work well on ZunoOS. Each is downloaded from its maker, "
                       "checked, and installed in a space of its own. To install another Windows program, "
                       "double-click its installer in Files."));
        }
    }

    void buildBrowse() {
        const QString q = searchBox->text().trimmed();
        QString title = tr("Discover"), platform, cat;
        if (view == "installed") title = tr("Installed");
        else if (view == "updates") title = tr("Updates");
        else if (view == "search") title = tr("Results for “%1”").arg(q);
        else if (view.startsWith("platform:")) {
            platform = view.mid(9);
            title = platformName(platform);
        } else if (view.startsWith("category:")) {
            platform = view.section(':', 1, 1);
            cat = view.section(':', 2);
            title = categoryName(cat) + QString::fromUtf8(" — ") + platformName(platform);
        }
        QVBoxLayout *v = page(browse, title);

        if (view == "installed") buildInstalled(v);
        else if (view == "updates") buildUpdates(v);
        else if (view == "discover") {
            platformState(v, "linux");
            if (const auto top = store.featured(); !top.isEmpty()) {
                v->addWidget(label(tr("Popular apps"), 17, QFont::Bold));
                grid(v, top, 18);
            }
            // The three kinds of apps, as large buttons.
            auto *kinds = new QWidget;
            auto *kg = new QHBoxLayout(kinds);
            kg->setContentsMargins(0, 0, 0, 0);
            kg->setSpacing(10);
            for (const QString &p : {QString("linux"), QString("windows"), QString("android")}) {
                auto *b = new QPushButton(platformName(p));
                b->setCursor(Qt::PointingHandCursor);
                b->setFont(theme::uiFont(15, QFont::DemiBold));
                b->setFixedHeight(64);
                b->setStyleSheet("QPushButton{background:" + cardBg() + ";border:none;border-radius:12px;}");
                connect(b, &QPushButton::clicked, this, [this, p] { selectNav("platform:" + p); });
                kg->addWidget(b, 1);
            }
            v->addWidget(label(tr("Browse"), 17, QFont::Bold));
            v->addWidget(kinds);
        } else if (view.startsWith("platform:")) {
            platformState(v, platform);
            if (const auto top = store.featured(platform); !top.isEmpty()) {
                v->addWidget(label(platform == "windows" ? tr("Programs") : tr("Popular apps"), 17, QFont::Bold));
                grid(v, top, 18);
            }
            if (platform != "windows") categoryTiles(v, platform);
        } else {
            if (view == "search") {
                // Show results from all three kinds of apps, or one.
                auto *chips = new QWidget;
                auto *ch = new QHBoxLayout(chips);
                ch->setContentsMargins(0, 0, 0, 0);
                ch->setSpacing(6);
                const QList<std::pair<QString, QString>> opts{{"", tr("All")}, {"linux", tr("Linux")},
                                                              {"windows", tr("Windows")}, {"android", tr("Android")}};
                for (auto &[key, name] : opts) {
                    auto *b = pill(name, key == searchPlatform);
                    const QString k = key;
                    connect(b, &QPushButton::clicked, this, [this, k] {
                        searchPlatform = k;
                        refresh();
                    });
                    ch->addWidget(b);
                }
                ch->addStretch();
                v->addWidget(chips);
            }
            const auto hits = view == "search" ? store.search(q, {}, searchPlatform) : store.search({}, cat, platform);
            if (hits.isEmpty()) message(v, tr("Nothing found"), tr("Try another word, or check the spelling."));
            else {
                if (hits.size() > 60) v->addWidget(label(tr("The first 60 of %1 apps").arg(hits.size()), 12, QFont::Normal, true));
                grid(v, hits, 60);
            }
        }
        v->addStretch();
    }

    void selectNav(const QString &key) {
        for (int i = 0; i < nav->count(); ++i)
            if (nav->item(i)->data(Qt::UserRole).toString() == key) nav->setCurrentRow(i);
    }

    // A row in a list card: icon, name and detail, then buttons.
    QWidget *listRow(const QIcon &icon, const QString &name, const QString &detailText, QList<QWidget *> buttons,
                     std::function<void()> onClick = {}) {
        auto *r = new Clickable;
        if (onClick) {
            r->onClick = onClick;
            r->setCursor(Qt::PointingHandCursor);
        }
        auto *h = new QHBoxLayout(r);
        h->setContentsMargins(0, 6, 0, 6);
        h->setSpacing(12);
        h->addWidget(iconLabel(icon, 40));
        auto *col = new QVBoxLayout;
        col->setSpacing(1);
        col->addWidget(label(name, 13, QFont::DemiBold));
        if (!detailText.isEmpty()) col->addWidget(label(detailText, 12, QFont::Normal, true));
        h->addLayout(col, 1);
        for (QWidget *b : buttons) h->addWidget(b);
        return r;
    }

    QIcon iconFor(const QString &id) const {
        if (id.startsWith("windows:")) return QIcon::fromTheme("zuno-windows-app");
        if (id.startsWith("android:")) {
            // Waydroid saves each app's icon next to its Launchpad entry's Icon= path.
            const QString f = QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation) + "/waydroid." + id.mid(8) + ".desktop";
            QFile d(f);
            if (d.open(QIODevice::ReadOnly))
                for (const QString &l : QString::fromUtf8(d.readAll()).split('\n'))
                    if (l.startsWith("Icon=")) return QIcon(l.mid(5));
            return QIcon::fromTheme("zuno-android-app");
        }
        if (const AppInfo *a = store.find(id)) return a->icon();
        const QIcon i = QIcon::fromTheme(id);
        return i.isNull() ? QIcon::fromTheme("application-x-executable") : i;
    }

    void buildInstalled(QVBoxLayout *v) {
        if (store.installed().isEmpty()) {
            message(v, tr("No apps from the App Center yet"), tr("Apps you get here are listed on this page."));
            return;
        }
        auto *w = new QWidget;
        auto *col = new QVBoxLayout(w);
        col->setContentsMargins(0, 0, 0, 0);
        for (const Installed &a : store.installed()) {
            const QString id = a.id, name = a.name;
            QList<QWidget *> buttons;
            if (store.isBusy(id)) buttons << pill(tr("Working…"), false, false);
            else {
                auto *open = pill(tr("Open"), false);
                connect(open, &QPushButton::clicked, this, [this, id] { store.open(id); });
                auto *rm = pill(tr("Remove"), false);
                connect(rm, &QPushButton::clicked, this, [this, id, name] { confirmRemove(id, name); });
                buttons << open << rm;
            }
            QString detailText = a.version;
            if (!a.size.isEmpty()) detailText += (detailText.isEmpty() ? "" : " · ") + a.size;
            col->addWidget(listRow(iconFor(id), name, detailText, buttons,
                                   store.find(id) ? std::function<void()>([this, id] { show("app:" + id); }) : nullptr));
        }
        v->addWidget(card(w));
    }

    void buildUpdates(QVBoxLayout *v) {
        if (!store.hasFlathub()) {
            message(v, tr("No updates"), tr("Apps from the App Center are updated here."));
            return;
        }
        if (store.updates().isEmpty()) {
            message(v, tr("Your apps are up to date"), tr("ZunoOS looks for new versions every time the App Center opens."));
            return;
        }
        auto *all = pill(store.isBusy("*") ? tr("Updating…") : tr("Update All"), true, !store.isBusy("*"));
        connect(all, &QPushButton::clicked, this, [this] { store.update(); });
        v->addWidget(all, 0, Qt::AlignLeft);
        auto *w = new QWidget;
        auto *col = new QVBoxLayout(w);
        col->setContentsMargins(0, 0, 0, 0);
        for (const Update &u : store.updates()) {
            const QString id = u.id;
            QWidget *b;
            if (store.isBusy(id)) b = pill(tr("Updating…"), false, false);
            else {
                auto *p = pill(tr("Update"), false);
                connect(p, &QPushButton::clicked, this, [this, id] { store.update(id); });
                b = p;
            }
            col->addWidget(listRow(iconFor(id), u.name, u.version.isEmpty() ? QString() : tr("Version %1").arg(u.version), {b}));
        }
        v->addWidget(card(w));
    }

    void confirmRemove(const QString &id, const QString &name) {
        QMessageBox box(QMessageBox::Question, tr("Remove App"),
                        tr("Remove “%1”?").arg(name), QMessageBox::Cancel, this);
        box.setInformativeText(tr("Your documents made with it are kept."));
        auto *rm = box.addButton(tr("Remove"), QMessageBox::DestructiveRole);
        box.exec();
        if (box.clickedButton() == rm) store.remove(id);
    }

    void buildDetail(const QString &id) {
        QVBoxLayout *v = page(detail, {});
        const AppInfo *a = store.find(id);
        auto *backBtn = new QPushButton(QString::fromUtf8("‹ ") + tr("Back"));
        backBtn->setCursor(Qt::PointingHandCursor);
        backBtn->setFlat(true);
        backBtn->setFont(theme::uiFont(13));
        backBtn->setStyleSheet("QPushButton{color:" + theme::accent().name() + ";border:none;text-align:left;}");
        connect(backBtn, &QPushButton::clicked, this, [this] { show(back); });
        v->addWidget(backBtn, 0, Qt::AlignLeft);
        if (!a) {
            message(v, tr("App not found"), tr("This app is not in the list from Flathub."));
            v->addStretch();
            return;
        }
        auto *head = new QHBoxLayout;
        head->setSpacing(20);
        head->addWidget(iconLabel(a->icon(), 112));
        auto *col = new QVBoxLayout;
        col->setSpacing(4);
        col->addStretch();
        auto *name = label(a->name, 26, QFont::Bold);
        name->setWordWrap(true);
        col->addWidget(name);
        if (!a->developer.isEmpty()) col->addWidget(label(a->developer, 13, QFont::Normal, true));
        auto *sum = label(a->summary, 14);
        sum->setWordWrap(true);
        col->addWidget(sum);
        auto *buttons = new QHBoxLayout;
        buttons->setSpacing(8);
        buttons->addWidget(actionFor(a->id));
        if (store.isInstalled(a->id) && !store.isBusy(a->id)) {
            auto *rm = pill(tr("Remove"), false);
            const QString n = a->name, i = a->id;
            connect(rm, &QPushButton::clicked, this, [this, i, n] { confirmRemove(i, n); });
            buttons->addWidget(rm);
        }
        buttons->addStretch();
        col->addSpacing(6);
        col->addLayout(buttons);
        col->addStretch();
        head->addLayout(col, 1);
        v->addLayout(head);

        // The screenshot loads in the background; a grey box stands in for it.
        if (!a->screenshot.isEmpty()) {
            auto *shot = new QLabel;
            shot->setAlignment(Qt::AlignCenter);
            shot->setMinimumHeight(200);
            shot->setStyleSheet("background:" + cardBg() + ";border-radius:12px;color:" + grey() + ";");
            shot->setText(tr("Loading picture…"));
            v->addWidget(shot);
            QPointer<QLabel> guard(shot);
            QNetworkReply *r = net.get(QNetworkRequest(QUrl(a->screenshot)));
            connect(r, &QNetworkReply::finished, this, [r, guard] {
                r->deleteLater();
                if (!guard) return;
                QPixmap pm;
                if (r->error() != QNetworkReply::NoError || !pm.loadFromData(r->readAll())) {
                    guard->hide();
                    return;
                }
                const qreal dpr = guard->devicePixelRatioF();
                const int w = qMin(760, pm.width());
                QPixmap scaled = pm.scaledToWidth(int(w * dpr), Qt::SmoothTransformation);
                scaled.setDevicePixelRatio(dpr);
                guard->setText({});
                guard->setPixmap(scaled);
                guard->setStyleSheet({});
                guard->setMinimumHeight(0);
            });
        }

        if (!a->unavailable.isEmpty() && !store.isInstalled(a->id))
            message(v, tr("Not available on this computer yet"), a->unavailable);

        if (!a->description.isEmpty()) {
            auto *about = new QWidget;
            auto *ac = new QVBoxLayout(about);
            ac->setContentsMargins(0, 0, 0, 0);
            ac->setSpacing(8);
            for (const QString &p : a->description) {
                auto *l = label(p, 13);
                l->setWordWrap(true);
                l->setTextInteractionFlags(Qt::TextSelectableByMouse);
                ac->addWidget(l);
            }
            v->addWidget(card(about));
        }

        auto *info = new QWidget;
        auto *ic = new QVBoxLayout(info);
        ic->setContentsMargins(0, 0, 0, 0);
        ic->setSpacing(6);
        auto infoRow = [ic](const QString &k, QWidget *val) {
            auto *h = new QHBoxLayout;
            h->addWidget(label(k, 13, QFont::Normal, true));
            h->addStretch();
            h->addWidget(val);
            ic->addLayout(h);
        };
        if (!a->license.isEmpty()) infoRow(tr("Licence"), label(a->license, 13));
        if (!a->homepage.isEmpty()) {
            auto *link = new QLabel(QString("<a href=\"%1\">%2</a>").arg(a->homepage.toHtmlEscaped(), tr("Website")));
            link->setFont(theme::uiFont(13));
            link->setOpenExternalLinks(true);
            infoRow(tr("Developer website"), link);
        }
        if (a->platform == "android") store.wantIcon(a->id);
        if (!a->version.isEmpty()) infoRow(tr("Version"), label(a->version, 13));
        const QString source = a->source == "zunoos" ? tr("%1 on GitHub, offered by ZunoOS").arg(a->github)
                             : a->source == "winget" ? tr("The maker's website, as listed in the winget catalogue")
                             : a->source == "fdroid" ? QString("F-Droid")
                                                     : QString("Flathub");
        infoRow(tr("Kind"), label(a->platform == "windows" ? tr("Windows app") : a->platform == "android" ? tr("Android app") : tr("Linux app"), 13));
        infoRow(tr("Source"), label(source, 13));
        v->addWidget(card(info));
        v->addStretch();
    }
};

}  // namespace

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-appcenter");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-appcenter");
    app.setApplicationDisplayName(QObject::tr("App Center"));
    theme::apply(app);
    QNetworkProxyFactory::setUseSystemConfiguration(true);   // follow the system's proxy, if any

    Window w;
    const QStringList args = app.arguments();
    QString start = "discover";
    if (int i = args.indexOf("--page"); i >= 0) start = args.value(i + 1, start);
    if (int i = args.indexOf("--app"); i >= 0) start = "app:" + args.value(i + 1);
    w.selectNav(start.startsWith("app:") ? "discover" : start);
    w.show(start);
    w.QWidget::show();
    QTimer::singleShot(0, &w, [&w] { w.store.load(); });
    theme::restartOnAppearanceChange(app, [&w] {
        return w.view.startsWith("app:") ? QStringList{"--app", w.view.mid(4)} : QStringList{"--page", w.view};
    });
    return app.exec();
}
