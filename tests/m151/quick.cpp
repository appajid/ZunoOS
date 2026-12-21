#include "desktop.hpp"
#include "quick.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <fcntl.h>
#include <cstring>
namespace fs=std::filesystem;
static int checks;
static void check(bool b,const char*s){if(!b)throw std::runtime_error(s);++checks;std::cout<<"M105_PASS "<<s<<'\n';}
static int fds(){int n=0;for(int i=0;i<256;++i)if(fcntl(i,F_GETFD)>=0)++n;return n;}
int main(){char tmp[]="/tmp/zuno-m105-XXXXXX";auto root=mkdtemp(tmp);if(!root)return 2;fs::path p=root;int server=-1;
try{
 std::string n,a;const std::string valid="7-Zip not installed\nNetwork\nlo UNKNOWN 127.0.0.1\nAudio\nUnavailable or inactive\nWindows\ninactive\n";
 check(zuno_quick::snapshot(valid,n,a)&&n=="lo UNKNOWN 127.0.0.1\n"&&a=="Unavailable or inactive\n","service sections parsed without claiming physical success");
 for(auto s:{std::string(),std::string("Network\nx\n"),std::string("Audio\nx\nNetwork\nx\nWindows\n"),std::string("xNetwork\nx\nAudio\nx\nWindows\n"),std::string("Network\nAudio\nx\nWindows\n"),std::string(16382,'x')})check(!zuno_quick::snapshot(s,n,a)&&n.empty()&&a.empty(),"malformed or oversized snapshot rejected and old text cleared");
 std::string path=(p/"socket").string();server=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un sa{};sa.sun_family=AF_UNIX;std::strcpy(sa.sun_path,path.c_str());check(server>=0&&bind(server,reinterpret_cast<sockaddr*>(&sa),sizeof sa)==0&&listen(server,4)==0,"isolated controls socket ready");
 Desktop d(root,path.c_str());d.page=1;d.editor="unsaved draft";d.name="draft.txt";d.query="keep";d.pending_power="poweroff";d.key(KEY_F5,"",false);
 check(d.page==9&&d.field==-1&&d.pending_power.empty()&&!d.quick_valid,"F5 opens Quick Settings and cancels power confirmation");
 auto receive=[&](){int c=accept4(server,nullptr,nullptr,SOCK_CLOEXEC);if(c<0)throw std::runtime_error("accept");char b[512]{};auto len=read(c,b,sizeof b);if(len<=0)throw std::runtime_error("request read");return std::pair<int,std::string>{c,std::string(b,size_t(len))};};
 auto finish=[&](int c,const std::string&reply){if(!reply.empty()&&send(c,reply.data(),reply.size(),MSG_NOSIGNAL)!=ssize_t(reply.size()))throw std::runtime_error("send");close(c);for(int i=0;i<30&&d.fd()>=0;++i)d.pump();};
 auto [c,request]=receive();check(request=="STATUS\n","opening makes one explicit status request");d.key(KEY_2,"",false);check(d.status=="An operation is still running","busy control is not queued or sent twice");finish(c,"OK\n"+valid);check(d.quick_valid&&d.quick_audio=="Unavailable or inactive\n","complete status enables explicit snapshot");check(d.fd()<0&&d.timeout()==-1,"completed status has no polling timer");
 check(d.editor=="unsaved draft"&&d.name=="draft.txt"&&d.query=="keep"&&d.folder_depth()==0,"Quick Settings preserves Files draft and location");
 for(int i=0;i<3;++i){d.key(KEY_1+i,"",false);auto pair=receive();check(pair.second=="VOLUME\t"+std::to_string((i+1)*25)+"\n","keyboard preset sends exact bounded volume request");check(!d.quick_valid&&d.quick_audio.empty(),"mutation invalidates stale snapshot");finish(pair.first,"OK\nrequested\n");check(!d.quick_valid&&d.status=="Operation completed","mutation response never treated as hardware status");}
 d.click(100,260,1024,768);auto mute=receive();check(mute.second=="MUTE\n","pointer mute sends toggle");finish(mute.first,"ERR\nNo audio hardware\n");check(!d.quick_valid&&d.status=="No audio hardware\n","audio failure visible without fabricated success");
 d.key(KEY_R,"",false);auto refresh=receive();check(refresh.second=="STATUS\n","keyboard refresh sends status");finish(refresh.first,"OK\nNetwork\ntruncated\n");check(!d.quick_valid&&d.status=="Status response incomplete","truncated status not accepted");
 d.key(KEY_R,"",false);auto broken=receive();finish(broken.first,"OK");check(!d.quick_valid,"malformed protocol is not success");
 d.key(KEY_R,"",false);auto large=receive();std::string huge="OK\n"+std::string(17000,'x');send(large.first,huge.data(),huge.size(),MSG_NOSIGNAL);for(int i=0;i<30&&d.fd()>=0;++i)d.pump();close(large.first);check(d.fd()<0&&!d.quick_valid&&d.status=="Oversized response rejected","oversized reply closes bounded connection");
 d.key(KEY_R,"",false);auto retry=receive();finish(retry.first,"OK\n"+valid);check(d.quick_valid,"refresh recovers after malformed and oversized replies");
 d.key(KEY_ESC,"",false);check(d.page==1&&d.editor=="unsaved draft"&&d.query=="keep","Escape returns to prior page without changing draft");
 close(server);server=-1;fs::remove(path);d.key(KEY_F5,"",false);check(d.page==9&&!d.quick_valid&&d.fd()<0&&d.status=="Desktop controls unavailable","missing service fails immediately without stale snapshot");
 d.key(KEY_F5,"",false);check(d.page==1,"F5 toggles back to previous page");d.click(160,16,1024,768);d.click(200,84,1024,768);check(d.page==9,"File menu enters Quick Settings");
 d.key(KEY_T,"",false);check(d.light,"quick theme toggle uses durable preference");{Desktop again(root,path.c_str());check(again.light,"quick theme persists reconstruction");}
 d.key(KEY_N,"",false);check(d.page==2,"network shortcut opens existing network page");d.key(KEY_F5,"",false);d.key(KEY_A,"",false);check(d.page==3,"audio shortcut opens existing audio page");d.key(KEY_F5,"",false);d.key(KEY_P,"",false);check(d.page==7,"appearance shortcut opens existing appearance");d.key(KEY_F5,"",false);d.key(KEY_S,"",false);check(d.launch_settings,"settings shortcut launches native application");
 auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto cr=cairo_create(surface);for(bool light:{false,true}){d.light=light;d.draw(cr,1024,768,logo);check(cairo_status(cr)==CAIRO_STATUS_SUCCESS,"Quick Settings renders in both palettes");}cairo_destroy(cr);cairo_surface_destroy(surface);cairo_surface_destroy(logo);
 int before=fds();for(int i=0;i<30;++i)d.key(KEY_R,"",false);check(fds()==before&&d.timeout()==-1,"unavailable refresh leaks no descriptors and leaves no timer");
 Desktop bad(root,std::string(200,'x').c_str());bad.key(KEY_F5,"",false);check(bad.fd()<0&&bad.status=="Desktop controls path invalid","oversized socket path refused before copying");
 fs::remove_all(p);std::cout<<"M105_QUICK_VERIFIED checks="<<checks<<'\n';return 0;
}catch(const std::exception&e){std::cerr<<"M105_FAIL "<<e.what()<<'\n';if(server>=0)close(server);fs::remove_all(p);return 1;}}
