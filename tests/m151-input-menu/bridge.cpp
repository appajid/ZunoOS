#include "desktop.hpp"
#include "notifications.hpp"
#include "keyboard-settings.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <unistd.h>
#include <poll.h>
#include <thread>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include <fcntl.h>
using Clock=std::chrono::steady_clock;
static void check(bool b,const char*s){if(!b)throw std::runtime_error(s);}
static DBusMessage*call(DBusConnection*c,const char*member,const char*sig="",unsigned id=0,const char*interface=zuno_input::bus_name,const char*path=zuno_input::bus_path,const char*destination=zuno_input::bus_name){auto*m=dbus_message_new_method_call(destination,path,interface,member);if(!strcmp(sig,"u")){dbus_uint32_t v=id;dbus_message_append_args(m,DBUS_TYPE_UINT32,&v,DBUS_TYPE_INVALID);}else if(!strcmp(sig,"s")||!strcmp(sig,"big")){std::string body=!strcmp(sig,"big")?std::string(8192,'x'):"invalid";const char*v=body.c_str();dbus_message_append_args(m,DBUS_TYPE_STRING,&v,DBUS_TYPE_INVALID);}DBusError e;dbus_error_init(&e);auto*r=dbus_connection_send_with_reply_and_block(c,m,3000,&e);dbus_message_unref(m);if(!r&&dbus_error_is_set(&e)){r=dbus_message_new(DBUS_MESSAGE_TYPE_ERROR);dbus_message_set_error_name(r,e.name);}dbus_error_free(&e);return r;}
static void error(DBusMessage*r,const char*name){check(r&&dbus_message_get_type(r)==DBUS_MESSAGE_TYPE_ERROR&&dbus_message_get_error_name(r)&&strcmp(dbus_message_get_error_name(r),name)==0,"expected refusal");dbus_message_unref(r);}
int main(int argc,char**argv){check(argc==2,"mode");std::string mode=argv[1];if(mode=="server"){
 int listener=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno/keyboard.sock");check(bind(listener,reinterpret_cast<sockaddr*>(&a),sizeof a)==0&&chmod(a.sun_path,0600)==0&&listen(listener,8)==0,"fake backend socket");Desktop d("/var/lib/zuno-user");Notifications n;n.connect();n.open_keyboard_on_next_get=true;bool locked=false,run=true;int selected=0;
 struct P{int fd;bool ready;Clock::time_point due;};std::vector<P>peers;
 fcntl(STDIN_FILENO,F_SETFL,O_NONBLOCK);
 while(run){n.pump();d.pump();n.service_keyboard(d,locked);char op{};if(read(STDIN_FILENO,&op,1)==1){if(op=='L')locked=true;else if(op=='U')locked=false;else if(op=='Q')run=false;}for(;;){int f=accept4(listener,nullptr,nullptr,SOCK_CLOEXEC|SOCK_NONBLOCK);if(f<0)break;peers.push_back({f,false,{}});}for(size_t i=0;i<peers.size();){auto&p=peers[i];if(!p.ready){char b[8]{};auto len=recv(p.fd,b,sizeof b,MSG_DONTWAIT);if(len>0){check((len==1&&b[0]=='G')||(len==2&&b[0]=='S'&&b[1]>='0'&&b[1]<='5'),"bridge emitted only bounded backend command");if(len==2)selected=b[1]-'0';p.ready=true;p.due=Clock::now()+std::chrono::milliseconds(100);}}
 if(p.ready&&Clock::now()>=p.due){char b[16];int len=snprintf(b,sizeof b,"OK\t%d\n",selected);send(p.fd,b,len,MSG_NOSIGNAL);close(p.fd);peers.erase(peers.begin()+i);}else ++i;}poll(nullptr,0,5);}
 for(auto&p:peers){close(p.fd);}close(listener);unlink(a.sun_path);return 0;}
 auto*c=dbus_bus_get_private(DBUS_BUS_SESSION,nullptr);check(c,"bus connection");dbus_connection_set_exit_on_disconnect(c,false);
 if(mode=="deny"){error(call(c,"Get"),DBUS_ERROR_ACCESS_DENIED);}
 else if(mode=="locked"){error(call(c,"Get"),DBUS_ERROR_ACCESS_DENIED);}
 else if(mode=="get"){auto*r=call(c,"Get");check(r&&dbus_message_has_signature(r,"ubb"),"Get reply");dbus_message_unref(r);}
 else if(mode=="probe"){
  zuno_input::SettingsClient client(true);auto request=[&](int id){client.changed=false;check(client.request(id),"client sends");auto until=Clock::now()+std::chrono::seconds(8);while(!client.changed){client.pump();check(Clock::now()<until,"client timeout");poll(nullptr,0,5);}check(client.available&&client.durable,"typed successful reply");};request(-1);check(client.selected==0&&client.open_keyboard,"opens Keyboard Settings through first Get");client.open_keyboard=false;request(-1);check(!client.open_keyboard,"open flag consumed once");
  for(int i=0;i<6;++i){std::this_thread::sleep_for(std::chrono::milliseconds(300));request(i);check(client.selected==unsigned(i),"Select exact id");}
  error(call(c,"Select","u",6),DBUS_ERROR_INVALID_ARGS);error(call(c,"Select","s"),DBUS_ERROR_INVALID_ARGS);error(call(c,"Get","big"),DBUS_ERROR_INVALID_ARGS);{auto*healthy=call(c,"Get");check(healthy&&dbus_message_has_signature(healthy,"ubb"),"server survives oversized invalid argument");dbus_message_unref(healthy);}error(call(c,"Delete"),DBUS_ERROR_ACCESS_DENIED);error(call(c,"Get","",0,zuno_input::bus_name,zuno_input::bus_path,"org.freedesktop.Notifications"),DBUS_ERROR_ACCESS_DENIED);error(call(c,"Get","",0,"org.zunoos.Unknown"),DBUS_ERROR_ACCESS_DENIED);error(call(c,"Get","",0,zuno_input::bus_name,"/wrong"),DBUS_ERROR_UNKNOWN_OBJECT);
  DBusError e;dbus_error_init(&e);dbus_bus_request_name(c,zuno_input::bus_name,DBUS_NAME_FLAG_DO_NOT_QUEUE,&e);check(dbus_error_has_name(&e,DBUS_ERROR_ACCESS_DENIED),"app cannot own keyboard name");dbus_error_free(&e);
  DBusPendingCall*p[2]{};for(auto&pending:p){auto*m=dbus_message_new_method_call(zuno_input::bus_name,zuno_input::bus_path,zuno_input::bus_name,"Get");check(dbus_connection_send_with_reply(c,m,&pending,3000),"parallel Get");dbus_message_unref(m);}dbus_connection_flush(c);for(auto*pending:p){dbus_pending_call_block(pending);}auto*r1=dbus_pending_call_steal_reply(p[0]);auto*r2=dbus_pending_call_steal_reply(p[1]);check(r1&&dbus_message_has_signature(r1,"ubb"),"first pending request");dbus_message_unref(r1);error(r2,DBUS_ERROR_LIMITS_EXCEEDED);for(auto*pending:p)dbus_pending_call_unref(pending);
  std::this_thread::sleep_for(std::chrono::milliseconds(300));auto*r=call(c,"Select","u",4);check(r&&dbus_message_has_signature(r,"ubb"),"rate initial");dbus_message_unref(r);error(call(c,"Select","u",3),DBUS_ERROR_LIMITS_EXCEEDED);
 }
 dbus_connection_close(c);dbus_connection_unref(c);puts("KEYBOARD_SETTINGS_BUS_PROBE_PASS");}
