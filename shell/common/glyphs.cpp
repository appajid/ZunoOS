#include "glyphs.hpp"

#include <QPainter>
#include <QPainterPath>

namespace zuno {

void drawGlyph(QPainter &p, const QRectF &r, Glyph g, const QColor &c) {
    p.save();
    p.setRenderHint(QPainter::Antialiasing);
    p.translate(r.topLeft());
    p.scale(r.width() / 24.0, r.height() / 24.0);
    QPen pen(c, 2.0, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin);
    p.setPen(pen);
    p.setBrush(Qt::NoBrush);
    switch (g) {
    case Glyph::Wifi:
        for (int i = 0; i < 3; ++i) {
            const double rr = 4 + i * 4.5;
            p.drawArc(QRectF(12 - rr, 18 - rr, 2 * rr, 2 * rr), 45 * 16, 90 * 16);
        }
        p.setBrush(c);
        p.drawEllipse(QPointF(12, 18), 1.4, 1.4);
        break;
    case Glyph::Bluetooth: {
        QPainterPath b;
        b.moveTo(7, 7.5); b.lineTo(17, 16); b.lineTo(12, 20.5); b.lineTo(12, 3.5); b.lineTo(17, 8); b.lineTo(7, 16.5);
        p.drawPath(b);
        break;
    }
    case Glyph::Moon: {
        QPainterPath m;
        m.addEllipse(QPointF(12, 12), 8, 8);
        QPainterPath cut;
        cut.addEllipse(QPointF(16.5, 8.5), 7, 7);
        p.setPen(Qt::NoPen);
        p.setBrush(c);
        p.drawPath(m.subtracted(cut));
        break;
    }
    case Glyph::Sun:
        p.setBrush(c);
        p.drawEllipse(QPointF(12, 12), 4, 4);
        for (int k = 0; k < 8; ++k) {
            p.save();
            p.translate(12, 12);
            p.rotate(45 * k);
            p.drawLine(QPointF(0, 7), QPointF(0, 9.5));
            p.restore();
        }
        break;
    case Glyph::Speaker: {
        QPainterPath s;
        s.moveTo(3, 9); s.lineTo(7, 9); s.lineTo(12, 5); s.lineTo(12, 19); s.lineTo(7, 15); s.lineTo(3, 15); s.closeSubpath();
        p.setBrush(c);
        p.drawPath(s);
        p.setBrush(Qt::NoBrush);
        p.drawArc(QRectF(10, 8, 8, 8), -50 * 16, 100 * 16);
        p.drawArc(QRectF(9, 4.5, 13, 15), -50 * 16, 100 * 16);
        break;
    }
    case Glyph::Appearance:
        p.drawEllipse(QPointF(12, 12), 8, 8);
        p.setBrush(c);
        p.drawPie(QRectF(4, 4, 16, 16), 90 * 16, 180 * 16);
        break;
    case Glyph::Dock:
        p.drawRoundedRect(QRectF(3, 5, 18, 14), 3, 3);
        p.setBrush(c);
        p.drawRoundedRect(QRectF(5.5, 14, 13, 3), 1.5, 1.5);
        break;
    case Glyph::Display:
        p.drawRoundedRect(QRectF(3, 4, 18, 12), 2, 2);
        p.drawLine(QPointF(9, 20), QPointF(15, 20));
        p.drawLine(QPointF(12, 16), QPointF(12, 20));
        break;
    case Glyph::Keyboard:
        p.drawRoundedRect(QRectF(2.5, 6, 19, 12), 2, 2);
        p.setBrush(c);
        p.setPen(Qt::NoPen);
        for (int r = 0; r < 2; ++r)
            for (int k = 0; k < 5; ++k) p.drawRect(QRectF(5 + k * 3.1, 8.5 + r * 3, 1.8, 1.6));
        p.drawRect(QRectF(7, 14.6, 10, 1.6));
        break;
    case Glyph::Mouse:
        p.drawRoundedRect(QRectF(7, 3, 10, 18), 5, 5);
        p.drawLine(QPointF(12, 3), QPointF(12, 9));
        break;
    case Glyph::Bell: {
        QPainterPath b;
        b.moveTo(5, 17); b.cubicTo(7, 14, 6, 6, 12, 5); b.cubicTo(18, 6, 17, 14, 19, 17); b.closeSubpath();
        p.setBrush(c);
        p.drawPath(b);
        p.drawEllipse(QPointF(12, 19.5), 1.6, 1.6);
        break;
    }
    case Glyph::Disk:
        p.drawRoundedRect(QRectF(3, 7, 18, 10), 2, 2);
        p.setBrush(c);
        p.drawEllipse(QPointF(17, 12), 1.2, 1.2);
        break;
    case Glyph::Info:
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5);
        p.drawLine(QPointF(12, 11), QPointF(12, 16.5));
        p.setBrush(c);
        p.drawEllipse(QPointF(12, 7.8), 1.1, 1.1);
        break;
    case Glyph::Search:
        p.drawEllipse(QPointF(10.5, 10.5), 6, 6);
        p.drawLine(QPointF(15, 15), QPointF(20, 20));
        break;
    case Glyph::Clock:
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5);
        p.drawLine(QPointF(12, 12), QPointF(12, 7));
        p.drawLine(QPointF(12, 12), QPointF(15.5, 14));
        break;
    case Glyph::History: {   // a clock with an arrow going back (backups)
        p.drawArc(QRectF(3.5, 3.5, 17, 17), 200 * 16, -310 * 16);
        const QPointF tip(4.2, 8.6);
        p.drawLine(tip, tip + QPointF(-0.6, 3.4));
        p.drawLine(tip, tip + QPointF(3.3, 0.9));
        p.drawLine(QPointF(12, 12), QPointF(12, 7.5));
        p.drawLine(QPointF(12, 12), QPointF(15, 14));
        break;
    }
    case Glyph::Printer:
        p.drawRoundedRect(QRectF(3.5, 8.5, 17, 8), 2, 2);
        p.drawLine(QPointF(7.5, 8.5), QPointF(7.5, 3.5));
        p.drawLine(QPointF(7.5, 3.5), QPointF(16.5, 3.5));
        p.drawLine(QPointF(16.5, 3.5), QPointF(16.5, 8.5));
        p.drawRect(QRectF(7.5, 13.5, 9, 7));
        break;
    case Glyph::Hand: {   // a raised hand (privacy)
        QPainterPath h;
        h.moveTo(7, 13);
        h.lineTo(7, 6.5);
        h.moveTo(10, 11);
        h.lineTo(10, 4.5);
        h.moveTo(13, 11);
        h.lineTo(13, 4);
        h.moveTo(16, 11.5);
        h.lineTo(16, 6);
        h.moveTo(7, 13);
        h.cubicTo(7, 18, 9.5, 20.5, 12.5, 20.5);
        h.cubicTo(15.5, 20.5, 17.5, 18.5, 18.5, 16);
        h.lineTo(20.5, 11.5);
        h.moveTo(16, 13.5);
        h.lineTo(16, 11.5);
        p.drawPath(h);
        break;
    }
    case Glyph::Battery:
        p.drawRoundedRect(QRectF(2.5, 7, 17, 10), 2.5, 2.5);
        p.setBrush(c);
        p.drawRoundedRect(QRectF(20.5, 10, 1.8, 4), 0.8, 0.8);
        p.drawRoundedRect(QRectF(4.5, 9, 10, 6), 1.2, 1.2);
        break;
    case Glyph::Lock:
        p.drawArc(QRectF(8, 4, 8, 9), 0, 180 * 16);
        p.drawLine(QPointF(8, 8.5), QPointF(8, 11));
        p.drawLine(QPointF(16, 8.5), QPointF(16, 11));
        p.setBrush(c);
        p.drawRoundedRect(QRectF(6, 11, 12, 9), 2, 2);
        break;
    case Glyph::Access:
        p.drawEllipse(QPointF(12, 12), 9, 9);
        p.setBrush(c);
        p.drawEllipse(QPointF(12, 7), 1.6, 1.6);
        p.setBrush(Qt::NoBrush);
        p.drawLine(QPointF(7.5, 10), QPointF(16.5, 10));
        p.drawLine(QPointF(12, 10), QPointF(12, 14));
        p.drawLine(QPointF(12, 14), QPointF(9.5, 18));
        p.drawLine(QPointF(12, 14), QPointF(14.5, 18));
        break;
    case Glyph::Globe:
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5);
        p.drawEllipse(QRectF(8, 3.5, 8, 17));
        p.drawLine(QPointF(3.5, 12), QPointF(20.5, 12));
        p.drawLine(QPointF(5, 7.5), QPointF(19, 7.5));
        p.drawLine(QPointF(5, 16.5), QPointF(19, 16.5));
        break;
    case Glyph::Person:
        p.setBrush(c);
        p.drawEllipse(QPointF(12, 8.5), 4, 4);
        p.drawChord(QRectF(4.5, 14, 15, 13), 0, 180 * 16);
        break;
    case Glyph::Check:
        p.drawPolyline(QPolygonF{QPointF(5, 12.5), QPointF(10, 17), QPointF(19, 7)});
        break;
    case Glyph::Switches:
        p.drawRoundedRect(QRectF(3, 5, 18, 6), 3, 3);
        p.drawRoundedRect(QRectF(3, 13, 18, 6), 3, 3);
        p.setBrush(c);
        p.drawEllipse(QPointF(15, 8), 2.2, 2.2);
        p.drawEllipse(QPointF(9, 16), 2.2, 2.2);
        break;
    }
    p.restore();
}

QPixmap glyphPixmap(Glyph g, int px, const QColor &c, qreal dpr) {
    QPixmap pm(QSize(px, px) * dpr);
    pm.setDevicePixelRatio(dpr);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    drawGlyph(p, QRectF(0, 0, px, px), g, c);
    return pm;
}

}  // namespace zuno
