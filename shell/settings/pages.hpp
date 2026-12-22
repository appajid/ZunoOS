#pragma once
#include "ui.hpp"

namespace zuno::settings {

// Pages whose service or hardware is present, in sidebar order.
QList<Page *> allPages();

// In system.cpp; each returns nullptr when its tool or hardware is missing.
Page *networkPage();
Page *bluetoothPage();
Page *soundPage();
Page *dateTimePage();
Page *powerPage();

}  // namespace zuno::settings
