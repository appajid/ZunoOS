#include "calc.hpp"

#include <QLocale>
#include <cmath>

namespace zuno {
namespace {

struct Parser {
    QString s;
    int i = 0;
    bool ok = true;
    int depth = 0;

    void skip() { while (i < s.size() && s[i].isSpace()) ++i; }
    bool eat(QChar c) {
        skip();
        if (i < s.size() && s[i] == c) { ++i; return true; }
        return false;
    }
    double expr() {          // term (('+'|'-') term)*
        double v = term();
        for (;;) {
            if (eat('+')) v += term();
            else if (eat('-')) v -= term();
            else return v;
        }
    }
    double term() {          // power (('*'|'/'|'%') power)*
        double v = power();
        for (;;) {
            if (eat('*')) v *= power();
            else if (eat('/')) { const double d = power(); if (d == 0) ok = false; else v /= d; }
            else if (eat('%')) { const double d = power(); if (d == 0) ok = false; else v = std::fmod(v, d); }
            else return v;
        }
    }
    double power() {         // unary ('^' power)?
        const double b = unary();
        if (eat('^')) return std::pow(b, power());
        return b;
    }
    double unary() {
        if (eat('-')) return -unary();
        if (eat('+')) return unary();
        return atom();
    }
    double atom() {
        if (eat('(')) {
            if (++depth > 64) { ok = false; return 0; }
            const double v = expr();
            --depth;
            if (!eat(')')) ok = false;
            return v;
        }
        skip();
        const int start = i;
        while (i < s.size() && (s[i].isDigit() || s[i] == '.')) ++i;
        bool good = false;
        const double v = s.mid(start, i - start).toDouble(&good);
        if (!good) ok = false;
        return v;
    }
};

}  // namespace

std::optional<double> calculate(const QString &text) {
    QString s = text.trimmed();
    s.replace(QChar(0x00D7), '*').replace(QChar(0x00F7), '/').replace(',', "");
    if (s.isEmpty() || s.size() > 200) return std::nullopt;
    bool hasOp = false, hasDigit = false;
    for (int k = 0; k < s.size(); ++k) {
        const QChar c = s[k];
        if (c.isDigit()) hasDigit = true;
        else if (QStringLiteral("+-*/^%").contains(c) && k > 0) hasOp = true;
        else if (!c.isSpace() && c != '.' && c != '(' && c != ')' && c != '-' && c != '+') return std::nullopt;
    }
    if (!hasOp || !hasDigit) return std::nullopt;
    Parser p{s};
    const double v = p.expr();
    p.skip();
    if (!p.ok || p.i != s.size() || !std::isfinite(v)) return std::nullopt;
    return v;
}

QString formatNumber(double v) {
    if (std::abs(v) >= 1e15 || (v != 0 && std::abs(v) < 1e-9)) return QString::number(v, 'g', 12);
    QString out = QLocale().toString(v, 'f', 10);
    if (out.contains(QLocale().decimalPoint())) {
        while (out.endsWith('0')) out.chop(1);
        if (out.endsWith(QLocale().decimalPoint())) out.chop(1);
    }
    return out;
}

}  // namespace zuno
