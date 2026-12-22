#pragma once
#include <QWidget>

class QComboBox;
class QLabel;
class QLineEdit;
class QListWidget;
class QProcess;
class QProgressBar;
class QPushButton;
class QStackedWidget;

namespace zuno {

// The ZunoOS Installer: a short series of pages, then zuno-install-disk does
// the work. Every choice can be changed later in System Settings except the
// disk, which is erased; that page says so plainly.
class Installer : public QWidget {
    Q_OBJECT
public:
    explicit Installer(QWidget *parent = nullptr);

private:
    enum Page { Welcome, Keyboard, Disk, Account, TimeZone, Summary, Installing, Done, Failed };

    QWidget *page(const QString &title, const QString &subtitle, QWidget *content);
    QWidget *welcomePage();
    QWidget *keyboardPage();
    QWidget *diskPage();
    QWidget *accountPage();
    QWidget *timeZonePage();
    QWidget *summaryPage();
    QWidget *installingPage();
    QWidget *donePage();
    QWidget *failedPage();

    void go(int page);
    void next();
    void back();
    void refreshDisks();
    void validate();          // enables Continue when the page is complete
    void startInstall();
    void readProgress();

    QStackedWidget *pages;
    QPushButton *backButton, *nextButton;

    QComboBox *language, *keyboard, *timezone;
    QListWidget *disks;
    QLineEdit *fullName, *userName, *password, *password2, *hostName;
    QLabel *accountHint, *summary, *stepLabel, *failReason;
    QProgressBar *progress;
    QProcess *process = nullptr;
    bool userEdited = false, hostEdited = false;
};

}  // namespace zuno
