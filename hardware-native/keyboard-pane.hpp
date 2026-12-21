#pragma once
#include "keyboard-settings.hpp"
#include "skin.hpp"
#include "text-render.hpp"
#include "accessibility-sink.hpp"
#include <linux/input-event-codes.h>
#include <cstdio>
namespace zuno_input {
class KeyboardPane {
public:
 SettingsClient client;bool section{},changed{};int focus{};
 explicit KeyboardPane(bool enabled=false):client(enabled){}
 void open(){std::puts("ZUNO_INPUT_SETTINGS_OPEN source=ui");std::fflush(stdout);section=true;focus=int(client.selected);client.request();changed=true;}
 void pump(){client.pump();if(client.changed){client.changed=false;changed=true;if(client.open_keyboard){std::puts("ZUNO_INPUT_SETTINGS_OPEN source=menu");std::fflush(stdout);client.open_keyboard=false;section=true;focus=int(client.selected);}}}
 bool click(double x,double y,int width){if(x>=width-252&&x<width-48&&y>=174&&y<216){if(section)section=false;else open();changed=true;return true;}if(!section)return false;if(x>=48&&x<448&&y>=306&&y<486){focus=int((y-306)/30);client.request(focus);changed=true;}return true;}
 bool key(unsigned key,bool shift=false){if(!section){if(key==KEY_K){open();return true;}return false;}changed=true;if(key==KEY_ESC){section=false;return true;}if(key==KEY_UP||key==KEY_LEFT||(key==KEY_TAB&&shift))focus=(focus+6)%7;else if(key==KEY_DOWN||key==KEY_RIGHT||key==KEY_TAB)focus=(focus+1)%7;else if(key==KEY_HOME)focus=0;else if(key==KEY_END)focus=6;else if(key==KEY_ENTER||key==KEY_SPACE){if(focus<6)client.request(focus);else section=false;}else if(key==KEY_R)client.request();if(key==KEY_UP||key==KEY_LEFT||key==KEY_DOWN||key==KEY_RIGHT||key==KEY_TAB||key==KEY_HOME||key==KEY_END){std::printf("ZUNO_M152_SETTINGS_FOCUS index=%d\n",focus);std::fflush(stdout);}return key!=KEY_F10&&key!=KEY_M;}
 void draw(cairo_t*c,int width,int height,bool bright){const auto&p=zuno_skin::palette(bright);auto text=[&](double x,double y,int size,const std::string&s,bool muted=false){zuno_skin::source(c,muted?p.muted:p.text);zuno_text::draw(c,x,y,size,s);if(zuno::ax::capture)zuno::ax::capture->label(x,y,size,s);};
 zuno_skin::panel(c,width-252,174,204,42,p.button,p.border,8);if(section&&focus==6){zuno_skin::rounded(c,width-252,174,204,42,8);zuno_skin::source(c,p.accent);cairo_set_line_width(c,2);cairo_stroke(c);}text(width-236,201,15,section?"General settings":"Keyboard…  [K]");if(zuno::ax::capture)zuno::ax::capture->button(width-252,174,204,42,section?"General settings":"Keyboard settings");if(!section)return;
 text(48,282,16,"Input language");zuno_skin::panel(c,48,300,400,192,p.surface,p.border,9);
 for(int i=0;i<count;++i){int yy=306+i*30;if(client.available&&client.selected==unsigned(i))zuno_skin::panel(c,52,yy,392,29,p.selected,p.selected,4);if(client.available&&client.selected==unsigned(i))text(60,yy+21,14,"✓");text(84,yy+21,14,native_names[i]);text(246,yy+21,12,i==0?"English (US)":names[i],true);if(i==focus){zuno_skin::rounded(c,52,yy,392,29,4);zuno_skin::source(c,p.accent);cairo_set_line_width(c,1);cairo_stroke(c);}if(zuno::ax::capture){zuno::ax::capture->button(48,yy,400,30,names[i]);if(i==focus)zuno::ax::capture->focus(48,yy,400,30);}}
 text(48,522,12,"Menu bar: quick switching · Arrows: select · Enter: apply",true);text(48,height-48,12,client.status,true);if(zuno::ax::capture&&focus==6)zuno::ax::capture->focus(width-252,174,204,42);
 }
};
}
