// zuno-windows: runs Windows programs with Wine, one private space ("prefix")
// per app, as the architecture asks.
//
//   zuno-windows FILE.exe|FILE.msi     the sheet that opens on double-click
//   zuno-windows --run ID [TARGET]     start an installed Windows app
//   zuno-windows --remove ID           remove a Windows app and its space
//
// Where Wine comes from:
//   ARM64   Hangover (Wine with the FEX and Box64 emulators), part of the image
//   x86-64  Flathub's org.winehq.Wine, downloaded the first time it is needed
//
// Each app lives in ~/.local/share/zunoos/windows/ID/:
//   prefix/    the Windows drive and registry Wine makes for this app
//   app.json   its name and the shortcuts shown in Launchpad
#include "theme.hpp"

#include <QApplication>
#include <QCheckBox>
#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QMessageBox>
#include <QPainter>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QRegularExpression>
#include <QSet>
#include <QStorageInfo>
#include <QStandardPaths>
#include <QSysInfo>
#include <QTimer>
#include <QVBoxLayout>

using namespace zuno;

namespace {

const QString kWine = "org.winehq.Wine";

// When Wine makes a new app space it offers to download Wine Mono (.NET) and
// Wine Gecko (web views), one window each, for every app. Most programs need
// neither, so ZunoOS turns them off and those windows do not appear.
const char *kNoMonoGecko = "mscoree,mshtml=";

QString tr(const char *s) { return QObject::tr(s); }

QString root() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/zunoos/windows";
}
QString appsDir() { return QStandardPaths::writableLocation(QStandardPaths::ApplicationsLocation); }

// Wine that is part of the system (Hangover on ARM64), if any.
QString systemWine() { return QStandardPaths::findExecutable("wine"); }

bool wineSupported() {
    return !systemWine().isEmpty() || QSysInfo::currentCpuArchitecture() == "x86_64" ||
           qEnvironmentVariableIsSet("ZUNO_TEST_WINE");
}

bool wineInstalled() {
    if (!systemWine().isEmpty()) return true;
    QProcess p;
    p.start("flatpak", {"info", kWine});
    return p.waitForFinished(5000) && p.exitStatus() == QProcess::NormalExit && p.exitCode() == 0;
}

// The Wine to install from Flathub: the newest branch for this computer, as an
// exact ref. Flathub keeps several branches (stable-24.08, wow64-25.08, ...),
// and "flatpak install org.winehq.Wine" without one stops to ask which.
QString newestWineRef(const QString &remoteLs) {
    const QString arch = QSysInfo::currentCpuArchitecture() == "arm64" ? "aarch64" : "x86_64";
    QString best;
    QList<int> bestVer;
    for (const QString &l : remoteLs.split('\n', Qt::SkipEmptyParts)) {
        const QString ref = l.trimmed();
        if (!ref.startsWith("app/" + kWine + "/" + arch + "/") && !ref.startsWith(kWine + "/" + arch + "/")) continue;
        const QString branch = ref.section('/', -1);
        const auto m = QRegularExpression("(\\d+)\\.(\\d+)$").match(branch);
        if (!m.hasMatch()) continue;
        // Newer runtime first; at the same version prefer "stable", Flathub's default.
        // The "wow64" builds are a separate, newer kind that not every 32-bit installer runs in.
        const QList<int> ver{m.captured(1).toInt(), m.captured(2).toInt(), branch.startsWith("stable") ? 1 : 0};
        if (best.isEmpty() || ver > bestVer) {
            best = ref.startsWith("app/") ? ref : "app/" + ref;
            bestVer = ver;
        }
    }
    return best;
}

// "Notepad++ 8.6 Installer x64.exe" -> "Notepad++"
QString niceName(const QString &file) {
    QString n = QFileInfo(file).completeBaseName();
    n.remove(QRegularExpression("[-_ .]?v?\\d+(\\.\\d+)+"));   // version numbers, before dots become spaces
    n.replace(QRegularExpression("[_.]+"), " ");
    n.remove(QRegularExpression("\\b(setup|install(er)?|x64|x86|win(32|64)?|amd64|64-?bit|32-?bit|portable)\\b",
                                QRegularExpression::CaseInsensitiveOption));
    n = n.simplified();
    n.remove(QRegularExpression("^[-\\s]+|[-\\s]+$"));
    return n.isEmpty() ? QFileInfo(file).completeBaseName() : n;
}

