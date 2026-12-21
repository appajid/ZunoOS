#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
static void ck(bool v,const char*s){if(!v)throw std::runtime_error(s);std::cout<<"M148_PASS "<<s<<'\n';}
static const std::string good="ZUNO_SYSTEM_V1\nbuild=M14.8\narch=aarch64\nkernel=7.3.4-zuno-m12\nversion=v1\nslot=A\ntotal_kib=1024\navailable_kib=512\nupdate=none\nupdate_source=-\n";
int main(){using zuno_system::Snapshot;using zuno_system::decode;Snapshot s;ck(decode(good,s)&&s.available==512&&s.slot=="A","canonical response decoded");
 for(auto b:{good+"extra\n",good.substr(0,good.size()-1),std::string(1025,'x'),std::string("ZUNO_SYSTEM_V2\n")}){ck(!decode(b,s)&&s.arch.empty(),"bad frame clears previous state");}
 for(auto pair:{std::pair{"slot=A","slot=C"},std::pair{"total_kib=1024","total_kib=0"},std::pair{"available_kib=512","available_kib=2048"},std::pair{"available_kib=512","available_kib=-1"},std::pair{"arch=aarch64","arch=arm32"},std::pair{"update=none","update=ready"},std::pair{"kernel=7.3.4-zuno-m12","kernel=bad/value"}}){auto b=good;b.replace(b.find(pair.first),std::strlen(pair.first),pair.second);ck(!decode(b,s),"invalid value refused");}
 char tmp[]="/tmp/m148-system-XXXXXX";auto root=mkdtemp(tmp);ck(root,"temporary personal directory");auto path=std::string(root)+"/socket";int server=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,path.c_str());ck(bind(server,(sockaddr*)&a,sizeof a)==0&&listen(server,4)==0,"isolated IPC server");
 {Desktop d(root,path.c_str());d.page=1;d.field=1;d.editor="unsaved";d.name="draft.txt";d.query="kept";d.pending_power="poweroff";d.key(KEY_F12,"",false);ck(d.page==12&&d.pending_power.empty(),"System cancels pending power");int c=accept(server,nullptr,nullptr);char b[32]{};auto n=read(c,b,sizeof b);ck(n==7&&std::string(b,n)=="SYSTEM\n","fixed snapshot request only");auto reply="OK\n"+good+"\n";send(c,reply.data(),reply.size(),MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();ck(d.fd()<0&&d.status=="System details refreshed","successful IPC reply accepted");{auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);for(bool light:{false,true}){d.light=light;auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto cr=cairo_create(surface);d.draw(cr,1024,768,logo);ck(cairo_status(cr)==CAIRO_STATUS_SUCCESS,"valid System snapshot renders both palettes");cairo_destroy(cr);cairo_surface_destroy(surface);}cairo_surface_destroy(logo);}d.key(KEY_ESC,"",false);ck(d.page==1&&d.field==1&&d.editor=="unsaved"&&d.name=="draft.txt"&&d.query=="kept","Back preserves draft and location");
 d.key(KEY_F12,"",false);c=accept(server,nullptr,nullptr);read(c,b,sizeof b);reply="OK\n"+good+"injected\n\n";send(c,reply.data(),reply.size(),MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();ck(d.status=="System details unavailable","malformed new response invalidates old snapshot");
 auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);for(bool light:{false,true}){d.light=light;auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto cr=cairo_create(surface);d.draw(cr,1024,768,logo);ck(cairo_status(cr)==CAIRO_STATUS_SUCCESS,"System renders both palettes");cairo_destroy(cr);cairo_surface_destroy(surface);}cairo_surface_destroy(logo);
 d.key(KEY_F12,"",false);ck(d.page==1&&d.field==1,"F12 toggles back");d.page=0;d.click(100,580,1024,768);ck(d.page==12,"Home pointer entry opens System");c=accept(server,nullptr,nullptr);read(c,b,sizeof b);send(c,"ERR\nUnavailable\n",16,MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();ck(d.status=="System details unavailable","server error is not a valid snapshot");
 }
 close(server);std::filesystem::remove_all(root);std::cout<<"M148_SYSTEM_TEST_PASS\n";
}
