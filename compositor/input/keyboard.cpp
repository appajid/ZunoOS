#define _GNU_SOURCE 1
extern "C" {
#include <libweston/libweston.h>
// Weston 14.0.2 exports this function from libweston/input.c. Its ABI is
// independently captured and verified for both pinned target architectures.
void weston_seat_update_keymap(struct weston_seat*,struct xkb_keymap*);
}
#include "input-layouts.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <cstdio>
#include <cstddef>
#include <vector>
#include <algorithm>
struct Input;
struct Listener {wl_listener link{};Input* owner{};};
struct SeatWatch {wl_listener caps{},destroy{};Input*owner{};weston_seat*seat{};};
struct Peer {Input*owner{};int fd{-1};wl_event_source*read{},*timer{};};
struct Input {weston_compositor*c{};wl_event_loop*loop{};int fd{-1},personal{-1},selected{};unsigned serial{};xkb_keymap*map{};wl_event_source*source{};Listener destroy{},seat{};std::vector<Peer*>peers;std::vector<SeatWatch*>seats;};
static void close_peer(Peer*p){auto&v=p->owner->peers;v.erase(std::remove(v.begin(),v.end(),p),v.end());if(p->read)wl_event_source_remove(p->read);if(p->timer)wl_event_source_remove(p->timer);if(p->fd>=0)close(p->fd);delete p;}
static xkb_keymap* compile(Input*s,int id){if(id<0||id>=zuno_input::count)return nullptr;xkb_rule_names n{"evdev","pc105",id?"in":"us",zuno_input::variants[id],id?"":"compose:ralt"};return xkb_keymap_new_from_names(s->c->xkb_context,&n,XKB_KEYMAP_COMPILE_NO_FLAGS);}
static void apply(Input*s,xkb_keymap*map){for(auto*w:s->seats)if(weston_seat_get_keyboard(w->seat))weston_seat_update_keymap(w->seat,map);if(s->map)xkb_keymap_unref(s->map);s->map=map;}
static int save(Input*s,int id){struct stat st{};if(fstatat(s->personal,".keyboard-layout",&st,AT_SYMLINK_NOFOLLOW)==0){if(!S_ISREG(st.st_mode))return false;}else if(errno!=ENOENT)return false;char tmp[80];std::snprintf(tmp,sizeof tmp,".zuno-keyboard-%ld-%u",long(getpid()),++s->serial);int f=openat(s->personal,tmp,O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC|O_WRONLY,0600);if(f<0)return false;char value=char('0'+id);bool ok=write(f,&value,1)==1&&fsync(f)==0;if(close(f))ok=false;if(ok)ok=renameat(s->personal,tmp,s->personal,".keyboard-layout")==0;if(!ok){unlinkat(s->personal,tmp,0);return false;}return fsync(s->personal)==0?1:2;}
static int read_peer(int,uint32_t mask,void*data){auto*p=static_cast<Peer*>(data);auto*s=p->owner;bool uncertain=false;char b[16]{};ssize_t n=recv(p->fd,b,sizeof b,MSG_DONTWAIT|MSG_TRUNC);if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK)&&!(mask&(WL_EVENT_HANGUP|WL_EVENT_ERROR)))return 0;bool ok=n==1&&b[0]=='G';
 if(n==2&&b[0]=='S'&&b[1]>='0'&&b[1]<'0'+zuno_input::count){int id=b[1]-'0';auto*map=compile(s,id);if(map){int saved=save(s,id);if(saved){uncertain=saved==2;s->selected=id;apply(s,map);ok=true;weston_log("ZUNO_INPUT_SELECTED id=%d saved=1\n",id);}else xkb_keymap_unref(map);}}
 char reply[16];int len=ok?std::snprintf(reply,sizeof reply,uncertain?"WARN\t%d\n":"OK\t%d\n",s->selected):std::snprintf(reply,sizeof reply,"ERR\n");send(p->fd,reply,size_t(len),MSG_NOSIGNAL|MSG_DONTWAIT);close_peer(p);return 0;}
