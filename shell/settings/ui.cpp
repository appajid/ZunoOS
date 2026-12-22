#include "ui.hpp"

#include "theme.hpp"

#include <QEnterEvent>
#include <QHBoxLayout>
#include <QMouseEvent>
#include <QLabel>
#include <QPainter>
#include <QPainterPath>
#include <QVBoxLayout>

namespace zuno::settings {

using namespace theme;

Switch::Switch(QWidget *parent) : QAbstractButton(parent) {
    setCheckable(true);
    setCursor(Qt::PointingHandCursor);
    setFixedSize(sizeHint());
}

void Switch::paintEvent(QPaintEvent *) {
    QPainter p(this);
    p.setRenderHint(QPainter::Antialiasing);
    const QRectF r = QRectF(rect()).adjusted(0.5, 0.5, -0.5, -0.5);
    QColor off = dark() ? QColor(80, 80, 88) : QColor(218, 218, 224);
    QColor track = isChecked() ? accent() : off;
    if (!isEnabled()) track.setAlpha(110);
    p.setPen(Qt::NoPen);
    p.setBrush(track);
    p.drawRoundedRect(r, r.height() / 2, r.height() / 2);
    const double d = r.height() - 4;
    const double x = isChecked() ? r.right() - d - 2 : r.left() + 2;
    p.setBrush(QColor(0, 0, 0, 40));
    p.drawEllipse(QRectF(x, r.top() + 2.6, d, d));
    p.setBrush(Qt::white);
    p.drawEllipse(QRectF(x, r.top() + 2, d, d));
}

QLabel *secondary(const QString &text, QWidget *parent) {
    auto *l = new QLabel(text, parent);
    l->setFont(uiFont(12));
    QPalette pal = l->palette();
    pal.setColor(QPalette::WindowText, secondaryText());
    l->setPalette(pal);
    l->setWordWrap(true);
    return l;
}

Group::Group(const QString &title, QWidget *parent) : QWidget(parent) {
    auto *outer = new QVBoxLayout(this);
    outer->setContentsMargins(0, 0, 0, 0);
    outer->setSpacing(6);
    if (!title.isEmpty()) {
        auto *h = new QLabel(title, this);
        h->setFont(uiFont(13, QFont::DemiBold));
        h->setContentsMargins(4, 0, 0, 0);
        outer->addWidget(h);
        keywords << title;
    }
    card = new QWidget(this);
    card->setObjectName("card");
    card->setAttribute(Qt::WA_StyledBackground);
    card->setStyleSheet(QStringLiteral("#card { background: %1; border: 1px solid %2; border-radius: 10px; }")
                            .arg(dark() ? "#2c2c31" : "#ffffff", dark() ? "#3a3a40" : "#e2e2e7"));
    rows = new QVBoxLayout(card);
    rows->setContentsMargins(14, 4, 14, 4);
    rows->setSpacing(0);
    outer->addWidget(card);
}

QWidget *Group::addWidget(QWidget *w) {
    if (rows->count()) {
        auto *line = new QFrame(card);
        line->setFixedHeight(1);
        line->setStyleSheet(QStringLiteral("background: %1;").arg(dark() ? "#3a3a40" : "#ececf0"));
        rows->addWidget(line);
    }
    w->setParent(card);
    rows->addWidget(w);
    return w;
}

QWidget *Group::row(const QString &title, QWidget *control, const QString &detail) {
    auto *r = new QWidget;
    auto *h = new QHBoxLayout(r);
    h->setContentsMargins(0, 9, 0, 9);
    h->setSpacing(12);
    auto *col = new QVBoxLayout;
    col->setSpacing(1);
    auto *t = new QLabel(title, r);
    t->setFont(uiFont(13));
    col->addWidget(t);
    if (!detail.isEmpty()) col->addWidget(secondary(detail, r));
    h->addLayout(col, 1);
    if (control) {
        control->setParent(r);
        h->addWidget(control, 0, Qt::AlignVCenter | Qt::AlignRight);
    }
    keywords << title;
    return addWidget(r);
}

namespace {
class ClickRow : public QWidget {
public:
    std::function<void()> onClick;
    using QWidget::QWidget;
protected:
    void mouseReleaseEvent(QMouseEvent *e) override {
        if (e->button() == Qt::LeftButton && rect().contains(e->position().toPoint()) && onClick) onClick();
    }
    void enterEvent(QEnterEvent *) override { hover = true; update(); }
    void leaveEvent(QEvent *) override { hover = false; update(); }
    void paintEvent(QPaintEvent *) override {
        if (!hover) return;
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        p.setPen(Qt::NoPen);
        p.setBrush(dark() ? QColor(255, 255, 255, 14) : QColor(0, 0, 0, 10));
        p.drawRoundedRect(QRectF(rect()).adjusted(-8, 1, 8, -1), 6, 6);
    }
private:
    bool hover = false;
};
}  // namespace

QWidget *Group::actionRow(const QString &title, const QString &detail, QWidget *trailing, std::function<void()> onClick) {
    auto *r = new ClickRow;
    r->onClick = std::move(onClick);
    r->setCursor(Qt::PointingHandCursor);
    auto *h = new QHBoxLayout(r);
    h->setContentsMargins(0, 8, 0, 8);
    h->setSpacing(12);
    auto *col = new QVBoxLayout;
    col->setSpacing(1);
    auto *t = new QLabel(title, r);
    t->setFont(uiFont(13));
    col->addWidget(t);
    if (!detail.isEmpty()) col->addWidget(secondary(detail, r));
    h->addLayout(col, 1);
    if (trailing) {
        trailing->setParent(r);
        h->addWidget(trailing, 0, Qt::AlignVCenter | Qt::AlignRight);
    }
    keywords << title;
    return addWidget(r);
}

void Group::clear() {
    while (QLayoutItem *i = rows->takeAt(0)) {
        delete i->widget();
        delete i;
    }
}

void Group::paintEvent(QPaintEvent *) {}

Page::Page(const QString &title_, Glyph glyph_, const QColor &tint_, QWidget *parent)
    : QScrollArea(parent), title(title_), glyph(glyph_), tint(tint_) {
    setFrameShape(QFrame::NoFrame);
    setWidgetResizable(true);
    setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
    auto *body = new QWidget;
    body->setObjectName("pagebody");
    body->setStyleSheet(QStringLiteral("#pagebody { background: %1; }").arg(dark() ? "#1f1f23" : "#f3f3f6"));
    column = new QVBoxLayout(body);
    column->setContentsMargins(28, 22, 28, 28);
    column->setSpacing(22);
    auto *heading = new QLabel(title, body);
    heading->setFont(uiFont(22, QFont::Bold));
    column->addWidget(heading);
    column->addStretch(1);
    setWidget(body);
}

Group *Page::group(const QString &title) {
    auto *g = new Group(title, widget());
    column->insertWidget(column->count() - 1, g);
    groups << g;
    return g;
}

void Page::note(const QString &text) {
    auto *l = secondary(text, widget());
    l->setContentsMargins(4, 0, 4, 0);
    column->insertWidget(column->count() - 1, l);
}

QStringList Page::words() const {
    QStringList w{title};
    for (const Group *g : groups) w << g->words();
    return w;
}

}  // namespace zuno::settings
