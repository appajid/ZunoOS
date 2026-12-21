#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
static int checks;
static void check(bool b){if(!b)throw std::runtime_error("Windows panel assertion");++checks;}
int main(){char tmp[]="/tmp/zuno-m11-panel-XXXXXX";auto root=mkdtemp(tmp);if(!root)return 2;int server=-1;
try{std::string path=std::string(root)+"/socket";server=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);sockaddr_un sa{};sa.sun_family=AF_UNIX;std::strcpy(sa.sun_path,path.c_str());check(server>=0&&bind(server,reinterpret_cast<sockaddr*>(&sa),sizeof sa)==0&&listen(server,4)==0);
auto request=[&](Desktop&d,const std::string&expected){int c=accept4(server,nullptr,nullptr,SOCK_CLOEXEC);check(c>=0);char b[128]{};auto n=read(c,b,sizeof b);check(n>0&&std::string(b,size_t(n))==expected+"\n");send(c,"OK\ndone\n",8,MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();check(d.fd()<0);};
#if defined(__x86_64__)
const int legacy=4;
#else
const int legacy=0;
#endif
const char*verbs[]={"prepare","launch","stop","remove"};
for(int i=0;i<4;++i){Desktop d(root,path.c_str());d.page=4;d.key(KEY_HOME,"",false);for(int j=0;j<legacy+i;++j)d.key(KEY_RIGHT,"",false);check(d.keyboard_focus()==legacy+i);d.key(KEY_ENTER,"",false);request(d,std::string("NOTEPAD\t")+verbs[i]);}
for(int i=0;i<4;++i){Desktop d(root,path.c_str());d.page=4;d.click(50+145*i,330,1024,768);request(d,std::string("NOTEPAD\t")+verbs[i]);}
{Desktop d(root,path.c_str());d.page=4;d.key(KEY_END,"",false);check(d.keyboard_focus()==legacy+4);d.key(KEY_SPACE,"",false);request(d,"STATUS");d.click(180,330,1024,768);check(accept4(server,nullptr,nullptr,SOCK_CLOEXEC)<0);}
auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);auto cr=cairo_create(surface);for(bool light:{false,true}){Desktop d(root,path.c_str());d.page=4;d.light=light;d.key(KEY_END,"",false);d.draw(cr,1024,768,logo);check(cairo_status(cr)==CAIRO_STATUS_SUCCESS);}cairo_destroy(cr);cairo_surface_destroy(surface);cairo_surface_destroy(logo);close(server);std::filesystem::remove_all(root);std::cout<<"M11_WINDOWS_PANEL_VERIFIED checks="<<checks<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';if(server>=0)close(server);std::filesystem::remove_all(root);return 1;}}
