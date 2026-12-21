#include "compose.hpp"
#include <xkbcommon/xkbcommon-keysyms.h>
#include <cstdio>
#include <cstdlib>
int main(){auto*c=xkb_context_new(XKB_CONTEXT_NO_FLAGS);int n=0;{Compose s(c);auto check=[&](bool b){if(!b)exit(1);++n;};std::string t="a";check(!s.feed(XKB_KEY_a,t)&&t=="a");check(s.feed(XKB_KEY_Multi_key,t)&&t.empty());check(s.feed(XKB_KEY_apostrophe,t)&&t.empty());check(s.feed(XKB_KEY_e,t)&&t=="é");check(s.feed(XKB_KEY_dead_acute,t)&&t.empty());check(s.feed(XKB_KEY_a,t)&&t=="á");s.feed(XKB_KEY_Multi_key,t);s.reset();t="b";check(!s.feed(XKB_KEY_b,t)&&t=="b");}xkb_context_unref(c);printf("M110_COMPOSE_VERIFIED checks=%d\n",n);}
