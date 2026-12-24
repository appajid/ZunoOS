// Settings > Keyboard > Input Sources: typing Indian scripts.
//
// Telugu, Hindi, Tamil and the other Indian scripts are typed through an input
// method (Fcitx 5 with m17n's keyboards). The sources chosen here are written
// to ~/.config/fcitx5/profile; Ctrl+Space switches between English and them.
// Fcitx runs only while at least one source is added (see config/labwc/autostart).
#include "pages.hpp"
#include "theme.hpp"

#include <QComboBox>
#include <QDialog>
#include <QDialogButtonBox>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QFormLayout>
#include <QLabel>
#include <QPointer>
#include <QProcess>
#include <QPushButton>
#include <QStandardPaths>
#include <QVBoxLayout>

#include <functional>
#include <memory>

namespace zuno::settings {
namespace {

QString tr(const char *s) { return QObject::tr(s); }

struct Style {
    const char *mim;     // m17n keyboard: <lang>-<mim>.mim
    const char *title;   // shown to people
    const char *hint;
};
struct Language {
    const char *code, *name, *native;
    QList<Style> styles;
};

const QList<Language> &languages() {
    static const char *phonetic = "Type how it sounds in English letters";
    static const char *inscript = "The standard Indian keyboard layout (InScript)";
    static const QList<Language> list{
        {"te", "Telugu", "తెలుగు", {{"itrans", "Phonetic", "telugu → తెలుగు"}, {"inscript2", "InScript", inscript}}},
        {"hi", "Hindi", "हिन्दी", {{"itrans", "Phonetic", "namaste → नमस्ते"}, {"inscript2", "InScript", inscript}}},
        {"ta", "Tamil", "தமிழ்", {{"itrans", "Phonetic", "vaNakkam → வணக்கம்"}, {"tamil99", "Tamil 99", "The Tamil Nadu standard keyboard"}, {"inscript2", "InScript", inscript}}},
        {"kn", "Kannada", "ಕನ್ನಡ", {{"itrans", "Phonetic", "kannaDa → ಕನ್ನಡ"}, {"inscript2", "InScript", inscript}}},
        {"ml", "Malayalam", "മലയാളം", {{"mozhi", "Phonetic (Mozhi)", "malayaaLam → മലയാളം"}, {"inscript2", "InScript", inscript}}},
        {"mr", "Marathi", "मराठी", {{"itrans", "Phonetic", "marAThI → मराठी"}, {"inscript2", "InScript", inscript}}},
        {"bn", "Bengali", "বাংলা", {{"itrans", "Phonetic", phonetic}, {"probhat", "Probhat", "A popular Bengali keyboard"}, {"inscript2", "InScript", inscript}}},
        {"gu", "Gujarati", "ગુજરાતી", {{"itrans", "Phonetic", phonetic}, {"inscript2", "InScript", inscript}}},
        {"pa", "Punjabi", "ਪੰਜਾਬੀ", {{"itrans", "Phonetic", phonetic}, {"inscript2-guru", "InScript", inscript}}},
        {"or", "Odia", "ଓଡ଼ିଆ", {{"itrans", "Phonetic", phonetic}, {"inscript2", "InScript", inscript}}},
    };
    return list;
}

QString imName(const QString &lang, const QString &mim) { return "m17n_" + lang + "_" + mim; }

// "m17n_te_itrans" -> "Telugu – Phonetic"
QString describe(const QString &im) {
    for (const Language &l : languages())
        for (const Style &s : l.styles)
            if (imName(l.code, s.mim) == im) return QString("%1 – %2").arg(tr(l.name), tr(s.title));
    return im;
}

QString profilePath() { return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/fcitx5/profile"; }

QStringList sources() {   // the added Indian-script sources, in order
    QStringList out;
    QFile f(profilePath());
    if (f.open(QIODevice::ReadOnly))
        for (const QString &l : QString::fromUtf8(f.readAll()).split('\n'))
            if (l.startsWith("Name=m17n_")) out << l.mid(5).trimmed();
    return out;
}

void writeProfile(const QStringList &ims, const QString &layout) {
    QDir().mkpath(QFileInfo(profilePath()).path());
    QString p = QString("[Groups/0]\nName=Default\nDefault Layout=%1\nDefaultIM=%2\n\n").arg(layout, ims.isEmpty() ? "keyboard-" + layout : ims.first());
    QStringList items{"keyboard-" + layout};
    items += ims;
    for (int i = 0; i < items.size(); ++i) p += QString("[Groups/0/Items/%1]\nName=%2\nLayout=\n\n").arg(i).arg(items[i]);
    p += "[GroupOrder]\n0=Default\n";
    QFile f(profilePath());
    if (f.open(QIODevice::WriteOnly | QIODevice::Truncate)) f.write(p.toUtf8());
    f.close();
    // Fcitx reads the file at start: start it, restart it, or stop it.
    QProcess::execute("pkill", {"-x", "fcitx5"});
    if (!ims.isEmpty()) QProcess::startDetached("fcitx5", {"-d", "--replace"});
}

struct InputState {
    QPointer<Page> page;
    Group *group = nullptr;
    QString layout;
    std::function<void()> refresh;
};

void addDialog(std::shared_ptr<InputState> s) {
    QDialog dlg(s->page);
    dlg.setWindowTitle(tr("Add Input Source"));
    auto *v = new QVBoxLayout(&dlg);
    auto *form = new QFormLayout;
    auto *lang = new QComboBox;
    for (const Language &l : languages()) lang->addItem(QString("%1 (%2)").arg(tr(l.name), QString::fromUtf8(l.native)));
    auto *style = new QComboBox;
    auto *hint = secondary({});
    hint->setWordWrap(true);
    form->addRow(tr("Language"), lang);
    form->addRow(tr("Typing style"), style);
    v->addLayout(form);
    v->addWidget(hint);
    auto fillStyles = [lang, style] {
        style->clear();
        for (const Style &st : languages()[lang->currentIndex()].styles) style->addItem(tr(st.title), QString(st.mim));
    };
    auto showHint = [lang, style, hint] {
        if (style->currentIndex() < 0) return;
        hint->setText(QString::fromUtf8(languages()[lang->currentIndex()].styles[style->currentIndex()].hint));
    };
    QObject::connect(lang, &QComboBox::currentIndexChanged, &dlg, [fillStyles, showHint] { fillStyles(); showHint(); });
    QObject::connect(style, &QComboBox::currentIndexChanged, &dlg, showHint);
    fillStyles();
    showHint();
    auto *bb = new QDialogButtonBox(QDialogButtonBox::Cancel);
    bb->addButton(tr("Add"), QDialogButtonBox::AcceptRole)->setDefault(true);
    v->addWidget(bb);
    QObject::connect(bb, &QDialogButtonBox::accepted, &dlg, &QDialog::accept);
    QObject::connect(bb, &QDialogButtonBox::rejected, &dlg, &QDialog::reject);
    if (dlg.exec() != QDialog::Accepted) return;
    const QString im = imName(languages()[lang->currentIndex()].code, style->currentData().toString());
    QStringList ims = sources();
    if (!ims.contains(im)) ims << im;
    writeProfile(ims, s->layout);
    s->refresh();
}

void fill(std::shared_ptr<InputState> s) {
    s->group->clear();
    s->group->row(tr("English"), nullptr, tr("Your keyboard layout"));
    for (const QString &im : sources()) {
        auto *remove = new QPushButton(tr("Remove"));
        QObject::connect(remove, &QPushButton::clicked, s->page, [s, im] {
            QStringList ims = sources();
            ims.removeAll(im);
            writeProfile(ims, s->layout);
            s->refresh();
        });
        s->group->row(describe(im), remove);
    }
    auto *add = new QPushButton(tr("Add…"));
    QObject::connect(add, &QPushButton::clicked, s->page, [s] { addDialog(s); });
    s->group->row(tr("Add an Indian language"), add, tr("Telugu, Hindi, Tamil, Kannada, Malayalam and more"));
}

}  // namespace

void addInputSources(Page *page, const QString &layout) {
    if (QStandardPaths::findExecutable("fcitx5").isEmpty()) return;
    auto s = std::make_shared<InputState>();
    s->page = page;
    s->layout = layout.isEmpty() ? QString("us") : layout;
    s->group = page->group(tr("Input Sources"));
    s->refresh = [s] { if (s->page) fill(s); };
    fill(s);
    page->note(tr("Press Ctrl+Space to switch between English and the languages you add. "
                  "Apps that are open already use them after they are opened again."));
}

}  // namespace zuno::settings
