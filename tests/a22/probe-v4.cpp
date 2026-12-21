#define _GNU_SOURCE 1
#include <dbus/dbus.h>
#include <sys/ptrace.h>
#include <sys/uio.h>
#include <cerrno>
#include <sys/wait.h>
#include <sys/syscall.h>
#include <dirent.h>
#include <cstdint>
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
 if(!strcmp(argv[1],"trace-shell")||!strcmp(argv[1],"trace-compositor")){
  bool compositor=!strcmp(argv[1],"trace-compositor");
  DIR*d=opendir("/proc");assert(d);pid_t target=0;while(auto*e=readdir(d)){if(e->d_name[0]<'0'||e->d_name[0]>'9')continue;std::ifstream f(std::string("/proc/")+e->d_name+"/comm");std::string name;std::getline(f,name);if(name==(compositor?"weston":"zuno-shell")){assert(!target);target=atoi(e->d_name);}}closedir(d);assert(target>0);
  assert(ptrace(PTRACE_SEIZE,target,nullptr,(void*)(PTRACE_O_TRACEEXIT|PTRACE_O_TRACESYSGOOD))==0);assert(ptrace(PTRACE_INTERRUPT,target,nullptr,nullptr)==0);printf("A22_TRACE_ATTACHED pid=%d\n",target);fflush(stdout);alarm(0);
  struct Info{uint8_t op,pad[3];uint32_t arch;uint64_t ip,sp;union{struct{uint64_t nr,args[6];}entry;struct{int64_t value;uint8_t error;}exit;};};
  for(;;){int status=0;assert(waitpid(target,&status,__WALL)==target);if(WIFEXITED(status)||WIFSIGNALED(status)){printf("A22_TRACE_FINAL status=%d\n",status);fflush(stdout);return 0;}assert(WIFSTOPPED(status));int signal=WSTOPSIG(status),forward=0;unsigned event=unsigned(status)>>16;
   if(event==PTRACE_EVENT_EXIT){unsigned long value=0;assert(ptrace(PTRACE_GETEVENTMSG,target,nullptr,&value)==0);printf("A22_TRACE_EXIT status=%lu\n",value);}
   else if(signal==(SIGTRAP|0x80)){Info info{};assert(ptrace(static_cast<__ptrace_request>(0x420e),target,sizeof(info),&info)>0);if(info.op==1&&(info.entry.nr==SYS_close||info.entry.nr==SYS_connect||info.entry.nr==SYS_exit_group))printf("A22_TRACE_SYSCALL nr=%llu arg0=%llu\n",(unsigned long long)info.entry.nr,(unsigned long long)info.entry.args[0]);}
   else if(signal!=SIGTRAP){siginfo_t info{};assert(ptrace(PTRACE_GETSIGINFO,target,nullptr,&info)==0);printf("A22_TRACE_SIGNAL signal=%d sender=%d code=%d fault=%p\n",signal,info.si_pid,info.si_code,info.si_addr);
#ifdef __aarch64__
    if(signal==SIGSEGV){uint64_t regs[34]{};iovec v{regs,sizeof(regs)};assert(ptrace(PTRACE_GETREGSET,target,(void*)1,&v)==0);printf("A22_STACK pc=%llx lr=%llx sp=%llx fp=%llx\n",(unsigned long long)regs[32],(unsigned long long)regs[30],(unsigned long long)regs[31],(unsigned long long)regs[29]);uint64_t fp=regs[29];for(int i=0;i<24&&fp>=regs[31]&&fp<regs[31]+1048576;i++){errno=0;auto next=(uint64_t)ptrace(PTRACE_PEEKDATA,target,(void*)fp,nullptr);if(errno)break;auto ret=(uint64_t)ptrace(PTRACE_PEEKDATA,target,(void*)(fp+8),nullptr);if(errno)break;printf("A22_STACK_FRAME ret=%llx\n",(unsigned long long)ret);if(next<=fp)break;fp=next;}std::ifstream maps("/proc/"+std::to_string(target)+"/maps");std::string line;while(std::getline(maps,line))printf("A22_MAP %s\n",line.c_str());}
#endif
    forward=signal;}
   fflush(stdout);assert(ptrace(compositor?PTRACE_CONT:PTRACE_SYSCALL,target,nullptr,(void*)(long)forward)==0);
  }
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
