#include "greeter.hpp"

#include "theme.hpp"

#include <QApplication>
#include <QDateTime>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QDBusReply>
#include <QFile>
#include <QHBoxLayout>
#include <QImageReader>
#include <QJsonArray>
#include <QJsonDocument>
#include <QLabel>
#include <QLineEdit>
#include <QPainter>
#include <QPainterPath>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>

namespace zuno {
namespace {

using namespace theme;

QLabel *whiteLabel(const QString &s, int px, int weight = QFont::Normal) {
    auto *l = new QLabel(s);
    l->setFont(uiFont(px, weight));
    l->setAlignment(Qt::AlignCenter);
    QPalette p = l->palette();
    p.setColor(QPalette::WindowText, Qt::white);
    l->setPalette(p);
    return l;
}

QColor avatarColor(const QString &user) {
    const QList<QColor> c = accentChoices();
    return c[qHash(user) % (c.size() - 1)];   // the last choice is grey
}

}  // namespace

// ------------------------------------------------------------------ greetd

Greetd::Greetd(QObject *parent) : QObject(parent) {
    connect(&sock, &QLocalSocket::readyRead, this, [this] {
        buffer += sock.readAll();
        while (buffer.size() >= 4) {
            quint32 n;
            memcpy(&n, buffer.constData(), 4);   // native byte order, as greetd uses
            if (n > 1 << 20) { sock.abort(); emit lost(); return; }
            if (buffer.size() < int(4 + n)) return;
            const QJsonObject o = QJsonDocument::fromJson(buffer.mid(4, n)).object();
            buffer.remove(0, 4 + n);
            emit reply(o);
        }
    });
    connect(&sock, &QLocalSocket::disconnected, this, &Greetd::lost);
}

bool Greetd::connectToDaemon() {
    const QString path = qEnvironmentVariable("GREETD_SOCK");
    if (path.isEmpty()) return false;
    sock.connectToServer(path);
    return sock.waitForConnected(2000);
}

void Greetd::send(const QJsonObject &request) {
    const QByteArray body = QJsonDocument(request).toJson(QJsonDocument::Compact);
    const quint32 n = body.size();
    sock.write(reinterpret_cast<const char *>(&n), 4);
    sock.write(body);
    sock.flush();
}

// ------------------------------------------------------------------ accounts

QList<Account> loginAccounts() {
    QList<Account> list;
    QFile f(qEnvironmentVariable("ZUNO_GREETER_PASSWD", "/etc/passwd"));
    if (!f.open(QIODevice::ReadOnly)) return list;
    for (const QByteArray &raw : f.readAll().split('\n')) {
        const QList<QByteArray> p = raw.split(':');
        if (p.size() < 7) continue;
        const int uid = p[2].toInt();
        const QByteArray shell = p[6];
        if (uid < 1000 || uid >= 60000 || shell.endsWith("nologin") || shell.endsWith("false")) continue;
        Account a;
        a.user = QString::fromUtf8(p[0]);
        a.name = QString::fromUtf8(p[4]).section(',', 0, 0).trimmed();
        if (a.name.isEmpty()) a.name = a.user;
        list << a;
    }
    return list;
}

// ------------------------------------------------------------------ greeter

Greeter::Greeter(QWidget *parent) : QWidget(parent), greetd(new Greetd(this)) {
    accounts = loginAccounts();
    setCursor(Qt::ArrowCursor);
    // The desktop picture, softened: scaled down and up again blurs it cheaply.
    QImageReader r(qEnvironmentVariable("ZUNO_GREETER_WALLPAPER", "/usr/share/zunoos/wallpapers/default.jpg"));
    r.setScaledSize(QSize(96, 60));
    const QImage small = r.read();
    if (!small.isNull()) background = QPixmap::fromImage(small.scaled(1920, 1200, Qt::IgnoreAspectRatio, Qt::SmoothTransformation));

    auto *col = new QVBoxLayout(this);
    col->setContentsMargins(0, 60, 0, 40);
    col->setSpacing(6);
    date = whiteLabel({}, 20, QFont::DemiBold);
    clock = whiteLabel({}, 86, QFont::DemiBold);
    col->addWidget(date);
    col->addWidget(clock);
    col->addStretch(1);
    picture = new QLabel;
    picture->setAlignment(Qt::AlignCenter);
    col->addWidget(picture);
    name = whiteLabel({}, 20, QFont::DemiBold);
    col->addWidget(name);
    col->addSpacing(8);
    password = new QLineEdit;
    password->setEchoMode(QLineEdit::Password);
    password->setPlaceholderText(tr("Enter Password"));
    password->setFixedWidth(230);
    password->setAlignment(Qt::AlignCenter);
    QPalette pp = password->palette();
    pp.setColor(QPalette::PlaceholderText, QColor(255, 255, 255, 170));   // readable on any picture
    password->setPalette(pp);
    password->setStyleSheet("QLineEdit { background: rgba(255,255,255,60); color: white; border: 1px solid rgba(255,255,255,90);"
                            " border-radius: 14px; padding: 5px 12px; font-size: 14px; }");
    col->addWidget(password, 0, Qt::AlignHCenter);
    message = whiteLabel({}, 13);
    message->setMinimumHeight(22);
    col->addWidget(message);
    col->addStretch(1);

    auto *bottom = new QHBoxLayout;
    bottom->setSpacing(36);
    bottom->addStretch(1);
    others = new QHBoxLayout;
    others->setSpacing(18);
    bottom->addLayout(others);
    auto powerButton = [this, bottom](const QString &label, const QString &method) {
        auto *b = new QToolButton;
        b->setText(label);
        b->setCursor(Qt::PointingHandCursor);
        b->setStyleSheet("QToolButton { color: white; background: rgba(255,255,255,40); border: none;"
                         " border-radius: 10px; padding: 7px 14px; font-size: 13px; }"
                         "QToolButton:hover { background: rgba(255,255,255,70); }");
        connect(b, &QToolButton::clicked, this, [this, method] { power(method); });
        bottom->addWidget(b);
    };
    powerButton(tr("Restart"), "Reboot");
    powerButton(tr("Shut Down"), "PowerOff");
    bottom->addStretch(1);
    col->addLayout(bottom);

    // Other accounts, as small buttons beside the power buttons.
    for (int i = 0; i < accounts.size() && accounts.size() > 1; ++i) {
        auto *b = new QToolButton;
        b->setIcon(QIcon(avatar(accounts[i], 36)));
        b->setIconSize({36, 36});
        b->setText(accounts[i].name);
        b->setToolButtonStyle(Qt::ToolButtonTextUnderIcon);
        b->setStyleSheet("QToolButton { color: white; border: none; font-size: 12px; }");
        connect(b, &QToolButton::clicked, this, [this, i] { choose(i); });
        others->addWidget(b);
    }

    auto *tick = new QTimer(this);
    auto update = [this] {
        const QDateTime now = QDateTime::currentDateTime();
        const QLocale loc;
        date->setText(loc.toString(now, "dddd d MMMM"));
        QString fmt = loc.timeFormat(QLocale::ShortFormat);
        fmt.remove(":ss");
        clock->setText(loc.toString(now.time(), fmt));
    };
    connect(tick, &QTimer::timeout, this, update);
    tick->start(1000);
    update();

    connect(password, &QLineEdit::returnPressed, this, &Greeter::signIn);
    connect(greetd, &Greetd::reply, this, &Greeter::onReply);
    connect(greetd, &Greetd::lost, this, [this] { fail(tr("The login service stopped. Restart the computer.")); });
    if (!greetd->connectToDaemon()) message->setText(tr("The login service is not running."));
    if (accounts.isEmpty()) {
        name->setText(tr("No accounts"));
        password->setEnabled(false);
    } else {
        choose(0);
    }
}

QPixmap Greeter::avatar(const Account &a, int px) const {
    // Initials on a colour from the ZunoOS palette, until accounts have pictures.
    const qreal dpr = devicePixelRatioF();
    QPixmap pm(QSize(px, px) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    QLinearGradient g(0, 0, 0, px);
    const QColor c = avatarColor(a.user);
    g.setColorAt(0, c.lighter(125));
    g.setColorAt(1, c);
    p.setBrush(g);
    p.setPen(QPen(QColor(255, 255, 255, 160), qMax(1.0, px / 40.0)));
    p.drawEllipse(QRectF(1, 1, px - 2, px - 2));
    QString initials;
    for (const QString &w : a.name.split(' ', Qt::SkipEmptyParts).mid(0, 2)) initials += w.left(1).toUpper();
    p.setPen(Qt::white);
    p.setFont(uiFont(px * 2 / 5, QFont::DemiBold));
    p.drawText(QRectF(0, 0, px, px), Qt::AlignCenter, initials);
    return pm;
}

void Greeter::choose(int index) {
    if (state != State::Idle) greetd->send({{"type", "cancel_session"}});
    state = State::Idle;
    current = index;
    picture->setPixmap(avatar(accounts[index], 110));
    name->setText(accounts[index].name);
    password->clear();
    message->clear();
    password->setFocus();
}

void Greeter::signIn() {
    if (accounts.isEmpty() || state != State::Idle) return;
    password->setEnabled(false);
    message->clear();
    state = State::Creating;
    greetd->send({{"type", "create_session"}, {"username", accounts[current].user}});
}

void Greeter::onReply(const QJsonObject &r) {
    const QString type = r["type"].toString();
    if (type == "auth_message") {
        const QString kind = r["auth_message_type"].toString();
        if (kind == "secret" || kind == "visible") {
            state = State::Answering;
            greetd->send({{"type", "post_auth_message_response"}, {"response", password->text()}});
        } else {   // info or error from PAM: show it and continue
            message->setText(r["auth_message"].toString());
            greetd->send({{"type", "post_auth_message_response"}});
        }
    } else if (type == "success") {
        // "success" also answers cancel_session; only a login in progress counts.
        if (state == State::Starting) {
            QApplication::quit();   // greetd starts the desktop
        } else if (state == State::Creating || state == State::Answering) {
            state = State::Starting;
            greetd->send({{"type", "start_session"}, {"cmd", QJsonArray{"zuno-session"}}, {"env", QJsonArray{}}});
        }
    } else if (type == "error") {
        greetd->send({{"type", "cancel_session"}});
        fail(r["error_type"].toString() == "auth_error" ? tr("Wrong password. Try again.")
                                                         : r["description"].toString());
    }
}

void Greeter::fail(const QString &text) {
    state = State::Idle;
    message->setText(text);
    password->setEnabled(true);
    password->selectAll();
    password->setFocus();
    // A small shake, as on macOS, says "no" without a dialog.
    const QPoint home = password->pos();
    auto *t = new QTimer(this);
    int step = 0;
    connect(t, &QTimer::timeout, this, [=]() mutable {
        static const int dx[] = {-10, 10, -8, 8, -4, 4, 0};
        password->move(home + QPoint(dx[step], 0));
        if (++step == 7) t->deleteLater();
    });
    t->start(35);
}

void Greeter::power(const QString &method) {
    QDBusInterface login("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                         QDBusConnection::systemBus());
    QDBusMessage m = login.call(method, false);
    if (m.type() == QDBusMessage::ErrorMessage) message->setText(m.errorMessage());
}

void Greeter::paintEvent(QPaintEvent *) {
    QPainter p(this);
    if (background.isNull()) p.fillRect(rect(), QColor(30, 34, 70));
    else p.drawPixmap(rect(), background, background.rect());
    p.fillRect(rect(), QColor(0, 0, 0, 70));   // keep white text readable on any picture
}

void Greeter::resizeEvent(QResizeEvent *) { update(); }

}  // namespace zuno
