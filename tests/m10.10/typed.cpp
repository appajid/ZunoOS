#include "desktop.hpp"
#include "compose.hpp"
#include <linux/input-event-codes.h>
#include <xkbcommon/xkbcommon-keysyms.h>
#include <filesystem>
#include <fstream>
#include <cstdio>
#include <cstdlib>
#include <unistd.h>
int main(){char p[]="/tmp/zuno-typed-XXXXXX";if(!mkdtemp(p))return 2;int n=0;auto check=[&](bool ok){if(!ok)exit(1);++n;};{
 Desktop d(p);d.key(KEY_1,"",true);d.key(KEY_N,"",true);d.name="compose.txt";d.key(KEY_TAB,"",false);auto*c=xkb_context_new(XKB_CONTEXT_NO_FLAGS);{Compose compose(c);std::string t;compose.feed(XKB_KEY_Multi_key,t);compose.feed(XKB_KEY_apostrophe,t);check(compose.feed(XKB_KEY_e,t)&&t=="é");d.key(KEY_E,t,false);check(d.editor=="é");d.key(KEY_BACKSPACE,"",false);check(d.editor.empty());d.key(KEY_E,t,false);d.key(KEY_S,"",true);std::ifstream f(std::string(p)+"/compose.txt",std::ios::binary);std::string b{std::istreambuf_iterator<char>(f),{}};check(b=="é");d.key(KEY_TAB,"",false);d.key(KEY_ENTER,"",false);check(d.editor=="é");d.key(KEY_N,"",true);d.name="bytes.txt";d.key(KEY_TAB,"",false);d.key(0,"世界",false);check(d.editor=="世界");d.key(KEY_BACKSPACE,"",false);check(d.editor=="世");d.editor.clear();for(int i=0;i<32;++i){d.key(0,std::string(1,char(i)),false);check(d.editor.empty());}d.key(KEY_DELETE,std::string(1,char(127)),false);check(d.editor.empty());d.key(0,std::string(1,char(255)),false);check(d.editor.empty());d.key(0,"a\tb",false);check(d.editor.empty());d.editor=std::string(8191,'x');d.key(KEY_E,t,false);check(d.editor.size()==8191);d.editor=std::string(8190,'x');d.key(KEY_E,t,false);check(d.editor.size()==8192);}xkb_context_unref(c);
 }std::filesystem::remove_all(p);printf("M110_TYPED_UTF8_VERIFIED checks=%d\n",n);}
