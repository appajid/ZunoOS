#pragma once
#include <QJsonObject>
#include <QLocalSocket>
#include <QPixmap>
#include <QWidget>

class QLabel;
class QLineEdit;
class QHBoxLayout;
class QToolButton;

namespace zuno {

// Talks to greetd over $GREETD_SOCK: a 4-byte native-endian length, then JSON.
class Greetd : public QObject {
    Q_OBJECT
public:
    explicit Greetd(QObject *parent = nullptr);
    bool connectToDaemon();
    void send(const QJsonObject &request);

signals:
    void reply(const QJsonObject &response);
    void lost();

private:
    QLocalSocket sock;
    QByteArray buffer;
};

struct Account {
    QString user, name;
};

// The login screen: wallpaper, clock, the chosen account and a password field.
class Greeter : public QWidget {
    Q_OBJECT
public:
    explicit Greeter(QWidget *parent = nullptr);

protected:
    void paintEvent(QPaintEvent *) override;
    void resizeEvent(QResizeEvent *) override;

private:
    void choose(int index);
    void signIn();
    void onReply(const QJsonObject &r);
    void fail(const QString &message);
    void power(const QString &method);
    QPixmap avatar(const Account &a, int px) const;

    Greetd *greetd;
    QList<Account> accounts;
    int current = 0;
    enum class State { Idle, Creating, Answering, Starting } state = State::Idle;

    QPixmap background;
    QLabel *clock, *date, *picture, *name, *message;
    QLineEdit *password;
    QHBoxLayout *others;
};

QList<Account> loginAccounts();   // people who can sign in, from /etc/passwd

}  // namespace zuno
