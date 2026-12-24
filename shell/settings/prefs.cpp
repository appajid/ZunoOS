#include "prefs.hpp"
#include "theme.hpp"

#include <QDir>
#include <QDomDocument>
#include <QFile>
#include <QColor>
#include <QFileInfo>
#include <QProcess>
#include <QRegularExpression>
#include <QSaveFile>
#include <QSettings>
#include <QStandardPaths>

namespace zuno::prefs {
namespace {

QString userLabwc() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/labwc";
}

// The system's own copy: the first labwc directory in XDG_CONFIG_DIRS.
QString systemLabwcFile(const QString &name) {
    QStringList dirs = qEnvironmentVariable("XDG_CONFIG_DIRS", "/etc/xdg").split(':', Qt::SkipEmptyParts);
    for (const QString &d : dirs)
        if (QFileInfo::exists(d + "/labwc/" + name)) return d + "/labwc/" + name;
    return {};
}

QByteArray readAll(const QString &path) {
    QFile f(path);
    return f.open(QIODevice::ReadOnly) ? f.readAll() : QByteArray();
}

bool writeIfChanged(const QString &path, const QByteArray &data) {
    if (readAll(path) == data) return false;
    QDir().mkpath(QFileInfo(path).path());
    QSaveFile f(path);
    if (!f.open(QIODevice::WriteOnly)) return false;
    f.write(data);
    return f.commit();
}

QDomElement child(QDomDocument &doc, QDomElement parent, const QString &name) {
    QDomElement e = parent.firstChildElement(name);
    if (e.isNull()) {
        e = doc.createElement(name);
        parent.appendChild(e);
    }
    return e;
}

void setText(QDomDocument &doc, QDomElement e, const QString &value) {
    while (e.hasChildNodes()) e.removeChild(e.firstChild());
    e.appendChild(doc.createTextNode(value));
}

QString yesNo(bool b) { return b ? QStringLiteral("yes") : QStringLiteral("no"); }

// labwc's rc.xml = the system file with the user's input choices.
QByteArray buildRc() {
    QDomDocument doc;
    if (!doc.setContent(readAll(systemLabwcFile("rc.xml")))) doc.setContent(QByteArray("<labwc_config/>"));
    QDomElement root = doc.documentElement();
    // Window theme follows Light or Dark in Appearance.
    const bool dark = QSettings(configDir() + "/appearance.conf", QSettings::IniFormat).value("mode").toString() == "dark";
    setText(doc, child(doc, child(doc, root, "theme"), "name"), dark ? "ZunoOS-Dark" : "ZunoOS");
    QDomElement kb = child(doc, root, "keyboard");
    setText(doc, child(doc, kb, "repeatRate"), QString::number(input("repeatRate", 25).toInt()));
    setText(doc, child(doc, kb, "repeatDelay"), QString::number(input("repeatDelay", 600).toInt()));
    QDomElement li = root.firstChildElement("libinput");
    if (!li.isNull()) root.removeChild(li);
    li = doc.createElement("libinput");
    root.appendChild(li);
    for (const char *category : {"default", "touchpad"}) {
        QDomElement dev = doc.createElement("device");
        dev.setAttribute("category", category);
        li.appendChild(dev);
        const bool pad = QByteArray(category) == "touchpad";
        setText(doc, child(doc, dev, "naturalScroll"), yesNo(input(pad ? "touchpadNatural" : "mouseNatural", pad).toBool()));
        setText(doc, child(doc, dev, "pointerSpeed"),
                QString::number(input(pad ? "touchpadSpeed" : "mouseSpeed", 0.0).toDouble(), 'f', 2));
        if (pad) setText(doc, child(doc, dev, "tap"), yesNo(input("tapToClick", true).toBool()));
    }
    // Accessibility: zoom the whole screen with Super + = and Super + - (labwc's magnifier).
    if (input("a11y/zoomKeys", true).toBool()) {
        bool have = false;
        for (QDomElement k = kb.firstChildElement("keybind"); !k.isNull(); k = k.nextSiblingElement("keybind"))
            have = have || k.attribute("key") == "W-equal";
        if (!have) {
            for (auto [key, act] : {std::pair{"W-equal", "ZoomIn"}, std::pair{"W-minus", "ZoomOut"}, std::pair{"W-0", "ToggleMagnify"}}) {
                QDomElement b = doc.createElement("keybind");
                b.setAttribute("key", key);
                QDomElement a = doc.createElement("action");
                a.setAttribute("name", act);
                b.appendChild(a);
                kb.appendChild(b);
            }
        }
    }
    // Qt writes attributes in no fixed order, but labwc 0.8 needs an
    // action's name first: <action name="Execute" command="..."/>. Without
    // this, the keyboard shortcuts (Super+Space and the rest) are dropped.
    static const QRegularExpression action(R"re(<action\b([^>]*?)\s+name="([^"]*)")re");
    return QString::fromUtf8(doc.toByteArray(2)).replace(action, R"re(<action name="\2"\1)re").toUtf8();
}

// labwc's environment = the system file with the user's keyboard layout.
QByteArray buildEnvironment() {
    QByteArray out;
    for (const QByteArray &line : readAll(systemLabwcFile("environment")).split('\n'))
        if (!line.startsWith("XKB_DEFAULT_LAYOUT=") && !line.startsWith("XCURSOR_SIZE=") &&
            !line.startsWith("QT_FONT_DPI=") && !line.isEmpty())
            out += line + '\n';
    // Accessibility: pointer size, and larger text in other Qt apps.
    const int cursor = input("a11y/cursorSize", 24).toInt();
    out += "XCURSOR_SIZE=" + QByteArray::number(qBound(24, cursor, 64)) + '\n';
    const int text = QSettings(configDir() + "/appearance.conf", QSettings::IniFormat).value("Accessibility/textScale", 100).toInt();
    if (text > 100 && text <= 150) out += "QT_FONT_DPI=" + QByteArray::number(96 * text / 100) + '\n';
    const QString layout = input("layout", "us").toString();
    if (QRegularExpression("^[a-z]{2,8}(,[a-z]{2,8}){0,3}$").match(layout).hasMatch())
        out += "XKB_DEFAULT_LAYOUT=" + layout.toLatin1() + '\n';
    return out;
}

}  // namespace

QString configDir() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) + "/zunoos";
}

