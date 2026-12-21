#pragma once
#include <QIcon>
#include <QString>
#include <QStringList>
#include <optional>

namespace zuno {

// A launchable app from a freedesktop .desktop entry.
struct App {
    QString id;          // desktop file name without .desktop, e.g. "org.kde.kcalc"
    QString path;
    QString name;
    QString iconName;
    QString exec;
    QString wmClass;     // StartupWMClass, used to match running windows
    QStringList keywords;
    bool noDisplay = false;

    QIcon icon() const;
    bool launch(const QStringList &files = {}) const;
    bool matches(const QString &appId) const;   // window app_id belongs to this app
};

std::optional<App> findApp(const QString &id);
QList<App> allApps();                           // visible apps, sorted by name
std::optional<App> appForWindow(const QString &appId);

}  // namespace zuno
