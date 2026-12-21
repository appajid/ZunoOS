#pragma once
#include <QObject>
#include <QStringList>
#include <QThread>
#include <atomic>

namespace zuno {

// Finds files by name in the user's folders when asked, on a worker thread.
// There is no index and nothing runs in the background between searches.
class FileSearch : public QObject {
    Q_OBJECT
public:
    explicit FileSearch(QObject *parent = nullptr);
    ~FileSearch() override;
    void search(const QString &query);   // cancels any search still running

    static constexpr int kMaxResults = 8;
    static constexpr int kMaxEntries = 40000;   // bound the walk on very large homes
    static constexpr int kMaxDepth = 6;

signals:
    void results(const QString &query, const QStringList &paths);

private:
    QThread thread;
    QObject *worker;
    std::atomic<quint64> generation{0};
};

}  // namespace zuno
