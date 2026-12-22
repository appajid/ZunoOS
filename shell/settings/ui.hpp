#pragma once
#include "glyphs.hpp"

#include <QAbstractButton>
#include <QScrollArea>
#include <QStringList>

class QVBoxLayout;
class QLabel;

namespace zuno::settings {

// A macOS-style on/off switch.
class Switch : public QAbstractButton {
    Q_OBJECT
public:
    explicit Switch(QWidget *parent = nullptr);
    QSize sizeHint() const override { return {38, 22}; }

protected:
    void paintEvent(QPaintEvent *) override;
};

// A rounded card of rows, with an optional heading above it.
class Group : public QWidget {
    Q_OBJECT
public:
    explicit Group(const QString &title = {}, QWidget *parent = nullptr);
    // A row: title (and optional detail text) on the left, control on the right.
    QWidget *row(const QString &title, QWidget *control = nullptr, const QString &detail = {});
    QWidget *addWidget(QWidget *w);   // a full-width row
    QStringList words() const { return keywords; }

protected:
    void paintEvent(QPaintEvent *) override;

private:
    QVBoxLayout *rows;
    QWidget *card;
    QStringList keywords;
};

// One page: a large title and groups, scrolling as needed.
class Page : public QScrollArea {
    Q_OBJECT
public:
    Page(const QString &title, Glyph glyph, const QColor &tint, QWidget *parent = nullptr);
    Group *group(const QString &title = {});
    void note(const QString &text);   // small grey text under the groups
    QString title;
    Glyph glyph;
    QColor tint;
    QStringList words() const;   // for search: titles of the page, groups and rows

private:
    QVBoxLayout *column;
    QList<Group *> groups;
};

QLabel *secondary(const QString &text, QWidget *parent = nullptr);

}  // namespace zuno::settings
