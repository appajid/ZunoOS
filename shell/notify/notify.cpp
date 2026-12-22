#include "notify.hpp"

#include "apps.hpp"
#include "theme.hpp"

#include <QDBusConnection>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QRegularExpression>
#include <QSettings>
#include <QStandardPaths>
#include <QTextDocumentFragment>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>
#include <QWindow>

namespace zuno {
namespace {

using namespace theme;

constexpr int kDefaultTimeoutMs = 5000;

QString confPath() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos/notifications.conf";
}

// Senders may use a little markup (b, i, u, a). Banners show plain text.
QString plain(const QString &s) {
    QString t = s;
    t.replace(QRegularExpression("<br\\s*/?>", QRegularExpression::CaseInsensitiveOption), "\n");
    t.replace('\n', "<br>");
    return QTextDocumentFragment::fromHtml(t).toPlainText().trimmed();
}

QPixmap iconFor(const QString &app, const QString &icon, const QVariantMap &hints, int px, qreal dpr) {
    const QString entry = hints.value("desktop-entry").toString();
    if (!entry.isEmpty())
        if (auto a = findApp(entry)) return a->tile(px, dpr);
    QString name = hints.value("image-path").toString();
    if (name.isEmpty()) name = icon;
    if (name.startsWith("file://")) name = name.mid(7);
    if (!name.isEmpty() && QFileInfo(name).isAbsolute() && QFileInfo::exists(name)) {
        QPixmap pm(name);
        if (!pm.isNull()) return pm.scaled(QSize(px, px) * dpr, Qt::KeepAspectRatio, Qt::SmoothTransformation);
    }
    App a;
    a.id = app.isEmpty() ? QStringLiteral("notification") : app;
    a.iconName = name.isEmpty() ? QStringLiteral("dialog-information") : name;
    return a.tile(px, dpr);
}

}  // namespace

// ------------------------------------------------------------------ banner

class Banner : public QWidget {
public:
    uint id;
    QStringList actions;   // key, label, key, label...
    QTimer timer;
    std::function<void(Banner *, uint reason, const QString &action)> done;

    Banner(uint id_, QWidget *parent) : QWidget(parent), id(id_) {
        setFixedWidth(Notifier::kWidth);
        setCursor(Qt::PointingHandCursor);
        timer.setSingleShot(true);
        QObject::connect(&timer, &QTimer::timeout, this, [this] { done(this, Notifier::Expired, {}); });
        auto *row = new QHBoxLayout(this);
        row->setContentsMargins(14, 12, 12, 12);
        row->setSpacing(12);
        icon = new QLabel(this);
        icon->setFixedSize(38, 38);
        row->addWidget(icon, 0, Qt::AlignTop);
        auto *col = new QVBoxLayout;
        col->setSpacing(2);
        title = new QLabel(this);
        title->setFont(uiFont(13, QFont::DemiBold));
        body = new QLabel(this);
        body->setFont(uiFont(13));
        body->setWordWrap(true);
        body->setMaximumHeight(4 * 18);
        for (QLabel *l : {title, body}) {
            QPalette p = l->palette();
            p.setColor(QPalette::WindowText, text());
            l->setPalette(p);
            l->setTextFormat(Qt::PlainText);
        }
        col->addWidget(title);
        col->addWidget(body);
        buttons = new QHBoxLayout;
        buttons->setSpacing(6);
        col->addLayout(buttons);
        row->addLayout(col, 1);
        auto *x = new QToolButton(this);
        x->setText(QStringLiteral("✕"));
        x->setAutoRaise(true);
        x->setFixedSize(20, 20);
        x->setToolTip(tr("Close"));
        x->setStyleSheet(QStringLiteral("QToolButton{border:none;color:%1;font-size:11px;}").arg(secondaryText().name()));
        QObject::connect(x, &QToolButton::clicked, this, [this] { done(this, Notifier::Dismissed, {}); });
        row->addWidget(x, 0, Qt::AlignTop);
    }

    void fill(const QPixmap &pm, const QString &app, const QString &summary, const QString &text_,
              const QStringList &acts, int timeoutMs) {
        icon->setPixmap(pm);
        icon->setScaledContents(true);
        title->setText(summary.isEmpty() ? app : summary);
        body->setText(text_);
        body->setVisible(!text_.isEmpty());
        actions = acts;
        while (QLayoutItem *i = buttons->takeAt(0)) {
            delete i->widget();
            delete i;
        }
        for (int k = 0; k + 1 < acts.size(); k += 2) {
            if (acts[k] == "default") continue;   // the banner itself is the default action
            auto *b = new QToolButton(this);
            b->setText(acts[k + 1]);
            b->setStyleSheet(QStringLiteral(
                "QToolButton{border:1px solid %1;border-radius:6px;padding:3px 10px;color:%2;}")
                .arg(dark() ? "#5a5a62" : "#c8c8cf", text().name()));
            const QString key = acts[k];
            QObject::connect(b, &QToolButton::clicked, this, [this, key] { done(this, Notifier::Dismissed, key); });
            buttons->addWidget(b);
        }
        buttons->addStretch(1);
        if (timeoutMs > 0) timer.start(timeoutMs);
        else timer.stop();
        adjustSize();
    }

protected:
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        QPainterPath path;
        path.addRoundedRect(QRectF(rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14);
        p.fillPath(path, dark() ? QColor(44, 44, 50, 240) : QColor(248, 248, 250, 242));
        p.setPen(QPen(dark() ? QColor(255, 255, 255, 30) : QColor(0, 0, 0, 30), 1));
        p.drawPath(path);
    }
    void enterEvent(QEnterEvent *) override { remaining = timer.remainingTime(); timer.stop(); }
    void leaveEvent(QEvent *) override { if (remaining > 0) timer.start(qMax(remaining, 1500)); }
    void mouseReleaseEvent(QMouseEvent *e) override {
        if (e->button() == Qt::LeftButton)
            done(this, Notifier::Dismissed, actions.contains("default") ? QStringLiteral("default") : QString());
    }

private:
    QLabel *icon, *title, *body;
    QHBoxLayout *buttons;
    int remaining = -1;
};

