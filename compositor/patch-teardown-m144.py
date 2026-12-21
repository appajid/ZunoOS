"""Apply only to an independently copied, already lock-patched Weston14.0.2."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);p=root/'desktop-shell/shell.h';s=p.read_text();old='struct desktop_shell {\n';assert s.count(old)==1;s=s.replace(old,old+'\t/* No new close animations once teardown has started. */\n\tbool destroying;\n');p.write_text(s)
p=root/'desktop-shell/shell.c';s=p.read_text()
a='\t/* Force state to unlocked so we don\'t try to fade */';assert s.count(a)==1;s=s.replace(a,'\tshell->destroying = true;\n\n'+a)
a='\tif (weston_view_is_mapped(shsurf->view) &&\n\t    shsurf->shell->win_close_animation_type == ANIMATION_FADE) {';assert s.count(a)==1;s=s.replace(a,'\tif (!shsurf->shell->destroying &&\n\t    weston_view_is_mapped(shsurf->view) &&\n\t    shsurf->shell->win_close_animation_type == ANIMATION_FADE) {')
a='\tfree(shell->client);\n\tfree(shell);';assert s.count(a)==1;s=s.replace(a,'\tweston_log("ZUNO_M144 TEARDOWN_COMPLETE\\n");\n'+a);p.write_text(s)
