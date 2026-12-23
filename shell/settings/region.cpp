// Settings > Language & Region: the language of menus and apps, and how dates,
// times, numbers and money are written. Both are this person's own choice,
// kept in ~/.config/zunoos/locale.conf and read by zuno-session when they log
// in. An administrator can also make them the computer's default (login
// screen and new accounts), through systemd-localed.
#include "pages.hpp"
#include "prefs.hpp"
#include "theme.hpp"

#include <QComboBox>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QLabel>
#include <QMessageBox>
#include <QProcess>
#include <QPushButton>
#include <QSettings>

#include <algorithm>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

QString confFile() { return prefs::configDir() + "/locale.conf"; }

// The languages this system has (locale -a), as te_IN.UTF-8 and so on.
QStringList installedLocales() {
    QProcess p;
    p.start("locale", {"-a"});
    p.waitForFinished(3000);
    QStringList out;
    for (const QString &l : QString::fromUtf8(p.readAllStandardOutput()).split('\n', Qt::SkipEmptyParts)) {
        if (!l.endsWith(".utf8") || !l.contains('_')) continue;   // C.utf8 is not a language
        out << l.section('.', 0, 0) + ".UTF-8";
    }
    out.removeDuplicates();
    return out;
}

// "te_IN.UTF-8" -> "తెలుగు (భారతదేశం) — Telugu (India)"
QString label(const QString &code) {
    const QLocale l(code.section('.', 0, 0));
    const QString native = l.nativeLanguageName() + " (" + l.nativeTerritoryName() + ")";
    const QString english = QLocale::languageToString(l.language()) + " (" + QLocale::territoryToString(l.territory()) + ")";
    return native == english ? native : native + QString::fromUtf8(" — ") + english;
}

QHash<QString, QString> readConf() {
    QHash<QString, QString> kv;
    QFile f(confFile());
    if (f.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n'))
            if (l.contains('=') && !l.startsWith('#')) kv[l.section('=', 0, 0).trimmed()] = l.section('=', 1).trimmed();
    return kv;
}

void writeConf(const QString &lang, const QString &formats) {
    QDir().mkpath(prefs::configDir());
    QFile f(confFile());
    if (!f.open(QIODevice::WriteOnly | QIODevice::Truncate)) return;
    QString s = "# Written by Settings > Language & Region; read by zuno-session at login.\nLANG=" + lang + "\n";
    for (const char *k : {"LC_TIME", "LC_NUMERIC", "LC_MONETARY", "LC_MEASUREMENT", "LC_PAPER"})
        s += QString(k) + "=" + formats + "\n";
    f.write(s.toUtf8());
}

QComboBox *localeBox(const QStringList &codes, const QString &current) {
    auto *box = new QComboBox;
    box->setMinimumWidth(300);
    QList<std::pair<QString, QString>> items;
    for (const QString &c : codes) items << std::pair{label(c), c};
    std::sort(items.begin(), items.end(), [](auto &a, auto &b) { return QString::localeAwareCompare(a.first, b.first) < 0; });
    for (auto &[name, code] : items) {
        box->addItem(name, code);
        if (code.section('.', 0, 0) == current.section('.', 0, 0)) box->setCurrentIndex(box->count() - 1);
    }
    return box;
}

}  // namespace

Page *regionPage() {
    const QStringList codes = installedLocales();
    if (codes.isEmpty()) return nullptr;
    auto *page = new Page(tr("Language & Region"), Glyph::Globe, QColor(0x0a, 0x84, 0xff));
    const auto conf = readConf();
    const QString lang = conf.value("LANG", qEnvironmentVariable("LANG", "en_IN.UTF-8"));
    const QString formats = conf.value("LC_TIME", qEnvironmentVariable("LC_TIME", lang));

    auto *g = page->group();
    auto *langBox = localeBox(codes, lang);
    g->row(tr("Language"), langBox, tr("Menus and apps that are translated use it."));
    auto *fmtBox = localeBox(codes, formats);
    g->row(tr("Formats"), fmtBox, tr("Dates, times, numbers and money."));

    auto *pg = page->group(tr("Example"));
    auto *date = new QLabel, *number = new QLabel;
    pg->row(tr("Date and time"), date);
    pg->row(tr("Number and money"), number);
    auto preview = [fmtBox, date, number] {
        const QLocale l(fmtBox->currentData().toString().section('.', 0, 0));
        date->setText(l.toString(QDate::currentDate(), QLocale::LongFormat) + ", " + l.toString(QTime::currentTime(), QLocale::ShortFormat));
        number->setText(l.toString(1234567.89, 'f', 2) + "   " + l.toCurrencyString(1234.5));
    };
    preview();

    auto *notice = secondary(tr("The change takes effect the next time you log in."));
    notice->hide();
    g->addWidget(notice);
    auto save = [langBox, fmtBox, notice] {
        writeConf(langBox->currentData().toString(), fmtBox->currentData().toString());
        notice->show();
    };
    QObject::connect(langBox, &QComboBox::activated, page, save);
    QObject::connect(fmtBox, &QComboBox::activated, page, [save, preview] {
        preview();
        save();
    });

    auto *sys = page->group(tr("This computer"));
    auto *useAll = new QPushButton(tr("Use for Login Screen…"));
    sys->row(tr("Login screen and new accounts"), useAll, tr("Needs an administrator's password."));
    QObject::connect(useAll, &QPushButton::clicked, page, [page, langBox, fmtBox] {
        const QString l = langBox->currentData().toString(), f = fmtBox->currentData().toString();
        auto *p = new QProcess(page);
        QObject::connect(p, &QProcess::finished, page, [page, p](int code) {
            p->deleteLater();
            if (code == 0)
                QMessageBox::information(page->window(), tr("Language & Region"),
                                         tr("The login screen and new accounts now use this language and formats."));
            else
                QMessageBox::warning(page->window(), tr("Language & Region"), tr("The setting was not changed."));
        });
        p->start("localectl", {"set-locale", "LANG=" + l, "LC_TIME=" + f, "LC_NUMERIC=" + f, "LC_MONETARY=" + f,
                               "LC_MEASUREMENT=" + f, "LC_PAPER=" + f});
    });
    return page;
}

}  // namespace zuno::settings
