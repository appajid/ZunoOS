#pragma once
#include "ui.hpp"

class QApplication;

namespace zuno::settings {

// Pages whose service or hardware is present, in sidebar order.
QList<Page *> allPages();

// In pages.cpp, also used by the Setup Assistant.
Page *appearancePage();
Page *dockPage();

// In system.cpp; each returns nullptr when its tool or hardware is missing.
Page *networkPage();
Page *bluetoothPage();
Page *soundPage();
Page *dateTimePage();
Page *powerPage();

// In users.cpp.
Page *usersPage();

// In region.cpp.
Page *regionPage();

// In access.cpp.
Page *accessibilityPage();

// In update.cpp.
Page *softwareUpdatePage();

// In backup.cpp.
Page *backupPage();

// In printers.cpp; nullptr without CUPS.
Page *printersPage();

// In privacy.cpp.
Page *privacyPage();

// In input.cpp: the Input Sources group of the Keyboard page.
void addInputSources(Page *page, const QString &layout);

// In setup.cpp: the first-login Setup Assistant.
int runSetup(QApplication &app, int startStep);

}  // namespace zuno::settings
