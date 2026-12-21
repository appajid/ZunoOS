#include "keyboard.cpp"
#include "compose.hpp"
#include <linux/input-event-codes.h>
#include <xkbcommon/xkbcommon-keysyms.h>
#include <cstdio>
#include <stdexcept>
static void check(bool b,const char*why){if(!b)throw std::runtime_error(why);}
int main(){auto*context=xkb_context_new(XKB_CONTEXT_NO_FLAGS);check(context,"context");weston_compositor compositor{};compositor.xkb_context=context;Input input;input.c=&compositor;
try{const char*expected[]={"k","क","క","க","ಕ","ക"};
for(int id=0;id<6;++id){auto*map=compile(&input,id);check(map,"actual module compile");auto*state=xkb_state_new(map);check(state,"state");auto alt=xkb_state_key_get_one_sym(state,KEY_RIGHTALT+8);check(id?alt!=XKB_KEY_Multi_key:alt==XKB_KEY_Multi_key,"English retains Compose; Indic layouts retain AltGr");char utf8[24]{};xkb_state_key_get_utf8(state,KEY_K+8,utf8,sizeof utf8);check(std::string(utf8)==expected[id],"six original base characters unchanged");
if(id==0){Compose compose(context);std::string value;check(compose.feed(alt,value)&&value.empty(),"right Alt starts Compose");check(compose.feed(XKB_KEY_apostrophe,value)&&value.empty(),"accent prefix waits");check(compose.feed(XKB_KEY_e,value)&&value=="é","Compose produces exact UTF8 accent");}
xkb_state_unref(state);xkb_keymap_unref(map);}
xkb_context_unref(context);std::puts("M151_INPUT_RULES_PASS actual module, English Compose, Indic AltGr, six base characters");return 0;
}catch(const std::exception&e){std::fprintf(stderr,"M151_INPUT_RULES_FAIL %s\n",e.what());xkb_context_unref(context);return 1;}}
