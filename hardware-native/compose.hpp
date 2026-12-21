#pragma once
#include <xkbcommon/xkbcommon-compose.h>
#include <string>
class Compose {
 xkb_compose_table* table_{};xkb_compose_state* state_{};
public:
 explicit Compose(xkb_context*c){table_=xkb_compose_table_new_from_locale(c,"C.UTF-8",XKB_COMPOSE_COMPILE_NO_FLAGS);if(table_)state_=xkb_compose_state_new(table_,XKB_COMPOSE_STATE_NO_FLAGS);}
 ~Compose(){if(state_)xkb_compose_state_unref(state_);if(table_)xkb_compose_table_unref(table_);}
 void reset(){if(state_)xkb_compose_state_reset(state_);}
 bool feed(xkb_keysym_t symbol,std::string&text){if(!state_)return false;xkb_compose_state_feed(state_,symbol);auto s=xkb_compose_state_get_status(state_);if(s==XKB_COMPOSE_COMPOSING){text.clear();return true;}if(s==XKB_COMPOSE_COMPOSED){char b[64]{};int n=xkb_compose_state_get_utf8(state_,b,sizeof b);text=n>0&&n<int(sizeof b)?b:"";reset();return true;}if(s==XKB_COMPOSE_CANCELLED){text.clear();reset();return true;}return false;}
};
