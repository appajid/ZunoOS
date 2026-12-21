#pragma once
#include <QWidget>

namespace zuno {

enum class Edge { Top, Bottom };

// Turns a top-level widget into a panel docked to a screen edge.
// With LayerShellQt (ZunoOS images) it becomes a layer-shell surface that
// reserves `exclusive` pixels. Without it, labwc window rules place it.
void makePanel(QWidget *w, Edge edge, int exclusive, bool fullWidth, const char *ns);

// Turns a top-level widget into a full-screen overlay that takes the keyboard
// (Spotlight, Launchpad). Without LayerShellQt it is a frameless full-screen window.
void makeOverlay(QWidget *w, const char *ns);

}  // namespace zuno
