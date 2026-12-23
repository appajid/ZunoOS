// Settings > Printers: the printers CUPS knows, the default, print
// jobs, and adding a printer.
//
// Most printers sold since about 2015 print without a driver ("IPP
// Everywhere", AirPrint, Mopria). CUPS finds those on the network by itself and
// lists them; ipp-usb does the same for USB printers. Add Printer makes one
// permanent (so it keeps its settings), or adds one by its address. People in
// the lpadmin group (the first account) may change printers without a password.
#include "pages.hpp"
#include "theme.hpp"

#include <QDialog>
#include <QDialogButtonBox>
#include <QFile>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMessageBox>
#include <QPointer>
#include <QProcess>
#include <QProcessEnvironment>
#include <QPushButton>
#include <QRegularExpression>
#include <QTimer>
#include <QUrl>
#include <QVBoxLayout>

#include <functional>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

// Run a CUPS command with English output, so it can be read.
QString cups(const QString &cmd, const QStringList &args, int ms = 5000) {
    QProcess p;
    auto env = QProcessEnvironment::systemEnvironment();
    env.insert("LANG", "C");
    env.insert("LC_ALL", "C");
    p.setProcessEnvironment(env);
    p.start(cmd, args);
    if (!p.waitForFinished(ms)) {
        p.kill();
        p.waitForFinished(1000);
    }
    return QString::fromUtf8(p.readAllStandardOutput());
}

void cupsAsync(QObject *ctx, const QString &cmd, const QStringList &args, std::function<void(int, QString)> done) {
    auto *p = new QProcess(ctx);
    auto env = QProcessEnvironment::systemEnvironment();
    env.insert("LANG", "C");
    env.insert("LC_ALL", "C");
    p->setProcessEnvironment(env);
    QObject::connect(p, &QProcess::finished, ctx, [p, done](int code) {
        p->deleteLater();
        done(code, QString::fromUtf8(p->readAllStandardError() + p->readAllStandardOutput()).trimmed());
    });
    p->start(cmd, args);
}

struct Printer {
    QString queue, name, model, location, state, uri;
    bool permanent = false, isDefault = false;
    int jobs = 0;
};

// printer-info='Office LaserJet' printer-location=Study ... (shell-quoted).
QHash<QString, QString> options(const QString &queue) {
    QHash<QString, QString> out;
    static const QRegularExpression re(R"re(([a-z-]+)=('([^']*)'|(\S*)))re");
    auto it = re.globalMatch(cups("lpoptions", {"-p", queue}));
    while (it.hasNext()) {
        const auto m = it.next();
        out[m.captured(1)] = m.captured(2).startsWith('\'') ? m.captured(3) : m.captured(4);
    }
    return out;
}

QList<Printer> printers() {
    QList<Printer> out;
    QHash<QString, QString> uris, states;
    for (const QString &l : cups("lpstat", {"-v"}).split('\n'))
        if (l.startsWith("device for ")) uris[l.mid(11).section(':', 0, 0)] = l.section(": ", 1).trimmed();
    for (const QString &l : cups("lpstat", {"-p"}).split('\n')) {
        if (!l.startsWith("printer ")) continue;
        const QString q = l.section(' ', 1, 1);
        states[q] = l.contains(" disabled") ? "stopped" : l.contains(" now printing") ? "printing" : "idle";
    }
    const QString def = cups("lpstat", {"-d"}).section(": ", 1).trimmed();
    QHash<QString, int> jobs;
    for (const QString &l : cups("lpstat", {"-o"}).split('\n'))
        if (!l.trimmed().isEmpty()) jobs[l.section(' ', 0, 0).section('-', 0, -2)]++;
    for (const QString &q : cups("lpstat", {"-e"}).split('\n', Qt::SkipEmptyParts)) {
        Printer p;
        p.queue = q.trimmed();
        const auto o = options(p.queue);
        p.name = o.value("printer-info").isEmpty() ? QString(p.queue).replace('_', ' ') : o.value("printer-info");
        p.model = o.value("printer-make-and-model");
        if (p.model == "Local Raw Printer" || p.model == p.name) p.model.clear();
        p.location = o.value("printer-location");
        p.uri = uris.value(p.queue);
        p.permanent = uris.contains(p.queue);
        p.state = states.value(p.queue, "idle");
        p.isDefault = p.queue == def;
        p.jobs = jobs.value(p.queue);
        out << p;
    }
    std::sort(out.begin(), out.end(), [](const Printer &a, const Printer &b) {
        return a.isDefault != b.isDefault ? a.isDefault : a.name.localeAwareCompare(b.name) < 0;
    });
    return out;
}

// A queue name CUPS accepts: letters, digits, _ and -, at most 127 characters.
QString queueName(const QString &name) {
    QString q = name;
    q.replace(QRegularExpression("[^A-Za-z0-9_-]+"), "_");
    q.remove(QRegularExpression("^_+|_+$"));
    return (q.isEmpty() ? QString("Printer") : q).left(100);
}

