"""Apply only to an independently copied, already lock-patched Weston14.0.2."""
from pathlib import Path
import sys
root=Path(sys.argv[1]);p=root/'desktop-shell/shell.h';s=p.read_text();old='struct desktop_shell {\n';assert s.count(old)==1;s=s.replace(old,old+'\t/* No new close animations once teardown has started. */\n\tbool destroying;\n');p.write_text(s)
p=root/'desktop-shell/shell.c';s=p.read_text()
a='\t/* Force state to unlocked so we don\'t try to fade */';assert s.count(a)==1;s=s.replace(a,'\tshell->destroying = true;\n\n'+a)
a='\tif (weston_view_is_mapped(shsurf->view) &&\n\t    shsurf->shell->win_close_animation_type == ANIMATION_FADE) {';assert s.count(a)==1;s=s.replace(a,'\tif (!shsurf->shell->destroying &&\n\t    weston_view_is_mapped(shsurf->view) &&\n\t    shsurf->shell->win_close_animation_type == ANIMATION_FADE) {')
a='\tfree(shell->client);\n\tfree(shell);';assert s.count(a)==1;s=s.replace(a,'\tweston_log("ZUNO_M144 TEARDOWN_COMPLETE\\n");\n'+a);p.write_text(s)

p=root/'desktop-shell/shell.c';s=p.read_text()
def replace_once(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
replace_once('\tstruct weston_view *wview_anim_fade;', '\tstruct weston_view *wview_anim_fade;\n\tstruct wl_event_source *fade_out_idle;')
replace_once('\tstruct shell_surface *shsurf_child, *tmp;\n\n\tif (shsurf->fullscreen.black_view)', '\tstruct shell_surface *shsurf_child, *tmp;\n\n\t/* Own both the close-fade view and its deferred completion. */\n\tif (shsurf->fade_out_idle) {\n\t\twl_event_source_remove(shsurf->fade_out_idle);\n\t\tshsurf->fade_out_idle = NULL;\n\t}\n\tif (shsurf->wview_anim_fade) {\n\t\tstruct weston_view *fade_view = shsurf->wview_anim_fade;\n\t\tshsurf->wview_anim_fade = NULL;\n\t\tweston_view_destroy(fade_view);\n\t}\n\n\tif (shsurf->fullscreen.black_view)')
replace_once('\tstruct shell_surface *shsurf = data;\n\n\tdesktop_shell_destroy_surface(shsurf);', '\tstruct shell_surface *shsurf = data;\n\n\tshsurf->fade_out_idle = NULL;\n\tdesktop_shell_destroy_surface(shsurf);')
replace_once('\tloop = wl_display_get_event_loop(shsurf->shell->compositor->wl_display);\n\n\tif (weston_view_is_mapped(shsurf->wview_anim_fade))', '\tif (shsurf->shell->destroying || !shsurf->wview_anim_fade)\n\t\treturn;\n\n\tloop = wl_display_get_event_loop(shsurf->shell->compositor->wl_display);\n\n\tif (weston_view_is_mapped(shsurf->wview_anim_fade))')
replace_once('\t\twl_event_loop_add_idle(loop, fade_out_done_idle_cb, shsurf);', '\t\tshsurf->fade_out_idle = wl_event_loop_add_idle(loop, fade_out_done_idle_cb, shsurf);')
replace_once('\tweston_desktop_destroy(shell->desktop);\n\n\tworkspace_destroy', '\t/* Removed desktop surfaces can still own a pending close-fade view.\n\t * Restart the search after each destruction: callbacks may unlink views. */\n\tunsigned pending_fades = 0;\n\tfor (;;) {\n\t\tstruct shell_surface *item, *pending = NULL;\n\t\twl_list_for_each(item, &shell->shsurf_list, link) {\n\t\t\tif (!item->desktop_surface) { pending = item; break; }\n\t\t}\n\t\tif (!pending) break;\n\t\tdesktop_shell_destroy_surface(pending);\n\t\tpending_fades++;\n\t}\n\tweston_log("ZUNO_M144 PENDING_FADES_REAPED count=%u\\n", pending_fades);\n\n\tweston_desktop_destroy(shell->desktop);\n\n\tworkspace_destroy')
p.write_text(s)

p=root/'desktop-shell/shell.c';s=p.read_text();a='\t\t\tweston_fade_run(shsurf->wview_anim_fade, 1.0, 0.0,';assert s.count(a)==1;s=s.replace(a,'\t\t\tweston_log("ZUNO_M144 CLOSE_FADE_STARTED\\n");\n'+a);p.write_text(s)
