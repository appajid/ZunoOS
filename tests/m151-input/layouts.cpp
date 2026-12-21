#include "auth-keyboard.hpp"
#include "input-layouts.hpp"
#include "text-render.hpp"
#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <stdexcept>
#include <cstring>
#include <cstdio>
#include <unistd.h>
static void check(bool ok,const char*why){if(!ok)throw std::runtime_error(why);}
int main(int argc,char**argv){if(argc!=2)return 64;auto*ctx=xkb_context_new(XKB_CONTEXT_NO_FLAGS);check(ctx,"context");auto*surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto*c=cairo_create(surface);
 const char*letters[]={"k","क","క","க","ಕ","ക"};for(int id=0;id<6;++id){xkb_rule_names names{"evdev","pc105",id?"in":"us",zuno_input::variants[id],""};auto*map=xkb_keymap_new_from_names(ctx,&names,XKB_KEYMAP_COMPILE_NO_FLAGS);check(map,"layout compilation");auto*state=xkb_state_new(map);char b[64]{};xkb_state_key_get_utf8(state,KEY_K+8,b,sizeof b);check(std::strcmp(b,letters[id])==0,"real Unicode key mapping");zuno_input::PasswordKeyboard password;check(password.text(ctx,state,KEY_K,b,sizeof b)&&std::strcmp(b,"k")==0,"US password independent of selected layout");auto shift=xkb_keymap_mod_get_index(map,XKB_MOD_NAME_SHIFT);xkb_state_update_mask(state,1u<<shift,0,0,0,0,0);check(password.text(ctx,state,KEY_M,b,sizeof b)&&std::strcmp(b,"M")==0,"password Shift translation");
  auto*l=zuno_text::layout(c,24,zuno_input::examples[id]);check(pango_layout_get_unknown_glyphs_count(l)==0,"no missing script glyphs");if(id){const PangoLogAttr*attrs;int n{};attrs=pango_layout_get_log_attrs_readonly(l,&n);int joined=0;for(int i=1;i<n-1;++i)if(!attrs[i].is_cursor_position)++joined;check(joined>0,"Indic cluster boundaries preserved");}g_object_unref(l);xkb_state_unref(state);xkb_keymap_unref(map);}
 char tmp[]="/tmp/zuno-input-ui-XXXXXX";check(mkdtemp(tmp),"personal fixture");auto*logo=cairo_image_surface_create_from_png("/usr/share/zunoos/branding/symbol.png");{Desktop d(tmp);d.editor="Draft stays safe";d.name="draft.txt";d.click(850,16,1024,768);check(d.page==2,"top-right network opens existing controls");d.click(888,16,1024,768);check(d.page==15,"Bluetooth honest unavailable page");d.key(KEY_ESC,"",false);check(d.page==0,"Bluetooth back");d.click(925,16,1024,768);check(d.language_menu_visible()&&d.page==0&&d.editor=="Draft stays safe"&&d.name=="draft.txt","compact language menu preserves draft");for(bool bright:{false,true}){d.light=bright;d.draw(c,1024,768,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"Indic gallery rendering");std::string path=std::string(argv[1])+"/input-languages-"+(bright?"light":"dark")+".png";check(cairo_surface_write_to_png(surface,path.c_str())==CAIRO_STATUS_SUCCESS,"screenshot");}d.key(KEY_ESC,"",false);check(d.page==0,"language picker back");}
 std::filesystem::remove_all(tmp);cairo_surface_destroy(logo);cairo_destroy(c);cairo_surface_destroy(surface);xkb_context_unref(ctx);std::puts("INPUT_LAYOUT_SHAPING_US_LOCK_PASS all six layouts, no missing glyphs, clusters, status controls");return 0;}
