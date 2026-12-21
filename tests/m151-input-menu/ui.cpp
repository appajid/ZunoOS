#include "desktop.hpp"
#include "keyboard-pane.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <stdexcept>
#include <cstdio>
#include <unistd.h>
static void check(bool b,const char*s){if(!b)throw std::runtime_error(s);}
int main(int argc,char**argv){if(argc!=2)return 64;char tmp[]="/tmp/zuno-input-menu-XXXXXX";check(mkdtemp(tmp),"temp");auto*logo=cairo_image_surface_create_from_png("/usr/share/zunoos/branding/symbol.png");
 {Desktop d(tmp);d.page=1;d.field=1;d.name="draft.txt";d.editor="Unsaved हिन्दी తెలుగు";d.query="draft";auto count=d.visible_count();
 d.click(925,16,1024,768);check(d.language_menu_visible()&&d.page==1&&d.field==1,"menu overlays current editor");d.key(KEY_ESC,"",false);check(!d.language_menu_visible()&&d.page==1&&d.field==1&&d.editor=="Unsaved हिन्दी తెలుగు","escape preserves editing focus and draft");
 d.click(925,16,1024,768);check(d.language_menu_visible(),"keyboard icon opens menu");d.click(925,16,1024,768);check(!d.language_menu_visible(),"keyboard icon closes menu");
 d.click(925,16,1024,768);d.click(900,90,1024,768);check(!d.language_menu_visible()&&d.page==1&&d.field==1&&d.name=="draft.txt"&&d.query=="draft"&&d.visible_count()==count,"selection preserves app and state");
 d.click(925,16,1024,768);d.click(100,320,1024,768);check(!d.language_menu_visible()&&d.editor=="Unsaved हिन्दी తెలుగు","outside click consumed without editor mutation");
 d.click(925,16,1024,768);d.key(KEY_END,"",false);d.key(KEY_ENTER,"",false);check(d.launch_settings&&d.launch_keyboard_settings&&d.page==1&&d.field==1,"Keyboard Settings opens existing Settings without replacing desktop page");d.launch_settings=false;d.launch_keyboard_settings=false;
 for(bool bright:{false,true}){d.light=bright;d.page=0;d.click(925,16,1024,768);auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto*c=cairo_create(s);d.draw(c,1024,768,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"popup renders");std::string p=std::string(argv[1])+"/compact-menu-"+(bright?"light":"dark")+".png";check(cairo_surface_write_to_png(s,p.c_str())==CAIRO_STATUS_SUCCESS,"preview");d.close_menu();cairo_destroy(c);cairo_surface_destroy(s);}}
 for(bool bright:{false,true})for(int h:{600,680}){zuno_input::KeyboardPane pane;pane.open();check(pane.section,"settings keyboard section");auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,800,h);auto*c=cairo_create(s);zuno_skin::source(c,zuno_skin::palette(bright).background);cairo_paint(c);pane.draw(c,800,h,bright);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"compact Settings list renders at minimum height");std::string p=std::string(argv[1])+"/settings-list-"+std::to_string(h)+(bright?"-light":"-dark")+".png";cairo_surface_write_to_png(s,p.c_str());pane.key(KEY_ESC);check(!pane.section,"Escape returns General");cairo_destroy(c);cairo_surface_destroy(s);}
 cairo_surface_destroy(logo);std::filesystem::remove_all(tmp);std::puts("COMPACT_INPUT_UI_PASS overlay/draft/focus/mouse/keyboard/Settings/minimum-height/light-dark");}
