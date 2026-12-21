#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
#include <fcntl.h>
namespace fs=std::filesystem;
static int checks;
static void check(bool b,const char*s){if(!b)throw std::runtime_error(s);++checks;std::cout<<"M106_PASS "<<s<<'\n';}
static void key(Desktop&d,unsigned k,bool shift=false){d.key(k,"",false,shift);}
static int fds(){int n=0;for(int i=0;i<256;++i)if(fcntl(i,F_GETFD)>=0)++n;return n;}
int main(){char tmp[]="/tmp/zuno-m106-XXXXXX";char*root=mkdtemp(tmp);if(!root)return 2;fs::path p=root;int server=-1;
try{
 std::string socket=(p/"socket").string();Desktop d(root,socket.c_str());check(!d.keyboard_focus_visible(),"focus outline is initially hidden");d.click(450,220,1024,768);check(d.page==0&&!d.launch_settings,"wallpaper has no hidden app-card action");key(d,KEY_TAB);check(d.keyboard_focus_visible()&&d.keyboard_focus()==0,"first Tab focuses first Home control");key(d,KEY_TAB,true);check(d.keyboard_focus()==5,"Shift+Tab wraps to last Home control");key(d,KEY_TAB);check(d.keyboard_focus()==0,"Tab wraps forward");key(d,KEY_END);check(d.keyboard_focus()==5,"Home End selects Power");key(d,KEY_HOME);check(d.keyboard_focus()==0,"Home key selects first control");key(d,KEY_RIGHT);check(d.keyboard_focus()==1,"right arrow advances focus");key(d,KEY_LEFT);check(d.keyboard_focus()==0,"left arrow moves back");key(d,KEY_UP);check(d.keyboard_focus()==5,"up arrow wraps backward");key(d,KEY_DOWN);check(d.keyboard_focus()==0,"down arrow wraps forward");key(d,KEY_SPACE);check(d.page==1&&!d.launch_settings,"default Home activation opens Files");
 d.editor="UNSAVED draft";d.name="draft.txt";d.query="query";d.field=1;auto count=d.visible_count();key(d,KEY_F1);check(d.page==10&&d.field==-1,"F1 captures input from editor");
 d.key(KEY_S,"s",true);key(d,KEY_DELETE);d.key(KEY_Z,"z",true);d.key(0,"accidental text",false);key(d,KEY_F5);key(d,KEY_F6);check(d.page==10&&d.editor=="UNSAVED draft"&&d.name=="draft.txt"&&d.query=="query"&&d.visible_count()==count&&!d.theme,"guide blocks mutations and other desktop shortcuts");
 key(d,KEY_TAB);check(d.guide_sheet()==1,"guide Tab changes page");key(d,KEY_PAGEUP);check(d.guide_sheet()==0,"guide PageUp returns");d.click(280,628,1024,768);check(d.guide_sheet()==1,"guide pointer changes page");d.click(480,35,1024,768);check(d.page==10,"guide captures header clicks");key(d,KEY_ESC);check(d.page==1&&d.field==1&&d.editor=="UNSAVED draft"&&d.query=="query","guide Escape restores original editor and draft");key(d,KEY_F1);key(d,KEY_F1);check(d.page==1&&d.field==1,"F1 toggles guide back to editor");
 d.field=-1;key(d,KEY_ESC);key(d,KEY_F1);check(d.page==10,"Home F1 opens guide without a shortcut card");d.click(100,628,1024,768);check(d.page==0,"guide Close returns Home");key(d,KEY_HOME);key(d,KEY_RIGHT);key(d,KEY_ENTER);check(d.launch_settings&&d.page==0,"Home Settings activation requests existing native app");d.launch_settings=false;
 key(d,KEY_F5);check(d.page==9,"Home F5 opens Quick Settings without a shortcut card");key(d,KEY_TAB);check(d.keyboard_focus()==0,"Quick first Tab starts at first preset");key(d,KEY_TAB,true);check(d.keyboard_focus()==9,"Quick Shift+Tab wraps");key(d,KEY_ENTER);check(d.light,"Quick focused theme toggle acts");key(d,KEY_HOME);key(d,KEY_ENTER);check(d.fd()<0&&d.status=="Desktop controls unavailable","focused volume handles absent service");key(d,KEY_END);key(d,KEY_LEFT);key(d,KEY_SPACE);check(d.launch_settings,"Quick focused Settings launch");d.launch_settings=false;
 key(d,KEY_HOME);for(int i=0;i<7;++i)key(d,KEY_RIGHT);key(d,KEY_ENTER);check(d.page==7,"Quick focused Appearance opens");key(d,KEY_TAB,true);check(d.keyboard_focus()==4,"Appearance initial reverse Tab chooses last");key(d,KEY_HOME);key(d,KEY_ENTER);check(d.light,"Appearance focused Light applies");key(d,KEY_RIGHT);key(d,KEY_SPACE);check(!d.light,"Appearance focused Dark applies");key(d,KEY_RIGHT);key(d,KEY_ENTER);check(!d.theme,"Appearance focused Calm applies");key(d,KEY_RIGHT);key(d,KEY_ENTER);check(d.theme,"Appearance focused Purple applies");
 key(d,KEY_ESC);key(d,KEY_HOME);for(int i=0;i<5;++i)key(d,KEY_RIGHT);key(d,KEY_ENTER);check(d.page==5&&d.pending_power.empty(),"Home focused Power opens without pending action");key(d,KEY_HOME);key(d,KEY_ENTER);check(d.pending_power=="suspend"&&d.fd()<0,"power activation stages only");key(d,KEY_ENTER);check(d.pending_power=="suspend"&&d.fd()<0,"repeated Enter cannot confirm same focused action");key(d,KEY_F1);check(d.pending_power.empty(),"opening guide cancels unconfirmed power");key(d,KEY_ESC);key(d,KEY_END);key(d,KEY_ENTER);check(d.pending_power.empty()&&d.fd()<0,"focused Cancel sends nothing");
 // Real socket proves exact confirmation boundary and no implicit request.
 server=::socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);sockaddr_un sa{};sa.sun_family=AF_UNIX;std::strcpy(sa.sun_path,socket.c_str());check(server>=0&&bind(server,reinterpret_cast<sockaddr*>(&sa),sizeof sa)==0&&listen(server,4)==0,"isolated power mock ready");
 key(d,KEY_HOME);key(d,KEY_RIGHT);key(d,KEY_RIGHT);key(d,KEY_SPACE);check(d.pending_power=="poweroff"&&accept4(server,nullptr,nullptr,SOCK_CLOEXEC)<0,"shutdown choice does not contact service");key(d,KEY_ENTER);check(accept4(server,nullptr,nullptr,SOCK_CLOEXEC)<0,"repeat activation still sends no power request");key(d,KEY_TAB);check(d.keyboard_focus()==3,"Confirm must be separately focused");key(d,KEY_ENTER);int c=accept4(server,nullptr,nullptr,SOCK_CLOEXEC);char buf[128]{};auto len=c>=0?read(c,buf,sizeof buf):-1;check(len>0&&std::string(buf,size_t(len))=="POWER\tpoweroff\tCONFIRM\n"&&d.pending_power.empty(),"only explicit focused Confirm sends exact power request");send(c,"OK\ndone\n",8,MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();key(d,KEY_ENTER);check(accept4(server,nullptr,nullptr,SOCK_CLOEXEC)<0,"empty confirmation cannot repeat shutdown");close(server);server=-1;fs::remove(socket);
 key(d,KEY_HOME);key(d,KEY_ENTER);key(d,KEY_F7);check(d.pending_power.empty(),"Appearance entry cancels pending power");
 d.page=5;key(d,KEY_HOME);key(d,KEY_ENTER);key(d,KEY_F8);check(d.pending_power.empty()&&d.page==6,"Activity shortcut cancels staged power");
 d.page=5;key(d,KEY_HOME);key(d,KEY_ENTER);d.key(KEY_2,"",true);check(d.pending_power.empty()&&d.launch_settings,"System Settings shortcut cancels staged power");d.launch_settings=false;
 d.page=5;key(d,KEY_HOME);key(d,KEY_ENTER);d.click(160,16,1024,768);d.click(200,148,1024,768);check(d.pending_power.empty()&&d.page==6,"Activity menu cancels staged power");
 auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto cr=cairo_create(surface);
 for(bool light:{false,true}){d.light=light;for(int page:{0,5,7,9}){d.page=page;key(d,KEY_TAB);d.draw(cr,1024,768,logo);check(cairo_status(cr)==CAIRO_STATUS_SUCCESS,"focused panel renders in each palette");}key(d,KEY_F1);for(int sheet=0;sheet<2;++sheet){d.draw(cr,1024,768,logo);check(cairo_status(cr)==CAIRO_STATUS_SUCCESS,"guide page renders in each palette");key(d,KEY_TAB);}key(d,KEY_ESC);}
 cairo_destroy(cr);cairo_surface_destroy(surface);cairo_surface_destroy(logo);
 int before=fds();for(int i=0;i<100;++i){key(d,KEY_F1);key(d,KEY_F1);}check(fds()==before&&d.fd()<0&&d.timeout()==-1,"repeated guide navigation has no descriptors or timer");
 fs::remove_all(p);std::cout<<"M106_KEYBOARD_VERIFIED checks="<<checks<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<"M106_FAIL "<<e.what()<<'\n';if(server>=0)close(server);fs::remove_all(p);return 1;}}
