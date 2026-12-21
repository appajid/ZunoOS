#pragma once
#include <xkbcommon/xkbcommon.h>
#include <xkbcommon/xkbcommon-names.h>
#include <cstddef>
#include <initializer_list>
#include <cstring>
namespace zuno_input {
// The development lock uses its existing Latin password. Decode that entry
// consistently as US, without changing the user's compositor-wide input layout.
class PasswordKeyboard {
 xkb_keymap*map_{};xkb_state*state_{};
public:
 ~PasswordKeyboard(){if(state_)xkb_state_unref(state_);if(map_)xkb_keymap_unref(map_);}
 bool text(xkb_context*context,xkb_state*source,unsigned key,char*out,size_t size){
  if(!state_&&context){xkb_rule_names n{"evdev","pc105","us","",""};map_=xkb_keymap_new_from_names(context,&n,XKB_KEYMAP_COMPILE_NO_FLAGS);if(map_)state_=xkb_state_new(map_);}
  if(!state_||!source){if(size)*out=0;return false;}
  xkb_mod_mask_t depressed=0,locked=0;
  for(auto*name:{XKB_MOD_NAME_SHIFT,XKB_MOD_NAME_CTRL,XKB_MOD_NAME_ALT,XKB_MOD_NAME_LOGO,XKB_MOD_NAME_CAPS,XKB_MOD_NAME_NUM}){auto index=xkb_keymap_mod_get_index(map_,name);if(index==XKB_MOD_INVALID||index>=32)continue;if(xkb_state_mod_name_is_active(source,name,XKB_STATE_MODS_EFFECTIVE)>0){if(std::strcmp(name,XKB_MOD_NAME_CAPS)==0||std::strcmp(name,XKB_MOD_NAME_NUM)==0)locked|=1u<<index;else depressed|=1u<<index;}}
  xkb_state_update_mask(state_,depressed,0,locked,0,0,0);xkb_state_key_get_utf8(state_,key+8,out,size);return true;
 }
};
}
