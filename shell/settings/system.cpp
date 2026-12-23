// Settings pages that sit on the system's own services:
//   Network       NetworkManager  (nmcli)
//   Bluetooth     BlueZ           (bluetoothctl)
//   Sound         PipeWire        (wpctl)
//   Date & Time   systemd         (timedatectl; changes go through polkit)
//   Power         power-profiles-daemon and the kernel's battery files
// Every command runs in the background, so the window never stops answering.
// A page is left out when its tool or hardware is missing.
#include "pages.hpp"
#include "theme.hpp"

#include <QButtonGroup>
#include <QCheckBox>
#include <QComboBox>
#include <QCompleter>
#include <QDateTimeEdit>
#include <QDialog>
#include <QDialogButtonBox>
#include <QDir>
#include <QFile>
#include <QHBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QMenu>
#include <QMessageBox>
#include <QPainter>
#include <QPointer>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QRegularExpression>
#include <QSettings>
#include <QSlider>
#include <QStandardPaths>
#include <QTemporaryFile>
#include <QTimeZone>
#include <QTimer>
#include <QToolButton>
#include <QVBoxLayout>

#include <memory>

namespace zuno::settings {
namespace {

using namespace theme;
QString tr(const char *s) { return QObject::tr(s); }

struct Result {
    int code = -1;   // -1: did not start or crashed
    QString out, err;
    bool ok() const { return code == 0; }
};

bool has(const QString &tool) { return !QStandardPaths::findExecutable(tool).isEmpty(); }

// Run a tool in the background; `done` is called on the window's thread.
// `input` goes to the tool's standard input.
void run(QObject *ctx, const QString &tool, const QStringList &args, std::function<void(const Result &)> done = {},
         const QByteArray &input = {}) {
    auto *p = new QProcess(ctx);
    QObject::connect(p, &QProcess::finished, ctx, [p, done](int code, QProcess::ExitStatus st) {
        if (done)
            done({st == QProcess::NormalExit ? code : -1, QString::fromUtf8(p->readAllStandardOutput()),
                  QString::fromUtf8(p->readAllStandardError())});
        p->deleteLater();
    });
    QObject::connect(p, &QProcess::errorOccurred, ctx, [p, done](QProcess::ProcessError e) {
        if (e != QProcess::FailedToStart) return;   // other errors also end in finished()
        if (done) done({});
        p->deleteLater();
    });
    p->start(tool, args);
    if (!input.isEmpty()) p->write(input);
    p->closeWriteChannel();
}

// Run a tool and wait a short while; only for deciding whether a page is shown.
Result capture(const QString &tool, const QStringList &args, int ms = 2000) {
    QProcess p;
    p.start(tool, args);
    if (!p.waitForFinished(ms)) {
        p.kill();
        p.waitForFinished(500);
        return {};
    }
    return {p.exitStatus() == QProcess::NormalExit ? p.exitCode() : -1, QString::fromUtf8(p.readAllStandardOutput()),
            QString::fromUtf8(p.readAllStandardError())};
}

// The first line of a tool's complaint, for a message box.
QString reason(const Result &r) {
    QString t = (r.err.trimmed().isEmpty() ? r.out : r.err).trimmed().section('\n', 0, 0);
    t.remove(QRegularExpression("^Error:\\s*"));
    return t;
}

void tell(QWidget *w, const QString &title, const QString &text) {
    QMessageBox box(QMessageBox::Warning, title, text, QMessageBox::Ok, w ? w->window() : nullptr);
    box.exec();
}

QSlider *slider(int lo, int hi, int value) {
    auto *s = new QSlider(Qt::Horizontal);
    s->setRange(lo, hi);
    s->setValue(value);
    s->setFixedWidth(220);
    return s;
}

// Calls `fn` every `ms` while `page` is on screen, and once when it appears.
void whileShown(Page *page, int ms, std::function<void()> fn) {
    auto *t = new QTimer(page);
    t->setInterval(ms);
    QObject::connect(t, &QTimer::timeout, page, [page, fn] {
        if (page->isVisible()) fn();
    });
    t->start();
    QTimer::singleShot(0, page, fn);
}

// nmcli's terse output: fields split by ':', with '\:' inside a field.
QStringList terse(const QString &line) {
    QStringList f;
    QString cur;
    for (int i = 0; i < line.size(); ++i) {
        const QChar c = line[i];
        if (c == '\\' && i + 1 < line.size()) {
            cur += line[++i];
        } else if (c == ':') {
            f << cur;
            cur.clear();
        } else {
            cur += c;
        }
    }
    f << cur;
    return f;
}

// ------------------------------------------------------------------ Network

// Signal bars, with a padlock for networks that need a password.
QLabel *signalIcon(int signal, bool locked) {
    const qreal dpr = 2;
    QPixmap pm(QSize(40, 18) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    const QColor on = dark() ? QColor(235, 235, 240) : QColor(40, 40, 45);
    QColor off = on;
    off.setAlphaF(0.22);
    if (locked) drawGlyph(p, QRectF(0, 2, 14, 14), Glyph::Lock, on);
    const int bars = signal >= 75 ? 4 : signal >= 50 ? 3 : signal >= 25 ? 2 : 1;
    for (int i = 0; i < 4; ++i) {
        const qreal h = 4 + i * 3.5;
        p.setPen(Qt::NoPen);
        p.setBrush(i < bars ? on : off);
        p.drawRoundedRect(QRectF(19 + i * 5.5, 16 - h, 3.5, h), 1, 1);
    }
    p.end();
    auto *l = new QLabel;
    l->setPixmap(pm);
    return l;
}

QLabel *checkIcon() {
    const qreal dpr = 2;
    QPixmap pm(QSize(18, 18) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    drawGlyph(p, QRectF(0, 0, 18, 18), Glyph::Check, accent());
    p.end();
    auto *l = new QLabel;
    l->setPixmap(pm);
    return l;
}

// Asks for a network's password. Empty when cancelled.
QString askPassword(QWidget *parent, const QString &ssid, bool again) {
    QDialog d(parent ? parent->window() : nullptr);
    d.setWindowTitle(tr("Join Network"));
    auto *v = new QVBoxLayout(&d);
    v->setContentsMargins(22, 20, 22, 16);
    v->setSpacing(10);
    auto *head = new QLabel(again ? tr("The password for “%1” was not accepted. Try again.").arg(ssid)
                                  : tr("Enter the password for “%1”.").arg(ssid));
    head->setWordWrap(true);
    head->setFont(uiFont(13, QFont::DemiBold));
    v->addWidget(head);
    auto *pw = new QLineEdit;
    pw->setEchoMode(QLineEdit::Password);
    pw->setPlaceholderText(tr("Password"));
    pw->setMinimumWidth(300);
    v->addWidget(pw);
    auto *show = new QCheckBox(tr("Show password"));
    QObject::connect(show, &QCheckBox::toggled, pw,
                     [pw](bool on) { pw->setEchoMode(on ? QLineEdit::Normal : QLineEdit::Password); });
    v->addWidget(show);
    // Cancel on the left, Join on the right, as on macOS.
    auto *buttons = new QHBoxLayout;
    buttons->addStretch();
    auto *cancel = new QPushButton(tr("Cancel"));
    auto *join = new QPushButton(tr("Join"));
    join->setDefault(true);
    join->setEnabled(false);
    buttons->addWidget(cancel);
    buttons->addWidget(join);
    // WPA passwords are 8 to 63 characters.
    QObject::connect(pw, &QLineEdit::textChanged, join, [join](const QString &t) { join->setEnabled(t.size() >= 8 && t.size() <= 63); });
    QObject::connect(join, &QPushButton::clicked, &d, &QDialog::accept);
    QObject::connect(cancel, &QPushButton::clicked, &d, &QDialog::reject);
    v->addLayout(buttons);
    pw->setFocus();
    return d.exec() == QDialog::Accepted ? pw->text() : QString();
}

struct Wifi {
    QString ssid, security;
    int signal = 0;
    bool active = false, known = false;
    bool locked() const { return !security.isEmpty() && security != "--"; }
};

struct NetState {
    QPointer<Page> page;
    Group *wifiGroup = nullptr, *list = nullptr, *other = nullptr;
    Switch *wifiSwitch = nullptr;
    QString wifiDev, shown;
    QString busy;   // the network being joined
    bool rescan = true;
};

void refreshNetwork(std::shared_ptr<NetState> s);

void joinWithPassword(std::shared_ptr<NetState> s, const Wifi &w, bool again);

// Start the new connection with the password file. Joining can fail for reasons
// other than the password: an older Wi-Fi card may time out on the first try, or
// the network may not be in the latest scan yet. Then look again and try once
// more; only a refused password asks for it again.
void connectUp(std::shared_ptr<NetState> s, Wifi w, std::shared_ptr<QTemporaryFile> file, int tries) {
    run(s->page, "nmcli", {"--wait", "45", "connection", "up", "id", w.ssid, "passwd-file", file->fileName()},
        [s, w, file, tries](const Result &r) {
            if (!s->page) {
                file->remove();
                return;
            }
            const QString why = r.out + r.err;
            const bool password = why.contains("Secrets were required") || why.contains("(7)");
            if (!r.ok() && !password && tries == 0) {
                run(s->page, "nmcli", {"device", "wifi", "rescan"}, [s, w, file](const Result &) {
                    QTimer::singleShot(4000, s->page, [s, w, file] {
                        if (s->page) connectUp(s, w, file, 1);
                        else file->remove();
                    });
                });
                return;
            }
            file->remove();
            s->busy.clear();
            if (r.ok()) {
                refreshNetwork(s);
                return;
            }
            // Forget the half-made entry, so a wrong password is not kept.
            run(s->page, "nmcli", {"connection", "delete", "id", w.ssid}, [s, w, password, r](const Result &) {
                if (!s->page) return;
                refreshNetwork(s);
                if (password) joinWithPassword(s, w, true);
                else tell(s->page, tr("Could not join"),
                          tr("“%1” did not answer. Move closer to the router and try again.").arg(w.ssid) + "\n\n" + reason(r));
            });
        });
}

// Join a network the computer does not know, or whose password changed.
// The password goes to nmcli in a private file that is removed straight after,
// never on a command line that other programs could read.
void joinWithPassword(std::shared_ptr<NetState> s, const Wifi &w, bool again) {
    Page *page = s->page;
    const QString pw = askPassword(page, w.ssid, again);
    if (pw.isEmpty()) return;
    s->busy = w.ssid;
    refreshNetwork(s);
    const QString mgmt = w.security.contains("WPA3") && !w.security.contains("WPA2") ? "sae" : "wpa-psk";
    // Build the file now, while the password is in hand.
    auto file = std::make_shared<QTemporaryFile>(QStandardPaths::writableLocation(QStandardPaths::RuntimeLocation) + "/zuno-wifi-XXXXXX");
    if (!file->open()) {
        s->busy.clear();
        tell(page, tr("Could not join"), tr("No private place was found for the password."));
        return;
    }
    file->write("802-11-wireless-security.psk:" + pw.toUtf8() + "\n");
    file->flush();
    auto add = [s, w, mgmt, file](const Result &) {
        if (!s->page) return;
        QStringList args{"connection", "add", "type", "wifi", "con-name", w.ssid, "ssid", w.ssid,
                         "wifi-sec.key-mgmt", mgmt};
        if (!s->wifiDev.isEmpty()) args << "ifname" << s->wifiDev;
        run(s->page, "nmcli", args, [s, w, file](const Result &r) {
            if (!s->page) return;
            if (!r.ok()) {
                s->busy.clear();
                refreshNetwork(s);
                tell(s->page, tr("Could not join"), reason(r));
                return;
            }
            connectUp(s, w, file, 0);
        });
    };
    // A saved entry with an old password is replaced.
    if (w.known) run(page, "nmcli", {"connection", "delete", "id", w.ssid}, add);
    else add({0, {}, {}});
}

void join(std::shared_ptr<NetState> s, const Wifi &w) {
    Page *page = s->page;
    if (w.active) {
        if (QMessageBox::question(page->window(), tr("Disconnect"), tr("Disconnect from “%1”?").arg(w.ssid)) ==
            QMessageBox::Yes)
            run(page, "nmcli", {"device", "disconnect", s->wifiDev}, [s](const Result &) { refreshNetwork(s); });
        return;
    }
    if (w.security.contains("802.1X") || w.security.contains("WEP")) {
        tell(page, tr("Could not join"),
             tr("“%1” uses a kind of sign-in that Settings cannot set up yet.").arg(w.ssid));
        return;
    }
    if (w.locked() && !w.known) {
        joinWithPassword(s, w, false);
        return;
    }
    // Open networks, and networks this computer already knows.
    s->busy = w.ssid;
    refreshNetwork(s);
    run(page, "nmcli", {"--wait", "45", "device", "wifi", "connect", w.ssid}, [s, w](const Result &r) {
        s->busy.clear();
        if (!s->page) return;
        refreshNetwork(s);
        if (r.ok()) return;
        if (w.locked()) joinWithPassword(s, w, true);   // the saved password no longer works
        else tell(s->page, tr("Could not join"), reason(r));
    });
}

void refreshNetwork(std::shared_ptr<NetState> s) {
    if (!s->page) return;
    run(s->page, "nmcli", {"-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"}, [s](const Result &devs) {
        if (!s->page || !devs.ok()) return;
        run(s->page, "nmcli", {"-t", "-f", "GENERAL.DEVICE,IP4.ADDRESS", "device", "show"}, [s, devs](const Result &ips) {
            if (!s->page) return;
            QHash<QString, QString> ip;   // device -> first address
            QString dev;
            for (const QString &line : ips.out.split('\n')) {
                const QStringList f = terse(line);
                if (f.value(0) == "GENERAL.DEVICE") dev = f.value(1);
                else if (f.value(0).startsWith("IP4.ADDRESS") && !ip.contains(dev)) ip[dev] = f.value(1).section('/', 0, 0);
            }
            struct Wired { QString dev, state, conn; };
            QList<Wired> wired;
            s->wifiDev.clear();
            for (const QString &line : devs.out.split('\n', Qt::SkipEmptyParts)) {
                const QStringList f = terse(line);
                if (f.value(1) == "wifi" && s->wifiDev.isEmpty()) s->wifiDev = f.value(0);
                if (f.value(1) == "ethernet") wired << Wired{f.value(0), f.value(2), f.value(3)};
            }
            const bool rescan = s->rescan;
            s->rescan = false;
            auto withWifi = [s, wired, ip](bool radio, const QString &list, const QString &saved) {
                if (!s->page) return;
                QList<Wifi> nets;
                QSet<QString> known;
                for (const QString &line : saved.split('\n', Qt::SkipEmptyParts)) {
                    const QStringList f = terse(line);
                    if (f.value(1) == "802-11-wireless") known << f.value(0);
                }
                for (const QString &line : list.split('\n', Qt::SkipEmptyParts)) {
                    const QStringList f = terse(line);
                    Wifi w{f.value(1), f.value(3), f.value(2).toInt(), f.value(0) == "*", false};
                    if (w.ssid.isEmpty()) continue;   // hidden networks
                    w.known = known.contains(w.ssid);
                    auto it = std::find_if(nets.begin(), nets.end(), [&](const Wifi &o) { return o.ssid == w.ssid; });
                    if (it == nets.end()) nets << w;
                    else {
                        it->signal = std::max(it->signal, w.signal);
                        it->active = it->active || w.active;
                    }
                }
                std::stable_sort(nets.begin(), nets.end(), [](const Wifi &a, const Wifi &b) {
                    if (a.active != b.active) return a.active;
                    if (a.known != b.known) return a.known;
                    return a.signal > b.signal;
                });
                if (nets.size() > 16) nets.resize(16);

                // Rebuild only when something changed, so the list does not flicker.
                QString sig = QString::number(radio) + s->wifiDev + s->busy;
                for (const Wifi &w : nets) sig += w.ssid + QString::number(w.signal / 25) + (w.active ? '*' : '-') + (w.known ? 'k' : '-');
                for (const Wired &w : wired) sig += w.dev + w.state + ip.value(w.dev);
                if (sig == s->shown) return;
                s->shown = sig;

                const bool hasWifi = !s->wifiDev.isEmpty();
                s->wifiGroup->setVisible(hasWifi);
                {
                    const QSignalBlocker b(s->wifiSwitch);
                    s->wifiSwitch->setChecked(radio);
                }
                s->list->setVisible(!hasWifi || radio);
                s->list->clear();
                if (!hasWifi) s->list->row(tr("Wi-Fi"), new QLabel(tr("No Wi-Fi hardware found")));
                for (const Wifi &w : nets) {
                    QString detail = w.ssid == s->busy ? tr("Joining…") : w.active ? tr("Connected") : w.known ? tr("Saved") : QString();
                    if (w.active && ip.contains(s->wifiDev)) detail += " · " + ip[s->wifiDev];
                    QWidget *trail = new QWidget;
                    auto *h = new QHBoxLayout(trail);
                    h->setContentsMargins(0, 0, 0, 0);
                    h->setSpacing(10);
                    if (w.active) h->addWidget(checkIcon());
                    h->addWidget(signalIcon(w.signal, w.locked()));
                    s->list->actionRow(w.ssid, detail, trail, [s, w] { join(s, w); });
                }
                if (nets.isEmpty() && hasWifi) s->list->row(tr("Looking for networks…"));

                s->other->setVisible(!wired.isEmpty());
                s->other->clear();
                for (const Wired &w : wired) {
                    QString state = w.state == "connected" ? tr("Connected")
                                  : w.state == "unavailable" ? tr("Cable unplugged")
                                  : w.state.startsWith("connecting") ? tr("Connecting…")
                                  : tr("Not connected");
                    if (ip.contains(w.dev) && w.state == "connected") state += " · " + ip[w.dev];
                    s->other->row(wired.size() > 1 ? tr("Ethernet (%1)").arg(w.dev) : tr("Ethernet"), new QLabel(state));
                }
            };
            if (s->wifiDev.isEmpty()) {
                withWifi(false, {}, {});
                return;
            }
            run(s->page, "nmcli", {"-t", "-f", "WIFI", "radio"}, [s, rescan, withWifi](const Result &radio) {
                if (!s->page) return;
                const bool on = radio.out.trimmed() == "enabled";
                run(s->page, "nmcli", {"-t", "-f", "NAME,TYPE", "connection", "show"}, [s, on, rescan, withWifi](const Result &saved) {
                    if (!s->page) return;
                    if (!on) {
                        withWifi(false, {}, saved.out);
                        return;
                    }
                    run(s->page, "nmcli",
                        {"-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", rescan ? "auto" : "no"},
                        [withWifi, saved](const Result &list) { withWifi(true, list.out, saved.out); });
                });
            });
        });
    });
}

}  // namespace

Page *networkPage() {
    if (!has("nmcli") || !capture("nmcli", {"-t", "-f", "RUNNING", "general"}).out.contains("running")) return nullptr;
    auto *page = new Page(tr("Network"), Glyph::Wifi, QColor(0x0a, 0x84, 0xff));
    auto s = std::make_shared<NetState>();
    s->page = page;
    s->wifiGroup = page->group();
    s->wifiSwitch = new Switch;
    s->wifiGroup->row(tr("Wi-Fi"), s->wifiSwitch);
    s->list = page->group(tr("Networks"));
    s->other = page->group(tr("Other connections"));
    s->wifiGroup->hide();
    s->list->hide();
    s->other->hide();
    QObject::connect(s->wifiSwitch, &Switch::toggled, page, [s](bool on) {
        s->rescan = on;
        run(s->page, "nmcli", {"radio", "wifi", on ? "on" : "off"}, [s](const Result &) { refreshNetwork(s); });
    });
    whileShown(page, 6000, [s] { refreshNetwork(s); });
    return page;
}

// ------------------------------------------------------------------ Bluetooth

namespace {

struct BtState {
    QPointer<Page> page;
    Switch *power = nullptr;
    Group *mine = nullptr, *nearby = nullptr;
    QString busy, shown;
    bool scanning = false;
};

QList<std::pair<QString, QString>> btDevices(const QString &out) {   // address, name
    QList<std::pair<QString, QString>> d;
    for (const QString &line : out.split('\n', Qt::SkipEmptyParts)) {
        static const QRegularExpression re("^Device ([0-9A-F:]{17}) (.*)$");
        const auto m = re.match(line.trimmed());
        if (m.hasMatch()) d << std::pair{m.captured(1), m.captured(2)};
    }
    return d;
}

void refreshBt(std::shared_ptr<BtState> s);

void btAction(std::shared_ptr<BtState> s, const QString &addr, const QString &name, const QStringList &steps) {
    s->busy = addr;
    refreshBt(s);
    // Each step must work before the next one runs: pair, trust, connect.
    auto next = std::make_shared<std::function<void(int)>>();
    *next = [s, addr, name, steps, next](int i) {
        if (!s->page) return;
        if (i >= steps.size()) {
            s->busy.clear();
            refreshBt(s);
            return;
        }
        run(s->page, "bluetoothctl", {"--timeout", "25", steps[i], addr}, [s, addr, name, steps, next, i](const Result &r) {
            if (!s->page) return;
            const bool ok = r.ok() && !r.out.contains("Failed") && !r.out.contains("not available");
            if (ok) {
                (*next)(i + 1);
                return;
            }
            s->busy.clear();
            refreshBt(s);
            tell(s->page, tr("Bluetooth"), tr("“%1” did not respond. Make sure it is turned on and nearby.").arg(name));
        });
    };
    (*next)(0);
}

void refreshBt(std::shared_ptr<BtState> s) {
    if (!s->page) return;
    run(s->page, "bluetoothctl", {"show"}, [s](const Result &show) {
        if (!s->page) return;
        const bool on = show.out.contains("Powered: yes");
        run(s->page, "bluetoothctl", {"devices", "Paired"}, [s, on](const Result &paired) {
            if (!s->page) return;
            run(s->page, "bluetoothctl", {"devices", "Connected"}, [s, on, paired](const Result &conn) {
                if (!s->page) return;
                run(s->page, "bluetoothctl", {"devices"}, [s, on, paired, conn](const Result &all) {
                    if (!s->page) return;
                    const auto mine = btDevices(paired.out);
                    QSet<QString> connected, mineSet;
                    for (auto &[a, n] : btDevices(conn.out)) connected << a;
                    for (auto &[a, n] : mine) mineSet << a;
                    QList<std::pair<QString, QString>> near;
                    for (auto &[a, n] : btDevices(all.out)) {
                        // Devices that only give their address are left out, as on macOS.
                        if (mineSet.contains(a) || QString(n).replace('-', ':') == a) continue;
                        near << std::pair{a, n};
                    }
                    QString sig = QString::number(on) + s->busy;
                    for (auto &[a, n] : mine) sig += a + n + (connected.contains(a) ? '*' : '-');
                    for (auto &[a, n] : near) sig += a + n;
                    if (sig == s->shown) return;
                    s->shown = sig;

                    {
                        const QSignalBlocker b(s->power);
                        s->power->setChecked(on);
                    }
                    s->mine->clear();
                    s->mine->setVisible(on);
                    for (auto &[a, n] : mine) {
                        const QString addr = a, name = n;
                        const bool c = connected.contains(a);
                        const QString detail = s->busy == a ? tr("Working…") : c ? tr("Connected") : tr("Not connected");
                        s->mine->actionRow(name, detail, c ? checkIcon() : nullptr, [s, addr, name, c] {
                            QMenu menu;
                            menu.addAction(c ? tr("Disconnect") : tr("Connect"), [s, addr, name, c] {
                                btAction(s, addr, name, {c ? "disconnect" : "connect"});
                            });
                            menu.addSeparator();
                            menu.addAction(tr("Forget This Device"), [s, addr, name] { btAction(s, addr, name, {"remove"}); });
                            menu.exec(QCursor::pos());
                        });
                    }
                    if (mine.isEmpty()) s->mine->row(tr("No devices yet"));
                    s->nearby->clear();
                    s->nearby->setVisible(on);
                    for (auto &[a, n] : near) {
                        const QString addr = a, name = n;
                        s->nearby->actionRow(name, s->busy == a ? tr("Connecting…") : QString(), nullptr,
                                             [s, addr, name] { btAction(s, addr, name, {"pair", "trust", "connect"}); });
                    }
                    if (near.isEmpty()) s->nearby->row(tr("Looking for devices…"));
                });
            });
        });
    });
}

}  // namespace

Page *bluetoothPage() {
    const bool forced = qEnvironmentVariableIsSet("ZUNO_TEST_BLUETOOTH");
    auto *page = new Page(tr("Bluetooth"), Glyph::Bluetooth, QColor(0x0a, 0x84, 0xff));
    // Without an adapter the page stays, as on macOS, and says so.
    if (!has("bluetoothctl") ||
        (!forced && QDir("/sys/class/bluetooth").entryList({"hci*"}, QDir::AllEntries | QDir::System).isEmpty())) {
        page->group()->row(tr("Bluetooth"), new QLabel(tr("No Bluetooth hardware found")));
        page->note(tr("A USB Bluetooth adapter works too; plug one in and open this page again."));
        return page;
    }
    auto s = std::make_shared<BtState>();
    s->page = page;
    s->power = new Switch;
    page->group()->row(tr("Bluetooth"), s->power, tr("This computer can be seen by nearby devices while Settings is open."));
    s->mine = page->group(tr("My Devices"));
    s->nearby = page->group(tr("Nearby Devices"));
    QObject::connect(s->power, &Switch::toggled, page, [s](bool on) {
        run(s->page, "bluetoothctl", {"power", on ? "on" : "off"}, [s](const Result &) { refreshBt(s); });
    });
    page->note(tr("Devices that ask you to type or confirm a code, such as some keyboards, cannot be paired here yet."));
    whileShown(page, 4000, [s] {
        refreshBt(s);
        // Look for new devices in short rounds while the page is open.
        if (s->scanning || !s->power->isChecked()) return;
        s->scanning = true;
        run(s->page, "bluetoothctl", {"--timeout", "8", "scan", "on"}, [s](const Result &) { s->scanning = false; });
    });
    return page;
}

// ------------------------------------------------------------------ Sound

namespace {

struct AudioDev {
    int id = 0;
    QString name;
    bool isDefault = false;
};

// The Audio part of `wpctl status`: sinks are outputs, sources are inputs.
void parseWpctl(const QString &status, QList<AudioDev> &out, QList<AudioDev> &in) {
    QString section, sub;
    static const QRegularExpression entry("^(\\*)?\\s*(\\d+)\\.\\s+(.*?)\\s*(\\[vol:.*\\])?$");
    for (const QString &raw : status.split('\n')) {
        if (!raw.isEmpty() && !raw[0].isSpace()) {
            section = raw.trimmed();
            sub.clear();
            continue;
        }
        QString line = raw;
        line.remove(QRegularExpression("[│├└─]"));
        line = line.trimmed();
        if (line.endsWith(':')) {
            sub = line.chopped(1);
            continue;
        }
        if (section != "Audio" || line.isEmpty()) continue;
        const auto m = entry.match(line);
        if (!m.hasMatch()) continue;
        AudioDev d{m.captured(2).toInt(), m.captured(3), !m.captured(1).isEmpty()};
        if (sub == "Sinks") out << d;
        else if (sub == "Sources") in << d;
    }
}

// One direction (output or input): device menu, volume and mute.
void audioGroup(Page *page, const QString &title, const QList<AudioDev> &devs, const QString &target, bool withMute) {
    auto *g = page->group(title);
    if (devs.isEmpty()) {
        g->row(tr("No device found"));
        return;
    }
    if (devs.size() > 1) {
        auto *pick = new QComboBox;
        for (const AudioDev &d : devs) {
            pick->addItem(d.name, d.id);
            if (d.isDefault) pick->setCurrentIndex(pick->count() - 1);
        }
        g->row(tr("Device"), pick);
        QObject::connect(pick, &QComboBox::activated, page,
                         [page, pick] { run(page, "wpctl", {"set-default", pick->currentData().toString()}); });
    } else {
        g->row(tr("Device"), new QLabel(devs.first().name));
    }
    auto *vol = slider(0, 100, 50);
    vol->setEnabled(false);
    g->row(tr("Volume"), vol);
    Switch *mute = nullptr;
    if (withMute) {
        mute = new Switch;
        g->row(tr("Mute"), mute);
        QObject::connect(mute, &Switch::toggled, page, [page, target](bool on) { run(page, "wpctl", {"set-mute", target, on ? "1" : "0"}); });
    }
    // Read the current level: "Volume: 0.40 [MUTED]".
    run(page, "wpctl", {"get-volume", target}, [vol, mute](const Result &r) {
        const QString v = r.out.section(' ', 1, 1);
        if (!v.isEmpty()) {
            const QSignalBlocker b(vol);
            vol->setValue(qBound(0, qRound(v.toDouble() * 100), 100));
        }
        vol->setEnabled(true);
        if (mute) {
            const QSignalBlocker b(mute);
            mute->setChecked(r.out.contains("MUTED"));
        }
    });
    // Send changes at most every 80 ms while dragging.
    auto *send = new QTimer(vol);
    send->setSingleShot(true);
    send->setInterval(80);
    QObject::connect(send, &QTimer::timeout, page, [page, vol, target] {
        run(page, "wpctl", {"set-volume", target, QString::number(vol->value() / 100.0, 'f', 2)});
    });
    QObject::connect(vol, &QSlider::valueChanged, send, qOverload<>(&QTimer::start));
}

}  // namespace

Page *soundPage() {
    if (!has("wpctl")) return nullptr;
    const Result st = capture("wpctl", {"status"});
    if (!st.ok()) return nullptr;
    QList<AudioDev> outs, ins;
    parseWpctl(st.out, outs, ins);
    auto *page = new Page(tr("Sound"), Glyph::Speaker, QColor(0xff, 0x37, 0x5f));
    audioGroup(page, tr("Output"), outs, "@DEFAULT_AUDIO_SINK@", true);
    audioGroup(page, tr("Input"), ins, "@DEFAULT_AUDIO_SOURCE@", false);
    return page;
}

// ------------------------------------------------------------------ Date & Time

namespace {

QHash<QString, QString> keyValues(const QString &out) {
    QHash<QString, QString> kv;
    for (const QString &line : out.split('\n', Qt::SkipEmptyParts)) kv[line.section('=', 0, 0)] = line.section('=', 1);
    return kv;
}

// "Asia/Kolkata" -> "Kolkata — Asia"; "America/Argentina/Buenos_Aires" -> "Buenos Aires — America, Argentina".
QString zoneName(const QString &id) {
    QStringList parts = id.split('/');
    const QString city = parts.takeLast().replace('_', ' ');
    return parts.isEmpty() ? city : city + " — " + parts.join(", ").replace('_', ' ');
}

void touchAppearance(const QString &key, const QVariant &v) {
    QSettings a(appearanceFile(), QSettings::IniFormat);
    a.setValue(key, v);
    a.sync();   // the menu bar restarts and shows the new clock
}

}  // namespace

Page *dateTimePage() {
    if (!has("timedatectl")) return nullptr;
    const Result st = capture("timedatectl", {"show"});
    if (!st.ok()) return nullptr;
    const auto kv = keyValues(st.out);
    auto *page = new Page(tr("Date & Time"), Glyph::Clock, QColor(0x8e, 0x8e, 0x93));
    auto *g = page->group();

    auto *autoTime = new Switch;
    autoTime->setChecked(kv.value("NTP") == "yes");
    autoTime->setEnabled(kv.value("CanNTP", "yes") == "yes");
    g->row(tr("Set time and date automatically"), autoTime, tr("Uses time servers on the internet."));

    auto *when = new QDateTimeEdit(QDateTime::currentDateTime());
    when->setDisplayFormat(QLocale().dateTimeFormat(QLocale::ShortFormat));
    when->setCalendarPopup(true);
    when->setEnabled(!autoTime->isChecked());
    g->row(tr("Date and time"), when);
    // While it is not being edited, the field follows the clock.
    auto *tick = new QTimer(when);
    QObject::connect(tick, &QTimer::timeout, when, [when] {
        if (!when->hasFocus()) when->setDateTime(QDateTime::currentDateTime());
    });
    tick->start(1000);
    QObject::connect(when, &QDateTimeEdit::editingFinished, page, [page, when, autoTime] {
        if (autoTime->isChecked()) return;
        const QString t = when->dateTime().toString("yyyy-MM-dd HH:mm:ss");
        run(page, "timedatectl", {"set-time", t}, [page, when](const Result &r) {
            when->clearFocus();
            if (!r.ok()) tell(page, tr("Date & Time"), tr("The time was not changed: %1").arg(reason(r)));
        });
    });
    QObject::connect(autoTime, &Switch::toggled, page, [page, autoTime, when](bool on) {
        when->setEnabled(!on);
        run(page, "timedatectl", {"set-ntp", on ? "true" : "false"}, [page, autoTime, when, on](const Result &r) {
            if (r.ok()) return;
            const QSignalBlocker b(autoTime);
            autoTime->setChecked(!on);
            when->setEnabled(on);
            tell(page, tr("Date & Time"), tr("The setting was not changed: %1").arg(reason(r)));
        });
    });

    auto *zg = page->group(tr("Time zone"));
    auto *zone = new QComboBox;
    zone->setEditable(true);
    zone->setInsertPolicy(QComboBox::NoInsert);
    zone->setMinimumWidth(280);
    QList<std::pair<QString, QString>> zones;   // shown name, id
    for (const QByteArray &id : QTimeZone::availableTimeZoneIds()) {
        const QString s = QString::fromUtf8(id);
        if (!s.contains('/') || s.startsWith("Etc/") || s.startsWith("SystemV/") || s.startsWith("posix/") || s.startsWith("right/"))
            continue;
        zones << std::pair{zoneName(s), s};
    }
    std::sort(zones.begin(), zones.end(), [](auto &a, auto &b) { return QString::localeAwareCompare(a.first, b.first) < 0; });
    const QString current = kv.value("Timezone");
    for (auto &[name, id] : zones) {
        zone->addItem(name, id);
        if (id == current) zone->setCurrentIndex(zone->count() - 1);
    }
    zone->completer()->setFilterMode(Qt::MatchContains);
    zone->completer()->setCompletionMode(QCompleter::PopupCompletion);
    zone->completer()->setCaseSensitivity(Qt::CaseInsensitive);
    zg->row(tr("Time zone"), zone, tr("Type a city to find it."));
    auto last = std::make_shared<QString>(current);
    QObject::connect(zone, &QComboBox::activated, page, [page, zone, last] {
        const QString id = zone->currentData().toString();
        if (id.isEmpty() || id == *last) return;
        run(page, "timedatectl", {"set-timezone", id}, [page, zone, id, last](const Result &r) {
            if (r.ok()) {
                *last = id;
                touchAppearance("Clock/zone", id);
                return;
            }
            const QSignalBlocker b(zone);
            zone->setCurrentIndex(zone->findData(*last));
            tell(page, tr("Date & Time"), tr("The time zone was not changed: %1").arg(reason(r)));
        });
    });

    auto *cg = page->group(tr("Menu bar clock"));
    auto *h24 = new Switch;
    const QSettings a(appearanceFile(), QSettings::IniFormat);
    const bool localeSays24 = !QLocale().timeFormat(QLocale::ShortFormat).contains("AP", Qt::CaseInsensitive);
    h24->setChecked(a.value("Clock/hours24", localeSays24).toBool());
    cg->row(tr("24-hour time"), h24);
    QObject::connect(h24, &Switch::toggled, page, [](bool on) { touchAppearance("Clock/hours24", on); });
    return page;
}

// ------------------------------------------------------------------ Power & Battery

namespace {

QString readLine(const QString &path) {
    QFile f(path);
    return f.open(QIODevice::ReadOnly) ? QString::fromUtf8(f.readAll()).trimmed() : QString();
}

QStringList batteries() {
    const QString root = qEnvironmentVariable("ZUNO_TEST_POWER_SUPPLY", "/sys/class/power_supply");
    QStringList out;
    for (const QString &n : QDir(root).entryList(QDir::Dirs | QDir::NoDotAndDotDot | QDir::System)) {
        const QString d = root + "/" + n;
        // Only the computer's own battery, not a mouse's or a phone's.
        if (readLine(d + "/type") == "Battery" && readLine(d + "/scope") != "Device") out << d;
    }
    return out;
}

}  // namespace

Page *powerPage() {
    const QStringList bats = batteries();
    QStringList profiles;
    QString active;
    if (has("powerprofilesctl")) {
        static const QRegularExpression re("^(\\*)?\\s*([a-z-]+):$");
        for (const QString &line : capture("powerprofilesctl", {"list"}).out.split('\n')) {
            const auto m = re.match(line.trimmed());
            if (!m.hasMatch()) continue;
            profiles << m.captured(2);
            if (!m.captured(1).isEmpty()) active = m.captured(2);
        }
    }
    if (bats.isEmpty() && profiles.isEmpty()) return nullptr;
    auto *page = new Page(bats.isEmpty() ? tr("Power") : tr("Battery"), Glyph::Battery, QColor(0x34, 0xc7, 0x59));

    for (const QString &b : bats) {
        auto *g = page->group(bats.size() > 1 ? tr("Battery %1").arg(QDir(b).dirName()) : QString());
        auto *bar = new QProgressBar;
        bar->setRange(0, 100);
        bar->setFixedWidth(220);
        bar->setTextVisible(false);
        bar->setFixedHeight(8);
        auto *level = new QLabel;
        auto *row = new QWidget;
        auto *h = new QHBoxLayout(row);
        h->setContentsMargins(0, 0, 0, 0);
        h->addWidget(bar);
        h->addWidget(level);
        g->row(tr("Battery level"), row);
        auto *state = new QLabel;
        g->row(tr("Status"), state);
        auto update = [b, bar, level, state] {
            const int pct = readLine(b + "/capacity").toInt();
            bar->setValue(pct);
            level->setText(QString::number(pct) + "%");
            const QString s = readLine(b + "/status");
            state->setText(s == "Charging" ? tr("Charging") : s == "Full" ? tr("Fully charged")
                         : s == "Not charging" ? tr("Plugged in, not charging") : tr("On battery"));
        };
        update();
        auto *t = new QTimer(page);
        QObject::connect(t, &QTimer::timeout, page, update);
        t->start(20000);
    }

    if (!profiles.isEmpty()) {
        auto *g = page->group(tr("Power mode"));
        auto *seg = new QWidget;
        auto *h = new QHBoxLayout(seg);
        h->setContentsMargins(0, 0, 0, 0);
        h->setSpacing(0);
        auto *buttons = new QButtonGroup(seg);
        const QList<std::pair<QString, QString>> names{{"power-saver", tr("Power Saver")},
                                                       {"balanced", tr("Balanced")},
                                                       {"performance", tr("Performance")}};
        auto *detail = secondary({});
        detail->setWordWrap(true);
        auto describe = [detail](const QString &p) {
            detail->setText(p == "power-saver" ? tr("Saves battery; the computer may feel a little slower.")
                          : p == "performance" ? tr("Fastest; uses more power and may run the fans more.")
                          : tr("A balance of speed and battery life."));
        };
        for (auto &[id, name] : names) {
            if (!profiles.contains(id)) continue;
            auto *b = new QToolButton;
            b->setText(name);
            b->setCheckable(true);
            b->setChecked(id == active);
            b->setMinimumWidth(96);
            b->setCursor(Qt::PointingHandCursor);
            buttons->addButton(b);
            h->addWidget(b);
            const QString pid = id;
            QObject::connect(b, &QToolButton::clicked, page, [page, pid, describe] {
                describe(pid);
                run(page, "powerprofilesctl", {"set", pid}, [page](const Result &r) {
                    if (!r.ok()) tell(page, tr("Power mode"), tr("The power mode was not changed: %1").arg(reason(r)));
                });
            });
        }
        buttons->setExclusive(true);
        if (!buttons->buttons().isEmpty()) {
            buttons->buttons().first()->setObjectName("first");
            buttons->buttons().last()->setObjectName("last");
        }
        // One rounded control with the chosen part in the accent colour.
        const QColor line = dark() ? QColor(255, 255, 255, 40) : QColor(0, 0, 0, 40);
        seg->setStyleSheet(QString("QToolButton{border:1px solid %1;padding:4px 10px;background:transparent;}"
                                   "QToolButton:checked{background:%2;color:white;border-color:%2;}"
                                   "QToolButton#first{border-top-left-radius:6px;border-bottom-left-radius:6px;}"
                                   "QToolButton#last{border-top-right-radius:6px;border-bottom-right-radius:6px;}")
                               .arg(line.name(QColor::HexArgb), accent().name()));
        g->row(tr("Mode"), seg);
        g->addWidget(detail);
        describe(active);
    }
    return page;
}

}  // namespace zuno::settings