QString slugFor(const QString &name) {
    QString s = name.toLower();
    s.replace(QRegularExpression("[^a-z0-9]+"), "-");
    s.remove(QRegularExpression("^-+|-+$"));
    if (s.isEmpty()) s = "app";
    QString out = s;
    for (int i = 2; QFileInfo::exists(root() + "/" + out); ++i) out = s + "-" + QString::number(i);
    return out;
}

// The command that runs Wine for one app.
// With Flathub's Wine, only that app's folder and the folder of the file being
// opened are shared with Wine. With the system's Wine, the app's menu entries
// and icons go to its own folder, so they do not appear twice in Launchpad.
void setWine(QProcess &p, const QString &id, const QStringList &extraFolders, const QStringList &args) {
    const QString dir = root() + "/" + id;
    if (!systemWine().isEmpty()) {
        QProcessEnvironment env = QProcessEnvironment::systemEnvironment();
        env.insert("WINEPREFIX", dir + "/prefix");
        env.insert("WINEDEBUG", "-all");
        env.insert("WINEDLLOVERRIDES", kNoMonoGecko);
        env.insert("XDG_DATA_HOME", dir + "/xdg");
        p.setProcessEnvironment(env);
        p.setProgram(systemWine());
        p.setArguments(args);
        return;
    }
    QStringList a{"run", "--env=WINEPREFIX=" + dir + "/prefix", "--env=WINEDEBUG=-all",
                  QString("--env=WINEDLLOVERRIDES=") + kNoMonoGecko, "--filesystem=" + dir};
    for (const QString &f : extraFolders) a << "--filesystem=" + f + ":ro";
    a << kWine << args;
    p.setProgram("flatpak");
    p.setArguments(a);
}

bool startWine(const QString &id, const QStringList &extraFolders, const QStringList &args) {
    QProcess p;
    setWine(p, id, extraFolders, args);
    return p.startDetached();
}

// Where Wine writes the menu entries and icons it makes for installed programs.
QString wineData(const QString &id) {
    return systemWine().isEmpty() ? QDir::homePath() + "/.var/app/" + kWine + "/data" : root() + "/" + id + "/xdg";
}

QJsonObject readApp(const QString &id) {
    QFile f(root() + "/" + id + "/app.json");
    return f.open(QIODevice::ReadOnly) ? QJsonDocument::fromJson(f.readAll()).object() : QJsonObject();
}

void writeApp(const QString &id, const QJsonObject &o) {
    QFile f(root() + "/" + id + "/app.json");
    if (f.open(QIODevice::WriteOnly | QIODevice::Truncate)) f.write(QJsonDocument(o).toJson());
}

// Windows paths ("C:\Program Files\App\app.exe") from Unix paths inside the prefix.
QString windowsPath(const QString &prefix, const QString &unixPath) {
    QString rel = QDir(prefix + "/drive_c").relativeFilePath(unixPath);
    return "C:\\" + rel.replace('/', '\\');
}

// Wine writes a menu entry for each Start-menu shortcut an installer makes.
// Inside the Flatpak those land in ~/.var/app/org.winehq.Wine/data; ZunoOS
// reads them and makes its own Launchpad entries that start the app here.
// Exec= values are escaped twice: once for the .desktop file ("\\\\" is one
// backslash, "\\s" a space) and once like a shell (backslash and quotes).
// Returns the words of the command.
QStringList splitExec(const QString &raw) {
    QString once;
    for (int i = 0; i < raw.size(); ++i) {
        if (raw[i] == '\\' && i + 1 < raw.size()) {
            const QChar c = raw[++i];
            if (c == 's') once += ' ';
            else if (c == '\\') once += "\\";
            else once += QString('\\') + c;   // left for the shell step
        } else {
            once += raw[i];
        }
    }
    QStringList words;
    QString cur;
    bool quoted = false, any = false;
    for (int i = 0; i < once.size(); ++i) {
        const QChar c = once[i];
        if (c == '"') quoted = !quoted, any = true;
        else if (c == '\\' && i + 1 < once.size()) cur += once[++i], any = true;
        else if (c.isSpace() && !quoted) {
            if (any) words << cur;
            cur.clear();
            any = false;
        } else cur += c, any = true;
    }
    if (any) words << cur;
    return words;
}

struct Shortcut {
    QString name;
    QStringList args;   // what follows "wine" in the command
    QString icon;
};