// ------------------------------------------------------------------ notifier

Notifier::Notifier(QWidget *parent) : QWidget(parent) {
    column = new QVBoxLayout(this);
    column->setContentsMargins(0, 8, 8, 8);
    column->setSpacing(8);
    column->setAlignment(Qt::AlignTop);
    // A fixed size that fits the full stack. Resizing a mapped surface for each
    // banner is fragile; instead the input mask follows the banners.
    setFixedSize(kWidth + 8, kMaxBanners * 150 + 16);
    dnd = QSettings(confPath(), QSettings::IniFormat).value("doNotDisturb", false).toBool();
}

uint Notifier::notify(const QString &app, uint replaces, const QString &icon, const QString &summary,
                      const QString &body, const QStringList &actions, const QVariantMap &hints, int timeout) {
    const uint id = replaces && banners.contains(replaces) ? replaces : nextId++;
    const bool urgent = hints.value("urgency").toUInt() == 2;
    // Do Not Disturb lets only critical notices through (low battery, for example).
    if (dnd && !urgent) return id;

    Banner *b = banners.value(id);
    if (!b) {
        b = new Banner(id, this);
        b->done = [this](Banner *x, uint reason, const QString &action) {
            const uint bid = x->id;
            if (!action.isEmpty()) emit ActionInvoked(bid, action);
            close(bid, reason);
        };
        banners.insert(id, b);
        column->insertWidget(0, b);   // newest on top
    }
    const int ms = timeout < 0 ? (urgent ? 0 : kDefaultTimeoutMs) : timeout;
    b->fill(iconFor(app, icon, hints, 38, devicePixelRatioF()), app, plain(summary), plain(body), actions, ms);
    // Keep the stack short; the oldest banner leaves first.
    while (banners.size() > kMaxBanners) close(banners.firstKey(), Expired);
    relayout();
    return id;
}

void Notifier::close(uint id, uint reason) {
    auto b = banners.take(id);
    if (!b) return;
    b->hide();
    b->deleteLater();
    emit NotificationClosed(id, reason);
    QTimer::singleShot(0, this, &Notifier::relayout);
}

void Notifier::setDoNotDisturb(bool on) {
    if (dnd == on) return;
    dnd = on;
    QSettings(confPath(), QSettings::IniFormat).setValue("doNotDisturb", on);
    emit doNotDisturbChanged(on);
}

void Notifier::relayout() {
    if (banners.isEmpty()) {
        hide();
        return;
    }
    column->activate();
    QRegion area;
    for (const auto &b : banners)
        if (b) area += b->geometry();
    if (!isVisible()) show();
    if (windowHandle()) windowHandle()->setMask(area);
    update();
}

// ------------------------------------------------------------------ D-Bus

NotificationsAdaptor::NotificationsAdaptor(Notifier *n_) : QDBusAbstractAdaptor(n_), n(n_) {
    connect(n, &Notifier::NotificationClosed, this, &NotificationsAdaptor::NotificationClosed);
    connect(n, &Notifier::ActionInvoked, this, &NotificationsAdaptor::ActionInvoked);
}

QStringList NotificationsAdaptor::GetCapabilities() { return {"body", "actions", "icon-static", "persistence"}; }

uint NotificationsAdaptor::Notify(const QString &app_name, uint replaces_id, const QString &app_icon,
                                  const QString &summary, const QString &body, const QStringList &actions,
                                  const QVariantMap &hints, int expire_timeout) {
    return n->notify(app_name, replaces_id, app_icon, summary, body, actions, hints, expire_timeout);
}

void NotificationsAdaptor::CloseNotification(uint id) { n->close(id, Notifier::Closed); }

QString NotificationsAdaptor::GetServerInformation(QString &vendor, QString &version, QString &spec_version) {
    vendor = "ZunoOS";
    version = "1.0";
    spec_version = "1.2";
    return "zuno-notify";
}

ZunoNotificationsAdaptor::ZunoNotificationsAdaptor(Notifier *n_) : QDBusAbstractAdaptor(n_), n(n_) {
    connect(n, &Notifier::doNotDisturbChanged, this, &ZunoNotificationsAdaptor::DoNotDisturbChanged);
}
bool ZunoNotificationsAdaptor::doNotDisturb() const { return n->doNotDisturb(); }
void ZunoNotificationsAdaptor::setDoNotDisturb(bool on) { n->setDoNotDisturb(on); }

}  // namespace zuno
