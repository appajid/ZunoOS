#!/usr/bin/env python3
"""Patch the exact retained Weston 14.0.2 desktop shell, never a system install."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'desktop-shell/shell.c';s=p.read_text()
def replace(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
replace('#include <unistd.h>','#include <unistd.h>\n#include <fcntl.h>')
replace('static void\nlock_surface_committed', 'static void lock(struct desktop_shell *shell);\n\nstatic void\nlock_surface_committed')
replace('\tshell_fade(shell, FADE_IN);\n}\n\nstatic void\nhandle_lock_surface_destroy','\tstruct weston_seat *seat;\n\twl_list_for_each(seat, &shell->compositor->seat_list, link) {\n\t\tstruct weston_keyboard *keyboard = weston_seat_get_keyboard(seat);\n\t\tif (keyboard) weston_keyboard_set_focus(keyboard, surface);\n\t}\n\tweston_compositor_wake(shell->compositor);\n\tshell_fade(shell, FADE_IN);\n\tweston_log("ZUNO_M110 LOCK_MAPPED\\n");\n}\n\nstatic void\nhandle_lock_surface_destroy')
replace('\tif (!shell->locked)\n\t\treturn;\n\n\tif (shell->lock_surface)', '\tif (!shell->locked) {\n\t\tstruct weston_seat *seat;\n\t\twl_list_for_each(seat, &shell->compositor->seat_list, link)\n\t\t\tweston_seat_break_desktop_grabs(seat);\n\t\tlock(shell);\n\t}\n\n\tif (shell->lock_surface)')
replace('\tshell->locked = false;\n\tshell_fade(shell, FADE_IN);','\tshell->locked = false;\n\tunlink("/run/zuno-lock/locked");\n\tweston_log("ZUNO_M110 UNLOCKED\\n");\n\tshell_fade(shell, FADE_IN);')
replace('\tshell->locked = true;', '\tint marker = open("/run/zuno-lock/locked", O_CREAT | O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0600);\n\tif (marker < 0) { weston_log("ZUNO_M110 LOCK_MARKER_FAILED\\n"); exit(1); }\n\tclose(marker);\n\tshell->locked = true;')
replace('\t/* If desktop-shell client has gone away, unlock immediately. */\n\tif (!shell->child.desktop_shell) {\n\t\tresume_desktop(shell);\n\t\treturn;\n\t}', '\t/* Fail closed when the trusted UI is absent. */\n\tif (!shell->child.desktop_shell) return;')
replace('\tif (shell->locked)\n\t\tresume_desktop(shell);\n\n\tshell->child.desktop_shell = NULL;', '\t/* Keep the lock layer and hidden app layers on shell death. */\n\tshell->child.desktop_shell = NULL;')
replace('\t\tshell->child.desktop_shell = resource;\n\t\treturn;', '\t\tshell->child.desktop_shell = resource;\n\t\tif (shell->locked) {\n\t\t\tweston_desktop_shell_send_prepare_lock_surface(resource);\n\t\t\tshell->prepare_event_sent = true;\n\t\t}\n\t\treturn;')
replace('\tstruct weston_surface *es = view->surface;', '\tif (shell->locked) return;\n\tstruct weston_surface *es = view->surface;')
replace('\tstruct switcher *switcher;\n\n\tswitcher = malloc', '\tstruct switcher *switcher;\n\tif (shell->locked) return;\n\n\tswitcher = malloc')
# Avoid regaining normal app focus on VT/session return.
replace('\tif (!compositor->session_active)\n\t\treturn;', '\tif (!compositor->session_active || shell->locked)\n\t\treturn;')
# Add compositor-level Super+L, independent of which app has focus.
mark='static void\nshell_add_bindings(struct weston_compositor *ec, struct desktop_shell *shell)'
assert mark in s
s=s.replace(mark,'''static void
zuno_lock_binding(struct weston_keyboard *keyboard, const struct timespec *time,
                  uint32_t key, void *data)
{
 struct desktop_shell *shell = data;
 struct weston_seat *seat;
 if (shell->locked) return;
 wl_list_for_each(seat, &shell->compositor->seat_list, link)
  weston_seat_break_desktop_grabs(seat);
 lock(shell);
 weston_compositor_wake(shell->compositor);
}

'''+mark)
replace('\tmod = shell->binding_modifier;', '\tweston_compositor_add_key_binding(ec, KEY_L, MODIFIER_SUPER, zuno_lock_binding, shell);\n\tmod = shell->binding_modifier;')
# Restarted compositor must lock before admitting any client surfaces.
mark='\tshell_add_bindings(ec, shell);'
replace(mark,mark+'\n\tif (access("/run/zuno-lock/locked", F_OK) == 0) lock(shell);')
p.write_text(s)
print('M110_WESTON_PATCHED')