static int expire(void*data){close_peer(static_cast<Peer*>(data));return 0;}
static int accept_peer(int fd,uint32_t,void*data){auto*s=static_cast<Input*>(data);for(int i=0;i<16;++i){int f=accept4(fd,nullptr,nullptr,SOCK_CLOEXEC|SOCK_NONBLOCK);if(f<0)break;ucred cred{};socklen_t len=sizeof cred;if(getsockopt(f,SOL_SOCKET,SO_PEERCRED,&cred,&len)||len!=sizeof cred||cred.uid!=geteuid()||s->peers.size()>=16){close(f);continue;}auto*p=new Peer{s,f,nullptr,nullptr};s->peers.push_back(p);p->read=wl_event_loop_add_fd(s->loop,f,WL_EVENT_READABLE,read_peer,p);p->timer=wl_event_loop_add_timer(s->loop,expire,p);if(!p->read||!p->timer){close_peer(p);continue;}wl_event_source_timer_update(p->timer,2000);}return 0;}
static void caps(wl_listener*l,void*){auto*w=reinterpret_cast<SeatWatch*>(l);if(w->owner->map&&weston_seat_get_keyboard(w->seat))weston_seat_update_keymap(w->seat,w->owner->map);}
static void seat_destroy(wl_listener*l,void*){auto*w=reinterpret_cast<SeatWatch*>(reinterpret_cast<char*>(l)-offsetof(SeatWatch,destroy));auto&v=w->owner->seats;v.erase(std::remove(v.begin(),v.end(),w),v.end());wl_list_remove(&w->caps.link);wl_list_remove(&w->destroy.link);delete w;}
static void watch(Input*s,weston_seat*seat){if(s->seats.size()>=16)return;auto*w=new SeatWatch;w->owner=s;w->seat=seat;w->caps.notify=caps;w->destroy.notify=seat_destroy;wl_signal_add(&seat->updated_caps_signal,&w->caps);wl_signal_add(&seat->destroy_signal,&w->destroy);s->seats.push_back(w);caps(&w->caps,nullptr);}
static void created(wl_listener*l,void*seat){watch(reinterpret_cast<Listener*>(l)->owner,static_cast<weston_seat*>(seat));}
static void destroy(wl_listener*l,void*){auto*s=reinterpret_cast<Listener*>(l)->owner;while(!s->peers.empty())close_peer(s->peers.back());while(!s->seats.empty())seat_destroy(&s->seats.back()->destroy,nullptr);wl_list_remove(&s->seat.link.link);wl_list_remove(&s->destroy.link.link);if(s->source)wl_event_source_remove(s->source);if(s->fd>=0){close(s->fd);unlink("/run/zuno/keyboard.sock");}if(s->personal>=0)close(s->personal);if(s->map)xkb_keymap_unref(s->map);delete s;weston_log("ZUNO_INPUT_STOPPED\n");}
static bool clear_stale(const char*path){struct stat before{},after{};if(lstat(path,&before))return errno==ENOENT;if(!S_ISSOCK(before.st_mode)||before.st_uid!=geteuid()||(before.st_mode&0777)!=0600||before.st_nlink!=1)return false;int f=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0);if(f<0)return false;sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,path);int r=connect(f,reinterpret_cast<sockaddr*>(&a),sizeof a),error=errno;close(f);return r<0&&error==ECONNREFUSED&&lstat(path,&after)==0&&before.st_dev==after.st_dev&&before.st_ino==after.st_ino&&unlink(path)==0;}
extern "C" __attribute__((visibility("default"))) int wet_module_init(weston_compositor*c,int*,char**){
 if(geteuid()!=996){return -1;}auto*s=new Input;s->c=c;s->loop=wl_display_get_event_loop(c->wl_display);s->personal=open("/var/lib/zuno-user",O_DIRECTORY|O_RDONLY|O_NOFOLLOW|O_CLOEXEC);struct stat st{};
 if(s->personal<0||fstat(s->personal,&st)||st.st_uid!=geteuid()||(st.st_mode&0777)!=0700){if(s->personal>=0)close(s->personal);delete s;weston_log("ZUNO_INPUT_UNAVAILABLE personal-storage\n");return 0;}
 int pref=openat(s->personal,".keyboard-layout",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(pref>=0){char b[2]{};if(fstat(pref,&st)==0&&S_ISREG(st.st_mode)&&st.st_uid==geteuid()&&st.st_nlink==1&&(st.st_mode&0777)==0600&&st.st_size==1&&read(pref,b,2)==1&&b[0]>='0'&&b[0]<'0'+zuno_input::count)s->selected=b[0]-'0';close(pref);}
 s->map=compile(s,s->selected);if(!s->map){close(s->personal);delete s;return -1;}
 // RuntimeDirectory is private and owned by the compositor user. Never replace
 // a leftover endpoint or follow a pathname supplied by a client.
 sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,"/run/zuno/keyboard.sock");s->fd=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
 bool bound=false;if(s->fd>=0&&clear_stale(a.sun_path))bound=bind(s->fd,reinterpret_cast<sockaddr*>(&a),sizeof a)==0;
 if(!bound||chmod(a.sun_path,0600)||listen(s->fd,16)){if(bound)unlink(a.sun_path);if(s->fd>=0)close(s->fd);xkb_keymap_unref(s->map);close(s->personal);delete s;return -1;}
 s->source=wl_event_loop_add_fd(s->loop,s->fd,WL_EVENT_READABLE,accept_peer,s);if(!s->source){close(s->fd);unlink(a.sun_path);xkb_keymap_unref(s->map);close(s->personal);delete s;return -1;}
 s->destroy.owner=s;s->destroy.link.notify=destroy;wl_signal_add(&c->destroy_signal,&s->destroy.link);s->seat.owner=s;s->seat.link.notify=created;wl_signal_add(&c->seat_created_signal,&s->seat.link);weston_seat*seat;wl_list_for_each(seat,&c->seat_list,link)watch(s,seat);
 weston_log("ZUNO_INPUT_READY selected=%d layouts=6\n",s->selected);return 0;
}