QList<Shortcut> wineShortcuts(const QString &id, const QString &prefix) {
    QList<Shortcut> out;
    const QString data = wineData(id);
    QDirIterator it(data + "/applications/wine", {"*.desktop"}, QDir::Files, QDirIterator::Subdirectories);
    while (it.hasNext()) {
        QFile f(it.next());
        if (!f.open(QIODevice::ReadOnly)) continue;
        Shortcut s;
        QString exec;
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n')) {
            if (l.startsWith("Name=")) s.name = l.mid(5);
            else if (l.startsWith("Exec=")) exec = l.mid(5);
            else if (l.startsWith("Icon=")) s.icon = l.mid(5);
        }
        if (!exec.contains(prefix)) continue;   // another app's shortcut
        // Exec=env WINEPREFIX="..." wine C:\\\\windows\\\\command\\\\start.exe /Unix /…/App.lnk
        const QStringList w = splitExec(exec);
        const int at = std::max(w.indexOf("wine"), w.indexOf("wine64"));
        if (at < 0 || at + 1 >= w.size()) continue;
        s.args = w.mid(at + 1);
        if (s.name.contains("uninstall", Qt::CaseInsensitive)) continue;
        // The icon Wine pulled out of the program, as a file.
        if (!s.icon.isEmpty() && !s.icon.startsWith('/')) {
            for (const char *size : {"256x256", "128x128", "64x64", "48x48", "32x32"}) {
                const QString p = data + "/icons/hicolor/" + size + "/apps/" + s.icon + ".png";
                if (QFileInfo::exists(p)) {
                    s.icon = p;
                    break;
                }
            }
        }
        out << s;
    }
    return out;
}

// When an installer made no shortcuts: the programs it put in Program Files.
QList<Shortcut> programFiles(const QString &prefix) {
    QList<Shortcut> out;
    static const QRegularExpression skip("^(unins|uninst|setup|update|crash|helper|vc_?redist|dxsetup)",
                                         QRegularExpression::CaseInsensitiveOption);
    for (const char *pf : {"Program Files", "Program Files (x86)"}) {
        QDirIterator it(prefix + "/drive_c/" + pf, {"*.exe"}, QDir::Files, QDirIterator::Subdirectories);
        while (it.hasNext()) {
            const QFileInfo fi(it.next());
            if (fi.path().contains("/Common Files") || fi.path().contains("/Windows ") ||
                fi.path().contains("/Internet Explorer") || skip.match(fi.fileName()).hasMatch())
                continue;
            out << Shortcut{fi.completeBaseName(), {windowsPath(prefix, fi.filePath())}, {}};
        }
    }
    return out;
}

void writeLauncher(const QString &id, int n, const Shortcut &s) {
    QDir().mkpath(appsDir());
    QFile f(appsDir() + QString("/zunoos-windows-%1-%2.desktop").arg(id).arg(n));
    if (!f.open(QIODevice::WriteOnly | QIODevice::Truncate)) return;
    QString e = "[Desktop Entry]\nType=Application\nName=" + s.name + "\nComment=" + tr("Windows app") + "\n";
    // The shortcut is named by its number in app.json, so no Windows path has
    // to survive .desktop quoting.
    e += "Exec=zuno-windows --run " + id + " " + QString::number(n) + "\n";
    e += "Icon=" + (s.icon.startsWith('/') ? s.icon : QString("zuno-windows-app")) + "\n";
    e += "Categories=Wine;\nX-ZunoOS-Windows=" + id + "\n";
    f.write(e.toUtf8());
}

void removeApp(const QString &id) {
    if (id.isEmpty() || id.contains('/') || id.startsWith('.')) return;
    QDir(root() + "/" + id).removeRecursively();
    for (const QString &f : QDir(appsDir()).entryList({"zunoos-windows-" + id + "-*.desktop"}, QDir::Files))
        QFile::remove(appsDir() + "/" + f);
}

QLabel *bigIcon() {
    const QIcon i = QIcon::fromTheme("zuno-windows-app", QIcon::fromTheme("application-x-ms-dos-executable"));
    auto *l = new QLabel;
    l->setPixmap(i.pixmap(72, 72));
    l->setFixedSize(72, 72);
    return l;
}

// The sheet: what this file is, and what ZunoOS will do with it.
class Sheet : public QWidget {
public:
    QString file;
    QString presetName, source;   // from the App Center: the app's name and its winget id
    QString suggested() const { return presetName.isEmpty() ? niceName(file) : presetName; }
    QVBoxLayout *body = new QVBoxLayout;
    QHBoxLayout *buttons = new QHBoxLayout;
    QLabel *title = new QLabel, *text = new QLabel;
    QProgressBar *bar = new QProgressBar;

