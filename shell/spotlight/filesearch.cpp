#include "filesearch.hpp"

#include <QDir>
#include <QFileInfo>
#include <QStandardPaths>
#include <QStack>

namespace zuno {

FileSearch::FileSearch(QObject *parent) : QObject(parent), worker(new QObject) {
    worker->moveToThread(&thread);
    connect(&thread, &QThread::finished, worker, &QObject::deleteLater);
    thread.start(QThread::LowPriority);
}

FileSearch::~FileSearch() {
    ++generation;
    thread.quit();
    thread.wait();
}

void FileSearch::search(const QString &query) {
    const quint64 gen = ++generation;
    if (query.trimmed().size() < 2) {
        emit results(query, {});
        return;
    }
    QMetaObject::invokeMethod(worker, [this, gen, query] {
        const QString q = query.trimmed();
        QStringList starts, contains;
        QStringList roots;
        for (auto loc : {QStandardPaths::DesktopLocation, QStandardPaths::DocumentsLocation,
                         QStandardPaths::DownloadLocation, QStandardPaths::PicturesLocation,
                         QStandardPaths::MusicLocation, QStandardPaths::MoviesLocation})
            for (const QString &p : QStandardPaths::standardLocations(loc))
                if (!roots.contains(p) && p != QDir::homePath()) roots << p;
        roots << QDir::homePath();   // last: only its top level and unlisted folders

        int seen = 0;
        QSet<QString> visited;
        for (const QString &root : roots) {
            QStack<std::pair<QString, int>> todo;
            todo.push({root, 0});
            while (!todo.isEmpty()) {
                if (generation != gen) return;   // a newer search replaced this one
                auto [dir, depth] = todo.pop();
                if (visited.contains(dir)) continue;
                visited.insert(dir);
                const QFileInfoList entries =
                    QDir(dir).entryInfoList(QDir::AllEntries | QDir::NoDotAndDotDot | QDir::NoSymLinks);
                for (const QFileInfo &fi : entries) {
                    if (++seen > kMaxEntries) break;
                    const QString name = fi.fileName();
                    if (name.startsWith('.')) continue;
                    if (name.startsWith(q, Qt::CaseInsensitive)) starts << fi.filePath();
                    else if (name.contains(q, Qt::CaseInsensitive)) contains << fi.filePath();
                    if (fi.isDir() && depth < kMaxDepth && (root != QDir::homePath() || depth == 0))
                        todo.push({fi.filePath(), depth + 1});
                }
                if (seen > kMaxEntries || starts.size() >= kMaxResults) break;
            }
            if (seen > kMaxEntries || starts.size() >= kMaxResults) break;
        }
        QStringList out = starts + contains;
        out.removeDuplicates();
        out = out.mid(0, kMaxResults);
        if (generation == gen) emit results(query, out);
    });
}

}  // namespace zuno