QString testPage() {
    for (const QString &f : {QString("/usr/share/cups/data/testprint"), QString("/usr/share/cups/data/default-testpage.pdf")})
        if (QFile::exists(f)) return f;
    return {};
}

struct PrintersState {
    QPointer<Page> page;
    Group *list = nullptr;
    std::function<void()> refresh;
    QString shown;   // what the list shows now, to redraw only on change
};

QString signature(const QList<Printer> &list) {
    QString sig;
    for (const Printer &p : list)
        sig += p.queue + p.name + p.state + p.location + p.model + QString::number(p.jobs) + (p.isDefault ? "D" : "") + (p.permanent ? "P" : "") + "|";
    return sig;
}

void addPrinterDialog(std::shared_ptr<PrintersState> s) {
    QDialog dlg(s->page);
    dlg.setWindowTitle(tr("Add Printer"));
    dlg.resize(460, 380);
    auto *v = new QVBoxLayout(&dlg);
    auto *head = new QLabel(tr("Printers on your network and connected by USB"));
    head->setFont(theme::uiFont(13, QFont::DemiBold));
    v->addWidget(head);
    auto *found = new QListWidget;
    v->addWidget(found, 1);
    auto *status = secondary(tr("Looking for printers…"));
    v->addWidget(status);
    v->addSpacing(6);
    v->addWidget(new QLabel(tr("Or add a printer by its address")));
    auto *addr = new QLineEdit;
    addr->setPlaceholderText(tr("For example 192.168.1.40 or printer.local"));
    v->addWidget(addr);
    auto *buttons = new QDialogButtonBox(QDialogButtonBox::Cancel);
    auto *add = buttons->addButton(tr("Add"), QDialogButtonBox::AcceptRole);
    add->setEnabled(false);
    v->addWidget(buttons);
    QObject::connect(buttons, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    auto update = [found, addr, add] { add->setEnabled(found->currentItem() || !addr->text().trimmed().isEmpty()); };
    QObject::connect(found, &QListWidget::currentItemChanged, &dlg, [addr, update] { addr->clear(); update(); });
    QObject::connect(addr, &QLineEdit::textEdited, &dlg, [found, update] { found->setCurrentItem(nullptr); update(); });

    // driverless lists IPP Everywhere printers: one URI a line.
    const QStringList known = [] {
        QStringList u;
        for (const QString &l : cups("lpstat", {"-v"}).split('\n')) u << l.section(": ", 1).trimmed();
        return u;
    }();
    cupsAsync(&dlg, "driverless", {}, [found, status, known](int, const QString &out) {
        for (const QString &l : out.split('\n')) {
            const QString uri = l.trimmed();
            if (!uri.contains("://") || known.contains(uri)) continue;
            QString name = QUrl::fromPercentEncoding(uri.section("://", 1).section('/', 0, 0).toUtf8());
            name = name.section("._", 0, 0);   // "HP LaserJet._ipp._tcp.local" → "HP LaserJet"
            auto *it = new QListWidgetItem(name.isEmpty() ? uri : name);
            it->setData(Qt::UserRole, uri);
            it->setToolTip(uri);
            found->addItem(it);
        }
        status->setText(found->count() ? QString() : tr("No other printers found. Check that the printer is on and on the same network."));
        status->setVisible(!found->count());
    });

    QObject::connect(add, &QPushButton::clicked, &dlg, [&dlg, s, found, addr, add, status] {
        QString uri, name;
        if (auto *it = found->currentItem()) {
            uri = it->data(Qt::UserRole).toString();
            name = it->text();
        } else {
            const QString host = addr->text().trimmed();
            static const QRegularExpression ok("^[A-Za-z0-9.:\\[\\]-]+$");
            if (!ok.match(host).hasMatch()) {
                status->setText(tr("That is not a printer address."));
                status->show();
                return;
            }
            uri = host.contains("://") ? host : QString("ipp://%1/ipp/print").arg(host);
            name = host;
        }
        // A new queue name, never one that is already in use.
        QStringList queues = cups("lpstat", {"-e"}).split('\n', Qt::SkipEmptyParts);
        QString queue = queueName(name);
        for (int n = 2; queues.contains(queue); ++n) queue = queueName(name) + "_" + QString::number(n);
        add->setEnabled(false);
        status->setText(tr("Adding %1…").arg(name));
        status->show();
        // -m everywhere asks the printer what it can do; no driver is needed.
        cupsAsync(&dlg, "lpadmin", {"-p", queue, "-v", uri, "-m", "everywhere", "-D", name, "-E"},
                  [&dlg, s, add, status, name, queue](int code, const QString &err) {
                      if (code == 0) {
                          dlg.accept();
                          return;
                      }
                      add->setEnabled(true);
                      QProcess::execute("lpadmin", {"-x", queue});   // CUPS may leave a half-made printer behind
                      if (err.contains("Forbidden") || err.contains("not authorized", Qt::CaseInsensitive))
                          status->setText(tr("Only an administrator can add printers. Ask one to add it."));
                      else if (err.contains("Unable to connect") || err.contains("Host is down") || err.contains("Unable to get"))
                          status->setText(tr("%1 did not answer. Check that it is on and the address is right.").arg(name));
                      else
                          status->setText(tr("%1 could not be added: %2").arg(name, err.section('\n', 0, 0)));
                  });
    });
    addr->setFocus();
    add->setDefault(true);
    if (dlg.exec() == QDialog::Accepted) s->refresh();
}

void fill(std::shared_ptr<PrintersState> s, bool onlyIfChanged = false) {
    const QList<Printer> list = printers();
    if (onlyIfChanged && signature(list) == s->shown) return;
    s->shown = signature(list);
    s->list->clear();
    if (list.isEmpty())
        s->list->row(tr("No printers"), nullptr, tr("Printers on your network appear here by themselves when they are on."));
    for (const Printer &p : list) {
        QStringList detail;
        if (p.isDefault) detail << tr("Default");
        detail << (p.state == "printing" ? tr("Printing") : p.state == "stopped" ? tr("Stopped") : tr("Ready"));
        if (p.jobs) detail << (p.jobs == 1 ? tr("1 job waiting") : tr("%1 jobs waiting").arg(p.jobs));
        if (!p.location.isEmpty()) detail << p.location;
        if (!p.model.isEmpty()) detail << p.model;
        if (!p.permanent) detail << tr("Found on the network");

        auto *box = new QWidget;
        auto *h = new QHBoxLayout(box);
        h->setContentsMargins(0, 0, 0, 0);
        h->setSpacing(6);
        auto button = [&](const QString &text, std::function<void()> f) {
            auto *b = new QPushButton(text);
            QObject::connect(b, &QPushButton::clicked, s->page, f);
            h->addWidget(b);
            return b;
        };
        const QString q = p.queue, name = p.name;
        button(tr("Print Test Page"), [s, q] {
            const QString f = testPage();
            if (f.isEmpty()) return;
            cupsAsync(s->page, "lp", {"-d", q, "-t", tr("Test Page"), f}, [s](int code, const QString &err) {
                if (code != 0) QMessageBox::warning(s->page, tr("The test page was not sent"), err);
                s->refresh();
            });
        });
        if (p.jobs)
            button(tr("Cancel Jobs"), [s, q] { cupsAsync(s->page, "cancel", {"-a", q}, [s](int, QString) { s->refresh(); }); });
        if (p.state == "stopped")
            button(tr("Resume"), [s, q] { cupsAsync(s->page, "cupsenable", {q}, [s](int, QString) { s->refresh(); }); });
        if (!p.isDefault)
            button(tr("Make Default"), [s, q] { cupsAsync(s->page, "lpoptions", {"-d", q}, [s](int, QString) { s->refresh(); }); });
        if (p.permanent)
            button(tr("Remove…"), [s, q, name] {
                if (QMessageBox::question(s->page, tr("Remove %1?").arg(name),
                                          tr("You can add it again later.")) != QMessageBox::Yes)
                    return;
                cupsAsync(s->page, "lpadmin", {"-x", q}, [s](int code, const QString &err) {
                    if (code != 0)
                        QMessageBox::warning(s->page, tr("The printer was not removed"),
                                             err.contains("Forbidden") ? tr("Only an administrator can remove printers.") : err);
                    s->refresh();
                });
            });
        s->list->row(p.name, box, detail.join(" · "));
    }
}

}  // namespace

Page *printersPage() {
    if (QProcess::execute("sh", {"-c", "command -v lpstat >/dev/null"}) != 0) return nullptr;
    auto *page = new Page(tr("Printers"), Glyph::Printer, QColor(0x8e, 0x8e, 0x93));
    auto s = std::make_shared<PrintersState>();
    s->page = page;
    s->list = page->group(tr("Printers"));
    s->refresh = [s] { if (s->page) fill(s); };
    auto *more = page->group();
    auto *add = new QPushButton(tr("Add Printer…"));
    more->row(tr("Add a printer"), add, tr("Most printers made since 2015 work without installing anything."));
    QObject::connect(add, &QPushButton::clicked, page, [s] { addPrinterDialog(s); });
    fill(s);
    // Network printers come and go, and jobs finish: keep the list current.
    auto *t = new QTimer(page);
    t->setInterval(8000);
    QObject::connect(t, &QTimer::timeout, page, [s] { if (s->page && s->page->isVisible()) fill(s, true); });
    t->start();
    return page;
}

}  // namespace zuno::settings