    explicit Sheet(const QString &f) : file(f) {
        setWindowTitle(tr("Windows App"));
        auto *v = new QVBoxLayout(this);
        v->setSizeConstraint(QLayout::SetFixedSize);   // grows and shrinks with its text
        v->setContentsMargins(24, 22, 24, 18);
        v->setSpacing(14);
        auto *head = new QHBoxLayout;
        head->setSpacing(16);
        head->addWidget(bigIcon(), 0, Qt::AlignTop);
        auto *col = new QVBoxLayout;
        title->setFont(theme::uiFont(16, QFont::DemiBold));
        title->setWordWrap(true);
        text->setFont(theme::uiFont(13));
        text->setWordWrap(true);
        title->setFixedWidth(370);
        text->setFixedWidth(370);
        col->addWidget(title);
        col->addWidget(text);
        col->addLayout(body);
        head->addLayout(col, 1);
        v->addLayout(head);
        bar->setRange(0, 0);
        bar->setTextVisible(false);
        bar->setFixedHeight(6);
        bar->hide();
        v->addWidget(bar);
        buttons->addStretch();
        v->addLayout(buttons);
    }

    void clearButtons() {
        while (buttons->count() > 1) {
            QLayoutItem *i = buttons->takeAt(1);
            delete i->widget();
            delete i;
        }
    }
    QPushButton *button(const QString &t, bool primary = false) {
        auto *b = new QPushButton(t);
        b->setMinimumWidth(90);
        if (primary) {
            b->setDefault(true);
            b->setStyleSheet(QString("QPushButton{background:%1;color:white;border:none;border-radius:6px;padding:5px 14px;}")
                                 .arg(theme::accent().name()));
        }
        buttons->addWidget(b);
        return b;
    }
    void busy(const QString &head, const QString &what) {
        clearButtons();
        title->setText(head);
        text->setText(what);
        bar->show();
    }

    void start() {
        title->setText(tr("Open “%1”?").arg(QFileInfo(file).fileName()));
        if (!wineSupported()) {
            text->setText(tr("This is a program for Windows, but Windows support is missing from this computer."));
            connect(button(tr("OK"), true), &QPushButton::clicked, this, &QWidget::close);
            return;
        }
        if (!wineInstalled()) {
            text->setText(tr("This is a program for Windows. To run it, ZunoOS needs Windows support (Wine), "
                             "a one-time download of several hundred MB."));
            connect(button(tr("Cancel")), &QPushButton::clicked, this, &QWidget::close);
            connect(button(tr("Get Windows Support"), true), &QPushButton::clicked, this, [this] { getWine(); });
            return;
        }
        ask();
    }

    void getWine() {
        // Wine and its runtime from Flathub need about 2 GB of space.
        const QStorageInfo where(QDir().exists("/var/lib/flatpak") ? "/var/lib/flatpak" : "/var");
        if (where.isValid() && where.bytesAvailable() < 2500LL * 1024 * 1024) {
            title->setText(tr("Not enough space for Windows support"));
            text->setText(QFile::exists("/run/live/medium")
                              ? tr("Windows support needs about 2 GB. When ZunoOS runs from the USB it has little space; "
                                   "install ZunoOS first, then try again.")
                              : tr("Windows support needs about 2 GB of free space. Free some space, then open the file again."));
            connect(button(tr("OK"), true), &QPushButton::clicked, this, &QWidget::close);
            return;
        }
        busy(tr("Getting Windows support…"), tr("This takes a few minutes. You can keep working meanwhile."));
        auto *ls = new QProcess(this);
        connect(ls, &QProcess::finished, this, [this, ls](int) {
            ls->deleteLater();
            const QString ref = newestWineRef(QString::fromUtf8(ls->readAllStandardOutput()));
            if (ref.isEmpty()) {
                wineFailed(tr("Windows support was not found on Flathub. Check the internet connection, then open the file again."),
                           QString::fromUtf8(ls->readAllStandardError()));
                return;
            }
            auto *p = new QProcess(this);
            p->setProcessChannelMode(QProcess::MergedChannels);
            connect(p, &QProcess::finished, this, [this, p](int code) {
                p->deleteLater();
                const QString out = QString::fromUtf8(p->readAll());
                if (code == 0 && wineInstalled()) {
                    bar->hide();
                    ask();
                    return;
                }
                wineFailed(tr("Check the internet connection, then open the file again."), out);
            });
            p->start("flatpak", {"install", "-y", "--noninteractive", "--system", "flathub", ref});
        });
        ls->start("flatpak", {"remote-ls", "--app", "--columns=ref", "flathub"});
    }

