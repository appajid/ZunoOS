#pragma once
#include <QString>
#include <optional>

namespace zuno {

// Evaluates simple arithmetic typed into Spotlight: + - * / ^ % and brackets,
// also × and ÷. Returns nothing unless the text is a complete expression with
// at least one operator.
std::optional<double> calculate(const QString &text);
QString formatNumber(double v);

}  // namespace zuno
