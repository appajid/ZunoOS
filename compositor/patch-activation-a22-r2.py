from pathlib import Path
import sys
p=Path(sys.argv[1])/'desktop-shell/shell.c';s=p.read_text()
a='get_shell_surface(struct weston_surface *surface)\n{\n\tif (weston_surface_is_desktop_surface(surface)) {'
b='get_shell_surface(struct weston_surface *surface)\n{\n\t/* Some activation candidates have no desktop main surface. */\n\tif (!surface) return NULL;\n\tif (weston_surface_is_desktop_surface(surface)) {'
assert s.count(a)==1;s=s.replace(a,b)
a='\tmain_surface = weston_surface_get_main_surface(focus_view->surface);\n\tif (!get_shell_surface(main_surface))'
b='\tmain_surface = weston_surface_get_main_surface(focus_view->surface);\n\tif (!main_surface) {\n\t\tweston_log("ZUNO_A22 ACTIVATION_WITHOUT_MAIN_SURFACE\\n");\n\t\treturn;\n\t}\n\tif (!get_shell_surface(main_surface))'
assert s.count(a)==1;s=s.replace(a,b)
a='\tif (surface->committed == black_surface_committed) {'
b='\t/* Fade curtains also use the no-op commit callback, but their private\n\t * data is a shell, not a fullscreen view. Check the distinct label role. */\n\tif (surface->committed == black_surface_committed &&\n\t    surface->get_label == black_surface_get_label) {'
assert s.count(a)==1;s=s.replace(a,b)
a='\t\tshell->fade.curtain = NULL;\n\t\tbreak;'
b='\t\tshell->fade.curtain = NULL;\n\t\tweston_log("ZUNO_A22 FADE_IN_COMPLETE\\n");\n\t\tbreak;'
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
