#pragma once
// The App Center's view of Flathub and of the apps installed with Flatpak.
// The list of apps comes from the AppStream file that Flatpak keeps for each
// remote, so browsing and search work without the network; only installing,
// updating and screenshots need it.
#include <QHash>
#include <QIcon>
#include <QObject>
#include <QSet>
#include <QStringList>

class QNetworkAccessManager;

namespace zuno::appcenter {

struct AppInfo {
    QString id;            // org.gimp.GIMP
    QString name, summary, developer, license, homepage;
    QStringList description;   // paragraphs; list items start with "• "
    QStringList categories;    // AppStream main categories: Graphics, AudioVideo, ...
    QString iconPath;          // cached 128x128 icon from the AppStream data
    QString screenshot;        // a screenshot thumbnail URL, if any
    // Apps ZunoOS offers that are not on Flathub (GenOffice): downloaded from
    // the maker's GitHub releases and kept in the person's home folder.
    QString source = "flathub";   // "flathub" or "zunoos"
    QString github, asset;        // owner/repo, and a pattern for the release file
    QString unavailable;          // why it cannot be installed on this computer
    QIcon icon() const;
};

struct Installed {
    QString id, name, version, size;
};

struct Update {
    QString id, name, version;
};

class Store : public QObject {
    Q_OBJECT
public:
    explicit Store(QObject *parent = nullptr);

    bool hasFlathub() const { return flathub; }
    const QList<AppInfo> &apps() const { return catalog; }
    const AppInfo *find(const QString &id) const;
    QList<const AppInfo *> search(const QString &text, const QString &category = {}) const;
    QList<const AppInfo *> featured() const;

    bool isInstalled(const QString &id) const { return installedIds.contains(id); }
    const QList<Installed> &installed() const { return installedList; }
    const QList<Update> &updates() const { return updateList; }
    bool isBusy(const QString &id) const { return busy.contains(id) || (busy.contains("*") && !id.isEmpty()); }

    void load();                 // read the remote, the catalog and the installed apps
    void refreshCatalog();       // download a fresh catalog from Flathub
    void addFlathub();           // set up Flathub (asks for the admin password)
    void install(const QString &id);
    void remove(const QString &id);
    void update(const QString &id = {});   // empty: update everything
    void open(const QString &id);
    int progress(const QString &id) const { return downloads.value(id, -1); }   // percent, or -1
    int flathubCount() const { return catalog.size() - extras.size(); }

signals:
    void changed();                                    // anything shown may have changed
    void failed(const QString &what, const QString &why);

private:
    void readRemotes();
    void readCatalog();
    void readInstalled();
    void readUpdates();
    void run(const QString &id, const QStringList &args, const QString &what);
    void loadExtras();
    void mergeExtras();
    void installExtra(const QString &id);
    void unpackExtra(const QString &id, const QString &file, const QString &version);
    void checkExtraUpdates();
    QString extraDir(const QString &id) const;

    bool flathub = false;
    QString appstreamDir;
    QList<AppInfo> catalog;
    QHash<QString, int> index;
    QSet<QString> installedIds;
    QList<Installed> installedList;
    QList<Update> updateList, flatpakUpdates;
    void rebuildUpdates();
    QSet<QString> busy;
    QList<AppInfo> extras;
    QHash<QString, int> downloads;
    QHash<QString, QString> latest;   // extra app id -> newest version on GitHub
    QNetworkAccessManager *net = nullptr;
};

// The categories shown in the sidebar: AppStream name and label.
QList<std::pair<QString, QString>> categories();

}  // namespace zuno::appcenter