    // Says what went wrong, and keeps flatpak's own words in a log for later.
    void wineFailed(const QString &hint, const QString &details) {
        bar->hide();
        const QString dir = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + "/zunoos";
        QDir().mkpath(dir);
        QFile log(dir + "/windows-support.log");
        if (log.open(QIODevice::WriteOnly | QIODevice::Truncate)) log.write(details.toUtf8());
        QString last;
        for (const QString &l : details.split('\n', Qt::SkipEmptyParts))
            if (l.contains("error", Qt::CaseInsensitive)) last = l.trimmed();
        title->setText(tr("Windows support could not be installed"));
        text->setText(hint + (last.isEmpty() ? QString() : "\n\n" + last) +
                      "\n\n" + tr("Details: %1").arg(log.fileName()));
        connect(button(tr("OK"), true), &QPushButton::clicked, this, &QWidget::close);
    }

    void ask() {
        clearButtons();
        title->setText(tr("Install “%1”?").arg(suggested()));
        text->setText(tr("This is a Windows program. ZunoOS gives it a space of its own, so it cannot see your "
                         "other Windows apps. Some Windows programs do not work."));
        auto *nameRow = new QHBoxLayout;
        nameRow->addWidget(new QLabel(tr("Name:")));
        auto *name = new QLineEdit(suggested());
        nameRow->addWidget(name, 1);
        body->addLayout(nameRow);
        connect(button(tr("Cancel")), &QPushButton::clicked, this, &QWidget::close);
        connect(button(tr("Run Once")), &QPushButton::clicked, this, [this] { runOnce(); });
        connect(button(tr("Install"), true), &QPushButton::clicked, this, [this, name] {
            const QString n = name->text().trimmed().isEmpty() ? suggested() : name->text().trimmed();
            install(n);
        });
    }

    void runOnce() {
        // A shared space for programs that are only tried, not installed.
        const QString id = "_tried";
        QDir().mkpath(root() + "/" + id);
        startWine(id, {QFileInfo(file).absolutePath()}, {QFileInfo(file).absoluteFilePath()});
        close();
    }

    void install(const QString &name) {
        const QString id = slugFor(name);
        const QString dir = root() + "/" + id;
        QDir().mkpath(dir + "/prefix");
        QJsonObject app{{"name", name}, {"installer", QFileInfo(file).fileName()}};
        if (!source.isEmpty()) app["source"] = source;   // so the App Center shows it as installed
        writeApp(id, app);
        for (int i = body->count() - 1; i >= 0; --i) {
            if (QLayout *l = body->itemAt(i)->layout()) {
                while (QLayoutItem *c = l->takeAt(0)) {
                    delete c->widget();
                    delete c;
                }
            }
        }
        busy(tr("Installing “%1”…").arg(name), tr("Follow the steps in the installer window. The first time, Windows "
                                                 "support prepares this app's space, which takes a minute."));
        // .msi files go through Windows Installer.
        QStringList args{QFileInfo(file).absoluteFilePath()};
        if (file.endsWith(".msi", Qt::CaseInsensitive)) args = QStringList{"msiexec", "/i"} + args;
        auto *p = new QProcess(this);
        connect(p, &QProcess::finished, this, [this, p, id, name] {
            p->deleteLater();
            finish(id, name);
        });
        setWine(*p, id, {QFileInfo(file).absolutePath()}, args);
        p->start();
    }

