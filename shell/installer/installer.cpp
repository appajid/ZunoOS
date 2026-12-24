#include "installer.hpp"

#include "apps.hpp"
#include "theme.hpp"

#include <QComboBox>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QFile>
#include <QFormLayout>
#include <QHBoxLayout>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QProcess>
#include <QProgressBar>
#include <QPushButton>
#include <QRegularExpression>
#include <QStackedWidget>
#include <QTimeZone>
#include <QVBoxLayout>

namespace zuno {
namespace {

using namespace theme;

// Languages offered first; each is generated in the image (scripts/build-image.sh).
const QList<std::pair<QString, QString>> kLanguages = {
    {"en_IN.UTF-8", "English (India)"}, {"en_US.UTF-8", "English (United States)"},
    {"en_GB.UTF-8", "English (United Kingdom)"}, {"hi_IN.UTF-8", "हिन्दी (Hindi)"},
    {"te_IN.UTF-8", "తెలుగు (Telugu)"}, {"ta_IN.UTF-8", "தமிழ் (Tamil)"},
    {"kn_IN.UTF-8", "ಕನ್ನಡ (Kannada)"}, {"ml_IN.UTF-8", "മലയാളം (Malayalam)"},
    {"mr_IN.UTF-8", "मराठी (Marathi)"}, {"bn_IN.UTF-8", "বাংলা (Bengali)"},
    {"gu_IN.UTF-8", "ગુજરાતી (Gujarati)"}, {"pa_IN.UTF-8", "ਪੰਜਾਬੀ (Punjabi)"},
};

const QList<std::pair<QString, QString>> kKeyboards = {
    {"us", "English (US)"}, {"in", "English (India, with rupee sign)"}, {"gb", "English (UK)"},
};

QString human(qint64 bytes) {
    return bytes >= 1e12 ? QStringLiteral("%1 TB").arg(QString::number(bytes / 1e12, 'f', 1))
                         : QStringLiteral("%1 GB").arg(qRound(bytes / 1e9));
}

QLabel *text(const QString &s, int px = 13, int weight = QFont::Normal) {
    auto *l = new QLabel(s);
    l->setFont(uiFont(px, weight));
    l->setWordWrap(true);
    return l;
}

QString suggestUser(const QString &name) {
    QString u = name.section(' ', 0, 0).toLower();
    u.remove(QRegularExpression("[^a-z0-9-]"));
    if (!u.isEmpty() && !u[0].isLetter()) u.prepend('u');
    return u.left(31);
}

}  // namespace

Installer::Installer(QWidget *parent) : QWidget(parent) {
    setWindowTitle(tr("Install ZunoOS"));
    resize(760, 560);
    auto *col = new QVBoxLayout(this);
    col->setContentsMargins(0, 0, 0, 0);
    col->setSpacing(0);
    pages = new QStackedWidget;
    col->addWidget(pages, 1);

    auto *bar = new QWidget;
    bar->setObjectName("bar");
    bar->setAttribute(Qt::WA_StyledBackground);
    bar->setStyleSheet(QStringLiteral("#bar { border-top: 1px solid %1; }").arg(dark() ? "#3a3a40" : "#e2e2e7"));
    auto *row = new QHBoxLayout(bar);
    row->setContentsMargins(24, 14, 24, 14);
    backButton = new QPushButton(tr("Back"));
    nextButton = new QPushButton(tr("Continue"));
    nextButton->setDefault(true);
    nextButton->setStyleSheet(QStringLiteral(
        "QPushButton { background: %1; color: white; border: none; border-radius: 7px; padding: 7px 18px; }"
        "QPushButton:disabled { background: %2; }").arg(accent().name(), dark() ? "#4a4a52" : "#c6c6ce"));
    backButton->setStyleSheet("QPushButton { border-radius: 7px; padding: 7px 18px; }");
    row->addWidget(backButton);
    row->addStretch(1);
    row->addWidget(nextButton);
    col->addWidget(bar);

    pages->addWidget(welcomePage());
    pages->addWidget(keyboardPage());
    pages->addWidget(diskPage());
    pages->addWidget(accountPage());
    pages->addWidget(timeZonePage());
    pages->addWidget(summaryPage());
    pages->addWidget(installingPage());
    pages->addWidget(donePage());
    pages->addWidget(failedPage());

    connect(nextButton, &QPushButton::clicked, this, &Installer::next);
    connect(backButton, &QPushButton::clicked, this, &Installer::back);
    go(Welcome);
}

QWidget *Installer::page(const QString &title, const QString &subtitle, QWidget *content) {
    auto *w = new QWidget;
    auto *v = new QVBoxLayout(w);
    v->setContentsMargins(56, 40, 56, 24);
    v->setSpacing(10);
    v->addWidget(text(title, 26, QFont::Bold));
    if (!subtitle.isEmpty()) {
        auto *s = text(subtitle, 14);
        QPalette p = s->palette();
        p.setColor(QPalette::WindowText, secondaryText());
        s->setPalette(p);
        v->addWidget(s);
    }
    v->addSpacing(14);
    v->addWidget(content, 1);
    return w;
}

QWidget *Installer::welcomePage() {
    auto *box = new QWidget;
    auto *v = new QVBoxLayout(box);
    v->setContentsMargins(0, 0, 0, 0);
    auto *logo = new QLabel;
    logo->setPixmap(App{.id = "installer", .iconName = "zuno-welcome"}.tile(128, devicePixelRatioF()));
    v->addWidget(logo, 0, Qt::AlignHCenter);
    v->addSpacing(12);
    language = new QComboBox;
    for (const auto &[code, name] : kLanguages) language->addItem(name, code);
    language->setMinimumWidth(320);
    v->addWidget(text(tr("Language")), 0, Qt::AlignHCenter);
    v->addWidget(language, 0, Qt::AlignHCenter);
    v->addStretch(1);
    return page(tr("Welcome to ZunoOS"), tr("This will install ZunoOS on this computer. It takes about ten minutes."), box);
}

QWidget *Installer::keyboardPage() {
    keyboard = new QComboBox;
    for (const auto &[code, name] : kKeyboards) keyboard->addItem(name, code);
    auto *box = new QWidget;
    auto *v = new QVBoxLayout(box);
    v->setContentsMargins(0, 0, 0, 0);
    v->addWidget(keyboard, 0, Qt::AlignLeft);
    auto *try_ = new QLineEdit;
    try_->setPlaceholderText(tr("Type here to try the keyboard"));
    try_->setMaximumWidth(420);
    v->addWidget(try_, 0, Qt::AlignLeft);
    v->addStretch(1);
    connect(keyboard, &QComboBox::currentIndexChanged, this, [this] {
        // Use the layout right away, so the test box and the password match.
        if (qEnvironmentVariableIsSet("LABWC_PID"))
            QProcess::startDetached("sh", {"-c", "mkdir -p ~/.config/zunoos && printf '[General]\\nlayout=%s\\n' \"$0\" > "
                                                 "~/.config/zunoos/input.conf && zuno-settings --apply",
                                           keyboard->currentData().toString()});
    });
    return page(tr("Keyboard"), tr("Choose the layout printed on your keyboard."), box);
}

QWidget *Installer::diskPage() {
    disks = new QListWidget;
    disks->setIconSize({40, 40});
    disks->setSpacing(4);
    disks->setStyleSheet(QStringLiteral("QListWidget { border: 1px solid %1; border-radius: 8px; padding: 4px; }"
                                        "QListWidget::item { padding: 8px; border-radius: 6px; }"
                                        "QListWidget::item:selected { background: %2; color: white; }")
                             .arg(dark() ? "#3a3a40" : "#d9d9de", accent().name()));
    connect(disks, &QListWidget::currentRowChanged, this, &Installer::validate);
    auto *box = new QWidget;
    auto *v = new QVBoxLayout(box);
    v->setContentsMargins(0, 0, 0, 0);
    v->addWidget(disks, 1);
    auto *warn = text(tr("Everything on the disk you choose will be erased: files, apps and any other "
                         "operating system. Copy anything you need first."), 13, QFont::DemiBold);
    QPalette p = warn->palette();
    p.setColor(QPalette::WindowText, QColor(0xD9, 0x3A, 0x2B));
    warn->setPalette(p);
    v->addWidget(warn);
    return page(tr("Choose a disk"), tr("ZunoOS uses the whole disk and encrypts your files."), box);
}

QWidget *Installer::accountPage() {
    auto *box = new QWidget;
    auto *f = new QFormLayout(box);
    f->setContentsMargins(0, 0, 0, 0);
    f->setVerticalSpacing(10);
    f->setLabelAlignment(Qt::AlignRight);
    fullName = new QLineEdit;
    userName = new QLineEdit;
    password = new QLineEdit;
    password2 = new QLineEdit;
    hostName = new QLineEdit;
    for (QLineEdit *e : {fullName, userName, password, password2, hostName}) e->setMinimumWidth(300);
    password->setEchoMode(QLineEdit::Password);
    password2->setEchoMode(QLineEdit::Password);
    userName->setValidator(new QRegularExpressionValidator(QRegularExpression("[a-z][a-z0-9-]{0,30}"), userName));
    hostName->setValidator(new QRegularExpressionValidator(QRegularExpression("[A-Za-z0-9][A-Za-z0-9-]{0,62}"), hostName));
    f->addRow(tr("Full name"), fullName);
    f->addRow(tr("Account name"), userName);
    f->addRow(tr("Password"), password);
    f->addRow(tr("Confirm password"), password2);
    f->addRow(tr("Computer name"), hostName);
    accountHint = text({}, 12);
    f->addRow(QString(), accountHint);
    connect(fullName, &QLineEdit::textEdited, this, [this](const QString &n) {
        if (!userEdited) userName->setText(suggestUser(n));
        if (!hostEdited) hostName->setText(suggestUser(n).isEmpty() ? QString() : suggestUser(n) + "-pc");
        validate();
    });
    connect(userName, &QLineEdit::textEdited, this, [this] { userEdited = true; validate(); });
    connect(hostName, &QLineEdit::textEdited, this, [this] { hostEdited = true; validate(); });
    for (QLineEdit *e : {password, password2}) connect(e, &QLineEdit::textChanged, this, &Installer::validate);
    return page(tr("Create your account"),
                tr("This password signs you in, and it also unlocks the disk when the computer starts. "
                   "Keep it safe: without it, your files cannot be recovered."),
                box);
}

QWidget *Installer::timeZonePage() {
    timezone = new QComboBox;
    timezone->setEditable(true);   // type to find a city
    timezone->setInsertPolicy(QComboBox::NoInsert);
    QStringList zones;
    for (const QByteArray &id : QTimeZone::availableTimeZoneIds()) {
        const QString z = QString::fromLatin1(id);
        if (z.contains('/') && !z.startsWith("Etc/") && !z.startsWith("SystemV/")) zones << z;
    }
    zones.sort();
    timezone->addItems(zones);
    timezone->setMaxVisibleItems(16);
    timezone->setMinimumWidth(320);
    timezone->setCurrentText("Asia/Kolkata");
    auto *box = new QWidget;
    auto *v = new QVBoxLayout(box);
    v->setContentsMargins(0, 0, 0, 0);
    v->addWidget(timezone, 0, Qt::AlignLeft);
    v->addStretch(1);
    return page(tr("Time zone"), tr("Choose the nearest city. ZunoOS sets the clock from the internet when it can."), box);
}

QWidget *Installer::summaryPage() {
    summary = text({}, 14);
    summary->setTextFormat(Qt::RichText);
    summary->setAlignment(Qt::AlignLeft | Qt::AlignTop);
    return page(tr("Ready to install"), tr("Check these choices. Installing erases the chosen disk."), summary);
}

QWidget *Installer::installingPage() {
    auto *box = new QWidget;
    auto *v = new QVBoxLayout(box);
    v->setContentsMargins(0, 30, 0, 0);
    progress = new QProgressBar;
    progress->setRange(0, 8);
    progress->setTextVisible(false);
    progress->setFixedHeight(10);
    progress->setStyleSheet(QStringLiteral("QProgressBar { background: %1; border: none; border-radius: 5px; }"
                                           "QProgressBar::chunk { background: %2; border-radius: 5px; }")
                                .arg(dark() ? "#3a3a40" : "#e6e6eb", accent().name()));
    stepLabel = text(tr("Starting…"), 14);
    v->addWidget(progress);
    v->addWidget(stepLabel);
    v->addStretch(1);
    return page(tr("Installing ZunoOS"), tr("Keep the computer plugged in. Do not remove the USB stick."), box);
}

QWidget *Installer::donePage() {
    return page(tr("ZunoOS is installed"),
                tr("Remove the USB stick, then restart. Enter your password when the computer starts."),
                new QWidget);
}

QWidget *Installer::failedPage() {
    failReason = text({}, 14);
    failReason->setTextFormat(Qt::RichText);
    failReason->setAlignment(Qt::AlignLeft | Qt::AlignTop);
    return page(tr("Installation did not finish"),
                tr("Other disks were not changed. If it stopped while copying, the chosen disk may be partly erased. You can go back and try again."),
                failReason);
}

void Installer::refreshDisks() {
    disks->clear();
    // The live USB and disks smaller than 16 GB are not offered.
    QString liveDisk;
    QProcess f;
    f.start("findmnt", {"-no", "SOURCE", "/run/live/medium"});
    if (f.waitForFinished(2000)) {
        const QString src = QString::fromUtf8(f.readAllStandardOutput()).trimmed();
        if (!src.isEmpty()) {
            QProcess pk;
            pk.start("lsblk", {"-no", "PKNAME", src});
            if (pk.waitForFinished(2000)) liveDisk = QString::fromUtf8(pk.readAllStandardOutput()).trimmed();
        }
    }
    QProcess p;
    p.start("lsblk", {"-J", "-b", "-d", "-o", "NAME,PATH,SIZE,MODEL,TYPE,RO,TRAN,RM"});
    if (!p.waitForFinished(3000)) return;
    const QString testDisk = qEnvironmentVariable("ZUNO_INSTALLER_TEST_DISK");   // tests on a loop disk
    for (const QJsonValue &d : QJsonDocument::fromJson(p.readAllStandardOutput())["blockdevices"].toArray()) {
        const QJsonObject o = d.toObject();
        const QString path = o["path"].toString(), name = o["name"].toString();
        const qint64 size = o["size"].toVariant().toLongLong();
        const bool isDisk = o["type"].toString() == "disk" || (o["type"].toString() == "loop" && path == testDisk);
        if (!isDisk || o["ro"].toBool() || name == liveDisk || size < 16LL * 1000 * 1000 * 1000) continue;
        if (!testDisk.isEmpty() && path != testDisk) continue;
        QString model = o["model"].toString().simplified();
        const QString tran = o["tran"].toString();
        if (model.isEmpty()) model = tran == "nvme" ? tr("NVMe disk") : tran == "usb" ? tr("USB disk") : tr("Disk");
        auto *it = new QListWidgetItem(QStringLiteral("%1 — %2  (%3)").arg(model, human(size), name), disks);
        it->setIcon(App{.id = "disk", .iconName = "drive-harddisk"}.tile(40, devicePixelRatioF()));
        it->setData(Qt::UserRole, path);
    }
    if (!disks->count()) {
        auto *it = new QListWidgetItem(tr("No disk of 16 GB or more was found."), disks);
        it->setFlags(Qt::NoItemFlags);
    }
}

void Installer::validate() {
    bool ok = true;
    switch (pages->currentIndex()) {
    case Disk:
        ok = disks->currentItem() && !disks->currentItem()->data(Qt::UserRole).toString().isEmpty();
        break;
    case Account: {
        QString hint;
        if (fullName->text().trimmed().isEmpty()) hint = tr("Enter your name.");
        else if (!QRegularExpression("^[a-z][a-z0-9-]{0,30}$").match(userName->text()).hasMatch())
            hint = tr("The account name uses lowercase letters, digits and hyphens.");
        else if (password->text().size() < 8) hint = tr("Use at least 8 characters for the password.");
        else if (password->text() != password2->text()) hint = tr("The passwords do not match.");
        else if (hostName->text().isEmpty()) hint = tr("Enter a name for this computer.");
        accountHint->setText(hint);
        ok = hint.isEmpty();
        break;
    }
    case TimeZone:
        ok = QTimeZone(timezone->currentText().toLatin1()).isValid();
        break;
    default:
        break;
    }
    nextButton->setEnabled(ok);
}

void Installer::go(int index) {
    pages->setCurrentIndex(index);
    if (index == Disk) refreshDisks();
    if (index == Summary) {
        auto *d = disks->currentItem();
        summary->setText(tr("<p><b>Language:</b> %1<br><b>Keyboard:</b> %2<br><b>Time zone:</b> %3</p>"
                            "<p><b>Account:</b> %4 (%5)<br><b>Computer name:</b> %6</p>"
                            "<p><b>Disk to erase:</b> %7</p>")
                             .arg(language->currentText().toHtmlEscaped(), keyboard->currentText().toHtmlEscaped(),
                                  timezone->currentText().toHtmlEscaped(), fullName->text().toHtmlEscaped(),
                                  userName->text().toHtmlEscaped(), hostName->text().toHtmlEscaped(),
                                  d ? d->text().toHtmlEscaped() : QString()));
    }
    backButton->setVisible(index > Welcome && index <= Summary);
    nextButton->setVisible(index != Installing);
    nextButton->setText(index == Summary ? tr("Erase and Install") : index == Done ? tr("Restart")
                        : index == Failed ? tr("Back to start") : tr("Continue"));
    validate();
}

void Installer::next() {
    switch (pages->currentIndex()) {
    case Summary: startInstall(); break;
    case Done: {
        QDBusInterface login("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                             QDBusConnection::systemBus());
        login.call("Reboot", false);
        break;
    }
    case Failed: go(Welcome); break;
    default: go(pages->currentIndex() + 1);
    }
}

void Installer::back() {
    if (pages->currentIndex() > Welcome) go(pages->currentIndex() - 1);
}

void Installer::startInstall() {
    go(Installing);
    const QString disk = disks->currentItem()->data(Qt::UserRole).toString();
    QStringList args{"-n", "zuno-install-disk", "--disk", disk, "--confirm", disk.section('/', -1),
                     "--user", userName->text(), "--name", fullName->text().trimmed(),
                     "--hostname", hostName->text(), "--timezone", timezone->currentText(),
                     "--keyboard", keyboard->currentData().toString(),
                     "--locale", language->currentData().toString()};
    // Tests point at a system image and boot files outside a live system;
    // sudo drops the environment, so pass the test settings explicitly.
    if (qEnvironmentVariableIsSet("ZUNO_INSTALLER_SOURCE")) {
        args << "--source" << qEnvironmentVariable("ZUNO_INSTALLER_SOURCE");
        QStringList env{"-n", "env"};
        for (const char *v : {"ZUNO_TEST_PLAIN_DATA", "ZUNO_BOOT_CONF"})
            if (qEnvironmentVariableIsSet(v)) env << QStringLiteral("%1=%2").arg(v, qEnvironmentVariable(v));
        args.removeFirst();   // "-n"
        args = env + args;
    }
    process = new QProcess(this);
    process->setProcessChannelMode(QProcess::MergedChannels);
    connect(process, &QProcess::readyRead, this, &Installer::readProgress);
    connect(process, &QProcess::finished, this, [this](int code) {
        readProgress();
        if (pages->currentIndex() == Installing) {
            if (code == 0) go(Done);
            else {
                if (failReason->text().isEmpty()) failReason->setText(tr("The installer stopped (code %1).").arg(code));
                go(Failed);
            }
        }
    });
    // Root is needed to write the disk; the live session's user may use sudo.
    process->start("sudo", args);
    // The password goes on standard input, never on the command line.
    process->write(password->text().toUtf8() + '\n');
    process->closeWriteChannel();
    password2->clear();
}

void Installer::readProgress() {
    while (process && process->canReadLine()) {
        const QString line = QString::fromUtf8(process->readLine()).trimmed();
        if (line.startsWith("STEP ")) {
            progress->setValue(line.section(' ', 1, 1).section('/', 0, 0).toInt());
            stepLabel->setText(line.section(' ', 2) + QStringLiteral("…"));
        } else if (line.startsWith("INSTALL_OK")) {
            progress->setValue(8);
            password->clear();
        } else if (line.startsWith("INSTALL_FAILED")) {
            // "Encrypting your data stopped (line 117)": the step for people, the line for support.
            const QString detail = line.section(' ', 1);
            failReason->setText(QStringLiteral("<p>%1</p><p style='color:%2;font-size:12px'>%3</p>")
                                    .arg(detail.section(" (", 0, 0).toHtmlEscaped() + '.', secondaryText().name(),
                                         detail.section(" (", 1).chopped(detail.endsWith(')') ? 1 : 0).toHtmlEscaped()));
            password->clear();
        }
    }
}

}  // namespace zuno
