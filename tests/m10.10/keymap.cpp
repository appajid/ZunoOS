#include "compose.hpp"
#include <xkbcommon/xkbcommon-keysyms.h>
#include <linux/input-event-codes.h>
#include <cstdio>
int main(){auto*c=xkb_context_new(XKB_CONTEXT_NO_FLAGS);xkb_rule_names n{};n.layout="us";n.options="compose:ralt";auto*k=xkb_keymap_new_from_names(c,&n,XKB_KEYMAP_COMPILE_NO_FLAGS);if(!k)return 1;auto*s=xkb_state_new(k);int result=1;{Compose compose(c);std::string text;auto sym=xkb_state_key_get_one_sym(s,KEY_RIGHTALT+8);if(sym==XKB_KEY_Multi_key&&compose.feed(sym,text)&&text.empty()&&compose.feed(xkb_state_key_get_one_sym(s,KEY_APOSTROPHE+8),text)&&compose.feed(xkb_state_key_get_one_sym(s,KEY_E+8),text)&&text=="é"){result=0;puts("M110_KEYMAP_COMPOSE_VERIFIED RightAlt-apostrophe-e=UTF8-c3a9");}}xkb_state_unref(s);xkb_keymap_unref(k);xkb_context_unref(c);return result;}