    // After the installer closes: Launchpad entries for what it installed.
    void finish(const QString &id, const QString &name) {
        bar->hide();
        const QString prefix = root() + "/" + id + "/prefix";
        QList<Shortcut> found = wineShortcuts(id, prefix);
        if (found.isEmpty()) found = programFiles(prefix);
        // The program itself first; help, manuals and web links last and not
        // chosen by default (7-Zip makes "7-Zip Help" next to "7-Zip File Manager").
        static const QRegularExpression extra("help|manual|readme|documentation|website|homepage|licen[cs]e|what'?s new",
                                              QRegularExpression::CaseInsensitiveOption);
        std::stable_sort(found.begin(), found.end(), [](const Shortcut &a, const Shortcut &b) {
            return !extra.match(a.name).hasMatch() && extra.match(b.name).hasMatch();
        });
        if (found.isEmpty()) {
            title->setText(tr("Nothing was installed"));
            text->setText(tr("The installer closed without installing a program. If it showed an error, this program "
                             "may not work on ZunoOS."));
            removeApp(id);
            connect(button(tr("OK"), true), &QPushButton::clicked, this, &QWidget::close);
            return;
        }
        if (found.size() == 1) {
            save(id, name, found);
            return;
        }
        // Several programs: the person chooses which go in Launchpad.
        title->setText(tr("“%1” is installed").arg(name));
        text->setText(tr("Choose what to show in Launchpad:"));
        QList<QCheckBox *> boxes;
        for (const Shortcut &s : found) {
            auto *c = new QCheckBox(s.name);
            static const QRegularExpression extraName("help|manual|readme|documentation|website|homepage|licen[cs]e",
                                                      QRegularExpression::CaseInsensitiveOption);
            c->setChecked(!extraName.match(s.name).hasMatch() && (found.size() <= 3 || boxes.isEmpty()));
            body->addWidget(c);
            boxes << c;
        }
        connect(button(tr("Done"), true), &QPushButton::clicked, this, [this, id, name, found, boxes] {
            QList<Shortcut> chosen;
            for (int i = 0; i < boxes.size(); ++i)
                if (boxes[i]->isChecked()) chosen << found[i];
            save(id, name, chosen);
        });
    }

    void save(const QString &id, QString name, const QList<Shortcut> &list) {
        if (list.size() == 1) name = list.first().name;   // "Notepad++", not the installer's file name
        QJsonObject o = readApp(id);
        QJsonArray arr;
        for (int i = 0; i < list.size(); ++i) {
            writeLauncher(id, i, list[i]);
            arr.append(QJsonObject{{"name", list[i].name}, {"args", QJsonArray::fromStringList(list[i].args)}, {"icon", list[i].icon}});
        }
        o["name"] = name;
        o["shortcuts"] = arr;
        writeApp(id, o);
        clearButtons();
        while (QLayoutItem *i = body->takeAt(0)) {
            delete i->widget();
            delete i;
        }
        title->setText(tr("“%1” is ready").arg(name));
        text->setText(tr("Find it in Launchpad. To remove it, use Installed in the App Center."));
        connect(button(tr("Done"), true), &QPushButton::clicked, this, &QWidget::close);
        if (!list.isEmpty()) {
            connect(button(tr("Open")), &QPushButton::clicked, this, [this, id] {
                QProcess::startDetached("zuno-windows", {"--run", id, "0"});
                close();
            });
        }
    }
};

}  // namespace

int main(int argc, char **argv) {
    QApplication::setDesktopFileName("zuno-windows");
    QApplication app(argc, argv);
    app.setApplicationName("zuno-windows");
    app.setApplicationDisplayName(QObject::tr("Windows App"));
    theme::apply(app);
    const QStringList a = app.arguments();

    if (a.value(1) == "--run") {
        const QString id = a.value(2);
        const int n = a.value(3).toInt();   // which shortcut; 0 is the main one
        QStringList args;
        for (const QJsonValue &v : readApp(id)["shortcuts"].toArray().at(n).toObject()["args"].toArray()) args << v.toString();
        if (id.isEmpty() || args.isEmpty() || !QFileInfo::exists(root() + "/" + id)) return 1;
        return startWine(id, {}, args) ? 0 : 1;
    }
    if (a.value(1) == "--remove") {
        removeApp(a.value(2));
        return 0;
    }
    // zuno-windows FILE [--name NAME] [--source WINGET-ID]
    QString file, presetName, source;
    for (int i = 1; i < a.size(); ++i) {
        if (a[i] == "--name") presetName = a.value(++i);
        else if (a[i] == "--source") source = a.value(++i);
        else if (file.isEmpty()) file = a[i];
    }
    if (file.isEmpty() || !QFileInfo::exists(file)) {
        QMessageBox::information(nullptr, QObject::tr("Windows App"),
                                 QObject::tr("Open a Windows program (.exe or .msi) from Files to install it."));
        return 0;
    }
    Sheet s(QFileInfo(file).absoluteFilePath());
    s.presetName = presetName;
    s.source = source;
    s.show();
    QTimer::singleShot(0, &s, [&s] { s.start(); });
    return app.exec();
}
