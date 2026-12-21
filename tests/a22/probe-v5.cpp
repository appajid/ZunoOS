#define _GNU_SOURCE 1
#include <dbus/dbus.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <poll.h>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <cassert>
#include <fstream>
#include <string>
#include <fcntl.h>
#include <pwd.h>
#include <grp.h>
static void become(const char* name){auto*u=getpwnam(name);assert(u);assert(!initgroups(name,u->pw_gid)&&!setgid(u->pw_gid)&&!setuid(u->pw_uid));}
static std::string generation(const char* p="/run/zuno-login/active"){std::ifstream f(p);std::string s;std::getline(f,s);assert(s.size()==36);return s;}
static void reject(const char* path,const std::string& wire,const char* expected){int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);assert(fd>=0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,path);assert(!connect(fd,reinterpret_cast<sockaddr*>(&a),sizeof a));assert(send(fd,wire.data(),wire.size(),MSG_NOSIGNAL)==ssize_t(wire.size()));std::string got(strlen(expected),0);size_t used=0;while(used<got.size()){auto n=read(fd,got.data()+used,got.size()-used);assert(n>0);used+=size_t(n);}assert(got==expected);close(fd);}
int main(int argc,char**argv){
 assert(argc==2);alarm(90);
 if(!strcmp(argv[1],"snapshot-platform")||!strcmp(argv[1],"stale-platform")){
  bool stale=!strcmp(argv[1],"stale-platform");dbus_uint64_t old_epoch=0;dbus_uint32_t old_revision=0;int old_flag=0;
  if(stale){std::ifstream f("/run/a22-platform-snapshot");assert(f>>old_epoch>>old_revision>>old_flag);assert(old_epoch);}
  become("zuno-app");DBusError error;dbus_error_init(&error);auto*c=dbus_bus_get_private(DBUS_BUS_SYSTEM,&error);assert(c);dbus_connection_set_exit_on_disconnect(c,false);
  auto get=[&](dbus_uint64_t&epoch,dbus_uint32_t&revision,dbus_bool_t&flag){DBusError e;dbus_error_init(&e);auto*m=dbus_message_new_method_call("org.zunoos.Platform1","/org/zunoos/Platform1","org.zunoos.Platform1","GetState");assert(m);auto*r=dbus_connection_send_with_reply_and_block(c,m,5000,&e);dbus_message_unref(m);assert(r&&dbus_message_has_signature(r,"tub")&&dbus_message_get_args(r,nullptr,DBUS_TYPE_UINT64,&epoch,DBUS_TYPE_UINT32,&revision,DBUS_TYPE_BOOLEAN,&flag,DBUS_TYPE_INVALID));dbus_message_unref(r);dbus_error_free(&e);};
  dbus_uint64_t epoch=0;dbus_uint32_t revision=0;dbus_bool_t flag=0;get(epoch,revision,flag);
  if(!stale){printf("%llu %u %d\n",(unsigned long long)epoch,revision,flag);}
  else{assert(epoch!=old_epoch);dbus_bool_t requested=!flag;auto*m=dbus_message_new_method_call("org.zunoos.Platform1","/org/zunoos/Platform1","org.zunoos.Platform1","SetReducedMotion");assert(m&&dbus_message_append_args(m,DBUS_TYPE_BOOLEAN,&requested,DBUS_TYPE_UINT64,&old_epoch,DBUS_TYPE_UINT32,&old_revision,DBUS_TYPE_INVALID));DBusError e;dbus_error_init(&e);auto*r=dbus_connection_send_with_reply_and_block(c,m,5000,&e);dbus_message_unref(m);assert(!r&&dbus_error_is_set(&e)&&!strcmp(e.name,"org.zunoos.Platform1.Error.StaleInstance"));dbus_error_free(&e);dbus_uint64_t after_epoch=0;dbus_uint32_t after_revision=0;dbus_bool_t after_flag=0;get(after_epoch,after_revision,after_flag);assert(epoch==after_epoch&&revision==after_revision&&flag==after_flag);puts("A22_STALE_PLATFORM_EPOCH_REFUSED_WITHOUT_MUTATION");}
  dbus_connection_close(c);dbus_connection_unref(c);dbus_error_free(&error);return 0;
 }
 if(!strcmp(argv[1],"app-child")){
  std::ifstream f("/run/a22-app-pid");std::string pid;f>>pid;assert(!pid.empty());std::ifstream cg("/proc/"+pid+"/cgroup");std::string line;std::getline(cg,line);assert(line.starts_with("0::/system.slice/zuno-app.service"));
  auto path="/sys/fs/cgroup"+line.substr(3)+"/cgroup.procs";int cgroup=open(path.c_str(),O_WRONLY|O_CLOEXEC);assert(cgroup>=0);int barrier[2];assert(!pipe(barrier));auto child=fork();assert(child>=0);
  if(!child){close(barrier[1]);close(cgroup);char c;assert(read(barrier[0],&c,1)==1);close(barrier[0]);alarm(0);become("zuno-app");execl("/bin/sleep","sleep","120",nullptr);_exit(127);}
  close(barrier[0]);auto id=std::to_string(child);assert(write(cgroup,id.data(),id.size())==ssize_t(id.size()));close(cgroup);assert(write(barrier[1],"x",1)==1);close(barrier[1]);std::ofstream out("/run/a22-child-pid");out<<id;out.close();printf("A22_APP_CHILD pid=%d\n",int(child));return 0;
 }
 if(!strcmp(argv[1],"stale-controls")||!strcmp(argv[1],"prelogin")){
  auto epoch=generation(!strcmp(argv[1],"prelogin")?"/run/zuno-login/active":"/run/a22-old-generation");become("zuno");reject("/run/zuno-controls/socket",epoch+"\tSYSTEM\n","ERR\nSign in again; stale session request rejected\n");puts("A22_CONTROL_GENERATION_REFUSED");return 0;
 }
 if(!strcmp(argv[1],"stale-portal")){
  auto epoch=generation("/run/a22-old-generation");become("zuno-app");reject("/run/zuno-portal/socket",epoch+"\tOPEN 1\n","D");puts("A22_PORTAL_GENERATION_REFUSED");return 0;
 }
 if(!strcmp(argv[1],"duplicate")){
  become("zuno");int s=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);assert(s>=0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-login/socket");assert(!connect(s,reinterpret_cast<sockaddr*>(&a),sizeof a));assert(send(s,"BEGIN 1\nwrong\n",14,MSG_NOSIGNAL)==14);char b[32]{};auto n=read(s,b,sizeof b);assert(n==5&&!memcmp(b,"BUSY\n",5));close(s);puts("A22_DUPLICATE_REFUSED");return 0;
 }
 if(!strcmp(argv[1],"hold-bus")){
  become("zuno-app");DBusError e;dbus_error_init(&e);auto*c=dbus_connection_open_private("unix:path=/run/zuno-bus/bus",&e);assert(c&&dbus_bus_register(c,&e));dbus_connection_set_exit_on_disconnect(c,false);puts("A22_OLD_BUS_CONNECTED");fflush(stdout);
  while(dbus_connection_read_write(c,1000)){};puts("A22_OLD_BUS_CLOSED");dbus_connection_close(c);dbus_connection_unref(c);return 0;
 }
 if(!strcmp(argv[1],"hold-portal")){
  become("zuno-app");int s=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-portal/socket");assert(s>=0&&!connect(s,reinterpret_cast<sockaddr*>(&a),sizeof a));auto wire=generation()+"\tOPEN 1\n";assert(send(s,wire.data(),wire.size(),MSG_NOSIGNAL)==ssize_t(wire.size()));puts("A22_OLD_PORTAL_PENDING");fflush(stdout);char b[8];auto n=read(s,b,sizeof b);assert(n==0||(n==1&&(b[0]=='C'||b[0]=='D')));puts("A22_OLD_PORTAL_CLOSED");close(s);return 0;
 }
 return 1;
}
