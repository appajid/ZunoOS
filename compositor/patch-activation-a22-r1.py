from pathlib import Path
import sys
p=Path(sys.argv[1])/'desktop-shell/shell.c';s=p.read_text()
a='get_shell_surface(struct weston_surface *surface)\n{\n\tif (weston_surface_is_desktop_surface(surface)) {'
b='get_shell_surface(struct weston_surface *surface)\n{\n\t/* A click may resolve to no main surface during surface teardown. */\n\tif (!surface) return NULL;\n\tif (weston_surface_is_desktop_surface(surface)) {'
assert s.count(a)==1;s=s.replace(a,b)
a='\tmain_surface = weston_surface_get_main_surface(focus_view->surface);\n\tif (!get_shell_surface(main_surface))'
b='\tmain_surface = weston_surface_get_main_surface(focus_view->surface);\n\tif (!main_surface) {\n\t\tweston_log("ZUNO_A22 ACTIVATION_WITHOUT_MAIN_SURFACE\\n");\n\t\treturn;\n\t}\n\tif (!get_shell_surface(main_surface))'
assert s.count(a)==1;s=s.replace(a,b);p.write_text(s)