QVariant input(const QString &key, const QVariant &fallback) {
    return QSettings(configDir() + "/input.conf", QSettings::IniFormat).value(key, fallback);
}

void setInput(const QString &key, const QVariant &value) {
    {
        QSettings s(configDir() + "/input.conf", QSettings::IniFormat);
        s.setValue(key, value);
    }
    apply();
}

QList<Output> outputs() {
    QList<Output> list;
    QProcess p;
    p.start("wlr-randr", {});
    if (!p.waitForFinished(3000) || p.exitCode() != 0) return list;
    // "    1920x1080 px, 60.000000 Hz (preferred, current)"; some outputs give no rate.
    static const QRegularExpression modeRe(R"(^\s+(\d+)x(\d+) px(?:, ([\d.]+) Hz)?(.*)$)");
    bool inModes = false;
    for (const QString &line : QString::fromUtf8(p.readAllStandardOutput()).split('\n')) {
        if (line.isEmpty()) continue;
        if (!line.startsWith(' ')) {
            Output o;
            o.name = line.section(' ', 0, 0);
            o.description = line.section('"', 1, 1);
            list << o;
            inModes = false;
            continue;
        }
        if (list.isEmpty()) continue;
        Output &o = list.last();
        const QString t = line.trimmed();
        if (t.startsWith("Modes:")) { inModes = true; continue; }
        if (auto m = modeRe.match(line); inModes && m.hasMatch()) {
            o.modes << Mode{m.captured(1).toInt(), m.captured(2).toInt(), m.captured(3).toDouble(),
                            m.captured(4).contains("current"), m.captured(4).contains("preferred")};
            continue;
        }
        inModes = false;
        if (t.startsWith("Enabled:")) o.enabled = t.endsWith("yes");
        else if (t.startsWith("Scale:")) o.scale = t.section(' ', 1).toDouble();
    }
    return list;
}

bool setOutput(const QString &name, const QString &mode, double scale) {
    QStringList args{"--output", name};
    if (!mode.isEmpty()) args << "--mode" << mode;
    if (scale > 0) args << "--scale" << QString::number(scale, 'f', 2);
    const bool ok = QProcess::execute("wlr-randr", args) == 0;
    if (ok) {
        QSettings s(configDir() + "/displays.conf", QSettings::IniFormat);
        if (!mode.isEmpty()) s.setValue(name + "/mode", mode);
        if (scale > 0) s.setValue(name + "/scale", scale);
    }
    return ok;
}

