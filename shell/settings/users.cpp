// Settings > Users: your account and password, and the other people who use
// this computer. The work that needs the system's own rights is done by two
// small programs started through pkexec:
//   /usr/lib/zunoos/zuno-password   your password, and the disk password with it
//   /usr/lib/zunoos/zuno-users      add or remove a person (an administrator's password is asked)
// Passwords go to them on standard input, never on a command line.
#include "pages.hpp"
#include "theme.hpp"

#include <QCheckBox>
#include <QDialog>
#include <QFile>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <QPainter>
#include <QPointer>
#include <QProcess>
#include <QPushButton>
#include <QRegularExpression>
#include <QSet>
#include <QVariant>
#include <QVBoxLayout>

#include <functional>
#include <memory>

#include <unistd.h>

namespace zuno::settings {
namespace {

using namespace theme;
QString tr(const char *s) { return QObject::tr(s); }

struct Person {
    QString user, name;
    bool admin = false;
};

QList<Person> people() {
    QSet<QString> admins;
    if (QFile g("/etc/group"); g.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(g.readAll()).split('\n'))
            if (l.startsWith("sudo:")) for (const QString &u : l.section(':', 3).split(',', Qt::SkipEmptyParts)) admins << u;
    QList<Person> out;
    if (QFile p("/etc/passwd"); p.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(p.readAll()).split('\n')) {
            const QStringList f = l.split(':');
            if (f.size() < 7) continue;
            const int uid = f[2].toInt();
            if (uid < 1000 || uid >= 60000 || f[6].endsWith("nologin") || f[6].endsWith("false")) continue;
            const QString name = f[4].section(',', 0, 0).trimmed();
            out << Person{f[0], name.isEmpty() ? f[0] : name, admins.contains(f[0])};
        }
    return out;
}

QString diskOwner() {
    QFile f("/etc/zunoos/login.conf");
    if (!f.open(QIODevice::ReadOnly)) return {};
    for (const QString &l : QString::fromUtf8(f.readAll()).split('\n')) {
        if (l.startsWith("disk_owner=")) return l.mid(11).trimmed();
        if (l.startsWith("autologin_after_unlock=")) return l.mid(23).trimmed();
    }
    return {};
}

// A round picture with the person's initials, as on the login screen.
QLabel *avatar(const QString &name, int size) {
    const qreal dpr = 2;
    QPixmap pm(QSize(size, size) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    QLinearGradient g(0, 0, 0, size);
    g.setColorAt(0, accent().lighter(125));
    g.setColorAt(1, accent());
    p.setPen(Qt::NoPen);
    p.setBrush(g);
    p.drawEllipse(QRectF(0, 0, size, size));
    QString initials;
    for (const QString &w : name.split(' ', Qt::SkipEmptyParts).mid(0, 2)) initials += w.left(1).toUpper();
    QFont f = uiFont(size * 0.38, QFont::DemiBold);
    p.setFont(f);
    p.setPen(Qt::white);
    p.drawText(QRectF(0, 0, size, size), Qt::AlignCenter, initials);
    p.end();
    auto *l = new QLabel;
    l->setPixmap(pm);
    l->setFixedSize(size, size);
    return l;
}

QLineEdit *passwordField() {
    auto *e = new QLineEdit;
    e->setEchoMode(QLineEdit::Password);
    e->setMinimumWidth(240);
    return e;
}

// Runs a helper through pkexec with lines on standard input; the last line it
// prints is its answer.
void helper(QWidget *ctx, const QStringList &args, const QStringList &input, std::function<void(const QString &)> done) {
    auto *p = new QProcess(ctx);
    QObject::connect(p, &QProcess::finished, ctx, [p, done](int code) {
        QString out = QString::fromUtf8(p->readAllStandardOutput()).trimmed().section('\n', -1);
        if (out.isEmpty()) out = code == 126 || code == 127 ? "NOT_ALLOWED" : "FAILED";
        p->deleteLater();
        done(out);
    });
    p->start("pkexec", args);
    for (const QString &l : input) p->write(l.toUtf8() + "\n");
    p->closeWriteChannel();
}

void changePassword(QWidget *parent, bool unlocksDisk) {
    QDialog d(parent->window());
    d.setWindowTitle(tr("Change Password"));
    auto *v = new QVBoxLayout(&d);
    v->setContentsMargins(22, 20, 22, 16);
    auto *head = new QLabel(tr("Change your password"));
    head->setFont(uiFont(15, QFont::DemiBold));
    v->addWidget(head);
    if (unlocksDisk) {
        auto *note = secondary(tr("This is also the password that unlocks this computer's disk at start-up; both change together."));
        note->setWordWrap(true);
        note->setMaximumWidth(380);
        v->addWidget(note);
    }
    auto *form = new QFormLayout;
    auto *current = passwordField(), *fresh = passwordField(), *again = passwordField();
    form->addRow(tr("Current password:"), current);
    form->addRow(tr("New password:"), fresh);
    form->addRow(tr("Verify:"), again);
    v->addLayout(form);
    auto *hint = secondary({});
    hint->setWordWrap(true);
    v->addWidget(hint);
    auto *buttons = new QHBoxLayout;
    buttons->addStretch();
    auto *cancel = new QPushButton(tr("Cancel"));
    auto *ok = new QPushButton(tr("Change Password"));
    ok->setDefault(true);
    buttons->addWidget(cancel);
    buttons->addWidget(ok);
    v->addLayout(buttons);
    auto check = [=] {
        QString h;
        if (!fresh->text().isEmpty() && fresh->text().size() < 8) h = tr("Use at least 8 characters.");
        else if (!again->text().isEmpty() && again->text() != fresh->text()) h = tr("The two new passwords are different.");
        hint->setText(h);
        ok->setEnabled(!current->text().isEmpty() && fresh->text().size() >= 8 && again->text() == fresh->text());
    };
    for (QLineEdit *e : {current, fresh, again}) QObject::connect(e, &QLineEdit::textChanged, &d, check);
    check();
    QObject::connect(cancel, &QPushButton::clicked, &d, &QDialog::reject);
    QObject::connect(ok, &QPushButton::clicked, &d, [&d, current, fresh, again, ok, cancel, hint] {
        ok->setEnabled(false);
        cancel->setEnabled(false);
        hint->setText(tr("Changing… (the disk password takes a few seconds)"));
        helper(&d, {"/usr/lib/zunoos/zuno-password"}, {current->text(), fresh->text()},
               [&d, current, fresh, again, ok, cancel, hint](const QString &answer) {
                   cancel->setEnabled(true);
                   if (answer == "OK") {
                       d.accept();
                       return;
                   }
                   hint->setText(answer == "WRONG_PASSWORD" ? tr("The current password is not right.")
                                 : answer == "DISK_FAILED"  ? tr("The disk password could not be changed, so nothing was changed.")
                                 : answer == "NOT_ALLOWED"  ? tr("Changing the password was not allowed.")
                                                            : tr("The password could not be changed."));
                   current->clear();
                   current->setFocus();
                   Q_UNUSED(fresh);
                   Q_UNUSED(again);
                   Q_UNUSED(ok);
               });
    });
    if (d.exec() == QDialog::Accepted)
        QMessageBox::information(parent->window(), tr("Password Changed"),
                                 unlocksDisk ? tr("Use your new password to log in and to unlock the disk.")
                                             : tr("Use your new password next time you log in."));
}

// "Anu Rao" -> "anu"
QString userNameFor(const QString &full) {
    QString s = full.section(' ', 0, 0).toLower();
    s.remove(QRegularExpression("[^a-z0-9_-]"));
    if (s.isEmpty() || !s[0].isLetter()) s.prepend('u');
    return s.left(32);
}

bool addPerson(QWidget *parent) {
    QDialog d(parent->window());
    d.setWindowTitle(tr("Add Person"));
    auto *v = new QVBoxLayout(&d);
    v->setContentsMargins(22, 20, 22, 16);
    auto *head = new QLabel(tr("Add a person to this computer"));
    head->setFont(uiFont(15, QFont::DemiBold));
    v->addWidget(head);
    auto *form = new QFormLayout;
    auto *full = new QLineEdit, *user = new QLineEdit;
    full->setMinimumWidth(240);
    auto *pw = passwordField(), *again = passwordField();
    auto *admin = new QCheckBox(tr("Allow this person to administer this computer"));
    form->addRow(tr("Full name:"), full);
    form->addRow(tr("Account name:"), user);
    form->addRow(tr("Password:"), pw);
    form->addRow(tr("Verify:"), again);
    v->addLayout(form);
    v->addWidget(admin);
    auto *hint = secondary({});
    hint->setWordWrap(true);
    v->addWidget(hint);
    auto *buttons = new QHBoxLayout;
    buttons->addStretch();
    auto *cancel = new QPushButton(tr("Cancel"));
    auto *ok = new QPushButton(tr("Add Person"));
    ok->setDefault(true);
    buttons->addWidget(cancel);
    buttons->addWidget(ok);
    v->addLayout(buttons);
    bool userEdited = false;   // once the account name is typed, the full name no longer changes it
    bool *edited = &userEdited;
    QObject::connect(user, &QLineEdit::textEdited, &d, [edited] { *edited = true; });
    QObject::connect(full, &QLineEdit::textChanged, &d, [user, edited](const QString &t) {
        if (!*edited) user->setText(userNameFor(t));
    });
    static const QRegularExpression validName("^[a-z][a-z0-9_-]{0,31}$");
    auto check = [=] {
        QString h;
        if (!user->text().isEmpty() && !validName.match(user->text()).hasMatch())
            h = tr("The account name uses small letters and numbers, starting with a letter.");
        else if (full->text().contains(':') || full->text().contains(','))
            h = tr("The full name cannot contain : or ,");
        else if (!pw->text().isEmpty() && pw->text().size() < 8) h = tr("Use at least 8 characters for the password.");
        else if (!again->text().isEmpty() && again->text() != pw->text()) h = tr("The two passwords are different.");
        hint->setText(h);
        ok->setEnabled(h.isEmpty() && !full->text().trimmed().isEmpty() && !user->text().isEmpty() &&
                       pw->text().size() >= 8 && again->text() == pw->text());
    };
    for (QLineEdit *e : {full, user, pw, again}) QObject::connect(e, &QLineEdit::textChanged, &d, check);
    check();
    QObject::connect(cancel, &QPushButton::clicked, &d, &QDialog::reject);
    QObject::connect(ok, &QPushButton::clicked, &d, [&d, full, user, pw, admin, ok, hint] {
        ok->setEnabled(false);
        hint->setText(tr("Adding…"));
        helper(&d, {"/usr/lib/zunoos/zuno-users", "add"},
               {user->text(), full->text().trimmed(), pw->text(), admin->isChecked() ? "yes" : "no"},
               [&d, ok, hint](const QString &answer) {
                   if (answer == "OK") {
                       d.accept();
                       return;
                   }
                   ok->setEnabled(true);
                   hint->setText(answer == "NAME_TAKEN"  ? tr("That account name is already used on this computer.")
                                 : answer == "NOT_ALLOWED" ? tr("An administrator's password is needed to add a person.")
                                                           : tr("The person could not be added."));
               });
    });
    return d.exec() == QDialog::Accepted;
}

void fill(Page *page, Group *you, Group *others, std::shared_ptr<std::function<void()>> refill);

}  // namespace

Page *usersPage() {
    auto *page = new Page(tr("Users"), Glyph::Person, QColor(0x5e, 0x5c, 0xe6));
    auto *you = page->group(tr("You"));
    auto *others = page->group(tr("Other people"));
    auto refill = std::make_shared<std::function<void()>>();
    QPointer<Page> guard(page);
    std::weak_ptr<std::function<void()>> weak = refill;
    *refill = [guard, you, others, weak] {
        if (auto r = weak.lock(); r && guard) fill(guard, you, others, r);
    };
    // The page keeps the refill function alive.
    auto *keeper = new QObject(page);
    QObject::connect(keeper, &QObject::destroyed, [refill] {});
    fill(page, you, others, refill);
    return page;
}

namespace {

void fill(Page *page, Group *you, Group *others, std::shared_ptr<std::function<void()>> refill) {
    // Built again after each change.
    you->clear();
    others->clear();
    const QString self = QString::fromLocal8Bit(qgetenv("USER"));
    const QString owner = diskOwner();
    const QList<Person> all = people();

    for (const Person &p : all) {
        if (p.user != self) continue;
        auto *row = new QWidget;
        auto *h = new QHBoxLayout(row);
        h->setContentsMargins(0, 8, 0, 8);
        h->setSpacing(14);
        h->addWidget(avatar(p.name, 48));
        auto *col = new QVBoxLayout;
        auto *n = new QLabel(p.name);
        n->setFont(uiFont(15, QFont::DemiBold));
        col->addWidget(n);
        col->addWidget(secondary(p.user + QString::fromUtf8(" · ") + (p.admin ? tr("Administrator") : tr("Standard account"))));
        h->addLayout(col, 1);
        auto *change = new QPushButton(tr("Change Password…"));
        const bool unlocks = p.user == owner;
        QObject::connect(change, &QPushButton::clicked, page, [page, unlocks] { changePassword(page, unlocks); });
        h->addWidget(change);
        you->addWidget(row);
        if (unlocks) you->row(tr("Unlocks the disk"), nullptr, tr("Your password also unlocks this computer's disk at start-up."));
    }

    int count = 0;
    for (const Person &p : all) {
        if (p.user == self) continue;
        ++count;
        auto *rm = new QPushButton(tr("Remove…"));
        rm->setEnabled(p.user != owner);
        if (p.user == owner) rm->setToolTip(tr("This person's password unlocks the disk, so they cannot be removed."));
        const QString user = p.user, name = p.name;
        QObject::connect(rm, &QPushButton::clicked, page, [page, user, name, refill] {
            QMessageBox box(QMessageBox::Question, tr("Remove Person"), tr("Remove “%1” from this computer?").arg(name),
                            QMessageBox::Cancel, page->window());
            auto *files = new QCheckBox(tr("Also delete their files"));
            box.setCheckBox(files);
            auto *yes = box.addButton(tr("Remove"), QMessageBox::DestructiveRole);
            box.exec();
            if (box.clickedButton() != yes) return;
            QStringList args{"/usr/lib/zunoos/zuno-users", "remove", user};
            if (files->isChecked()) args << "--delete-files";
            helper(page, args, {}, [page, refill](const QString &answer) {
                if (answer != "OK")
                    QMessageBox::warning(page->window(), tr("Remove Person"),
                                         answer == "SIGNED_IN" ? tr("They are logged in. Ask them to log out first.")
                                         : answer == "NOT_ALLOWED" ? tr("An administrator's password is needed.")
                                                                   : tr("The person could not be removed."));
                (*refill)();
            });
        });
        auto *row = new QWidget;
        auto *h = new QHBoxLayout(row);
        h->setContentsMargins(0, 6, 0, 6);
        h->setSpacing(12);
        h->addWidget(avatar(p.name, 34));
        auto *col = new QVBoxLayout;
        col->addWidget(new QLabel(p.name));
        col->addWidget(secondary(p.user + QString::fromUtf8(" · ") + (p.admin ? tr("Administrator") : tr("Standard account"))));
        h->addLayout(col, 1);
        h->addWidget(rm);
        others->addWidget(row);
    }
    if (count == 0) others->row(tr("Only you use this computer"));
    auto *add = new QPushButton(tr("Add Person…"));
    QObject::connect(add, &QPushButton::clicked, page, [page, refill] {
        if (addPerson(page)) (*refill)();
    });
    others->row(tr("Add someone who will log in with their own account"), add);
}

}  // namespace
}  // namespace zuno::settings