// Other apps follow Light and Dark and the accent colour:
//   Qt apps (Files, Terminal, FeatherPad, ...) through qt6ct's colour scheme,
//   GTK apps (Firefox) through gtk-3.0/gtk-4.0 settings.ini,
//   Flatpak apps (libadwaita and GTK) through a Flatpak override.
// They pick it up the next time they open.
namespace {
QByteArray qtColors(bool dark, const QColor &accent) {
    // Qt's palette roles, in order: WindowText, Button, Light, Midlight, Dark, Mid,
    // Text, BrightText, ButtonText, Base, Window, Shadow, Highlight, HighlightedText,
    // Link, LinkVisited, AlternateBase, NoRole, ToolTipBase, ToolTipText, PlaceholderText.
    const QString a = accent.name();
    const QString link = dark ? accent.lighter(150).name() : a;
    const QStringList active = dark
        ? QStringList{"#f2f2f5", "#34343a", "#4a4a52", "#3c3c43", "#141417", "#2a2a30", "#f2f2f5", "#ffffff", "#f2f2f5",
                      "#26262b", "#1e1e22", "#000000", a, "#ffffff", link, "#b48cff", "#2c2c31", "#000000", "#2c2c31",
                      "#f2f2f5", "#8e8e96"}
        : QStringList{"#1d1d1f", "#ffffff", "#ffffff", "#ececf0", "#a0a0a8", "#d0d0d6", "#1d1d1f", "#ffffff", "#1d1d1f",
                      "#ffffff", "#f3f3f6", "#6e6e76", a, "#ffffff", link, "#8e44ad", "#f6f6f8", "#000000", "#ffffff",
                      "#1d1d1f", "#8e8e93"};
    QStringList disabled = active, inactive = active;
    const QString grey = dark ? "#6e6e76" : "#a0a0a8";
    for (int i : {0, 6, 8, 13, 19}) disabled[i] = grey;   // the text roles
    disabled[12] = dark ? "#3c3c43" : "#d0d0d6";           // highlight
    inactive[12] = dark ? "#3c3c43" : "#dcdce2";           // selection in windows not in front
    inactive[13] = dark ? "#f2f2f5" : "#1d1d1f";
    return ("[ColorScheme]\nactive_colors=" + active.join(", ") + "\ndisabled_colors=" + disabled.join(", ") +
            "\ninactive_colors=" + inactive.join(", ") + "\n").toUtf8();
}

void setIni(const QString &path, const QString &group, const QList<std::pair<QString, QVariant>> &values) {
    QDir().mkpath(QFileInfo(path).path());
    QSettings s(path, QSettings::IniFormat);
    s.beginGroup(group);
    for (const auto &[k, v] : values) s.setValue(k, v);
}
}  // namespace

void applyAppColors() {
    const QSettings look(configDir() + "/appearance.conf", QSettings::IniFormat);
    const QString mode = look.value("mode", "light").toString();
    const bool dark = mode == "dark" || (mode == "auto" && theme::dark());
    const QColor accent(look.value("accent", "#3440ff").toString());
    const QString home = QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation);
    // Qt
    const QString colors = configDir() + "/qt-colors.conf";
    writeIfChanged(colors, qtColors(dark, accent.isValid() ? accent : QColor(0x34, 0x40, 0xff)));
    const QString qt = home + "/qt6ct/qt6ct.conf";
    if (!QFile::exists(qt) && QFile::exists("/etc/skel/.config/qt6ct/qt6ct.conf")) {
        QDir().mkpath(QFileInfo(qt).path());
        QFile::copy("/etc/skel/.config/qt6ct/qt6ct.conf", qt);
        QFile(qt).setPermissions(QFile::ReadOwner | QFile::WriteOwner | QFile::ReadGroup | QFile::ReadOther);
    }
    setIni(qt, "Appearance", {{"custom_palette", true}, {"color_scheme_path", colors}});
    // GTK
    for (const QString &v : {QString("gtk-3.0"), QString("gtk-4.0")})
        setIni(home + "/" + v + "/settings.ini", "Settings", {{"gtk-application-prefer-dark-theme", dark}});
    // Flatpak apps: only when it changes, as it runs flatpak.
    const QByteArray scheme = dark ? "dark" : "light";
    if (writeIfChanged(configDir() + "/flatpak-scheme", scheme) && !QStandardPaths::findExecutable("flatpak").isEmpty())
        QProcess::execute("flatpak", {"override", "--user",
                                      "--env=ADW_DEBUG_COLOR_SCHEME=prefer-" + QString(scheme),
                                      "--env=GTK_THEME=Adwaita" + QString(dark ? ":dark" : "")});
}

void apply() {
    applyAppColors();
    const bool rc = writeIfChanged(userLabwc() + "/rc.xml", buildRc());
    const bool env = writeIfChanged(userLabwc() + "/environment", buildEnvironment());
    // labwc rereads rc.xml and the keyboard layout on reconfigure.
    if ((rc || env) && qEnvironmentVariableIsSet("LABWC_PID")) QProcess::execute("labwc", {"--reconfigure"});
    // Restore each connected display's resolution and scale.
    QSettings s(configDir() + "/displays.conf", QSettings::IniFormat);
    for (const Output &o : outputs()) {
        const QString mode = s.value(o.name + "/mode").toString();
        const double scale = s.value(o.name + "/scale", 0.0).toDouble();
        if (!mode.isEmpty() || scale > 0) {
            QStringList args{"--output", o.name};
            if (!mode.isEmpty()) args << "--mode" << mode;
            if (scale > 0) args << "--scale" << QString::number(scale, 'f', 2);
            QProcess::execute("wlr-randr", args);
        }
    }
}

}  // namespace zuno::prefs
