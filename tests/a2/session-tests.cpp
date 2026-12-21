#define _GNU_SOURCE 1
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/file.h>
#include <unistd.h>
#include <pwd.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <cassert>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <fstream>
#include <sstream>
#include <vector>
#include <chrono>
#include <iterator>
static const char* executable;static std::string module;
static std::string readfile(const char* p){std::ifstream f(p);return {std::istreambuf_iterator<char>(f),{}};}
static void writefile(const char* p,const std::string& v){std::ofstream f(p);f<<v;f.close();assert(f.good());}
static void policy(const std::string& options=""){
 writefile("/etc/pam.d/zuno-session","auth required pam_unix.so nodelay\nauth required "+module+" "+options+"\naccount required pam_unix.so\nsession required pam_unix.so\nsession required "+module+" "+options+"\n");writefile("/run/zuno-a2/audit","");
}
struct Child{int fd;pid_t pid;};
static Child start(bool authorized=true){
 int listener=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);assert(listener>=0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-a2/connect.sock");unlink(a.sun_path);assert(!bind(listener,(sockaddr*)&a,sizeof a));assert(!chmod(a.sun_path,0666));assert(!listen(listener,2));
 int pair[2];assert(!socketpair(AF_UNIX,SOCK_DGRAM|SOCK_CLOEXEC,0,pair));pid_t connector=fork();assert(connector>=0);
 if(!connector){close(pair[0]);if(authorized){auto*u=getpwnam("zuno");assert(u);assert(!setgid(u->pw_gid));assert(!setuid(u->pw_uid));}int c=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);assert(!connect(c,(sockaddr*)&a,sizeof a));char b=0; iovec iov{&b,1};char control[CMSG_SPACE(sizeof(int))]{};msghdr msg{};msg.msg_iov=&iov;msg.msg_iovlen=1;msg.msg_control=control;msg.msg_controllen=sizeof control;auto*h=CMSG_FIRSTHDR(&msg);h->cmsg_level=SOL_SOCKET;h->cmsg_type=SCM_RIGHTS;h->cmsg_len=CMSG_LEN(sizeof(int));memcpy(CMSG_DATA(h),&c,sizeof c);assert(sendmsg(pair[1],&msg,0)==1);_exit(0);}
 close(pair[1]);int accepted=accept4(listener,nullptr,nullptr,SOCK_CLOEXEC);assert(accepted>=0);char b,control[CMSG_SPACE(sizeof(int))]{};iovec iov{&b,1};msghdr msg{};msg.msg_iov=&iov;msg.msg_iovlen=1;msg.msg_control=control;msg.msg_controllen=sizeof control;assert(recvmsg(pair[0],&msg,MSG_CMSG_CLOEXEC)==1);int client=-1;memcpy(&client,CMSG_DATA(CMSG_FIRSTHDR(&msg)),sizeof client);assert(client>=0);int status;assert(waitpid(connector,&status,0)==connector&&WIFEXITED(status)&&WEXITSTATUS(status)==0);close(pair[0]);close(listener);unlink(a.sun_path);
 pid_t server=fork();assert(server>=0);if(!server){assert(dup2(accepted,0)==0&&dup2(accepted,1)==1);for(int i=3;i<1024;++i)close(i);execl(executable,executable,nullptr);_exit(127);}close(accepted);return {client,server};
}
static void send(Child& c,const std::string& s){assert(::send(c.fd,s.data(),s.size(),MSG_NOSIGNAL)==ssize_t(s.size()));}
static std::string recvline(Child& c){std::string s;for(;;){pollfd p{c.fd,POLLIN,0};assert(poll(&p,1,10000)>0);char b;ssize_t n=read(c.fd,&b,1);if(n<=0)return s;if(b=='\n')return s;assert(s.size()<40);s+=b;}}
static int finish(Child& c){close(c.fd);int status=0;for(int i=0;i<1000;++i){pid_t p=waitpid(c.pid,&status,WNOHANG);if(p==c.pid)return WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);usleep(10000);}kill(c.pid,SIGKILL);assert(false);return -1;}
static void begin(Child& c,const char* password="M12LoginPassword42"){send(c,std::string("BEGIN 1\n")+password+"\n");}
static void counts(int opens,int closes){auto s=readfile("/run/zuno-a2/audit");int a=0,b=0;for(size_t p=0;(p=s.find("OPEN\n",p))!=std::string::npos;p+=5)++a;for(size_t p=0;(p=s.find("CLOSE\n",p))!=std::string::npos;p+=6)++b;assert(a==opens&&b==closes);}
static unsigned long ticks(pid_t pid){auto v=readfile(("/proc/"+std::to_string(pid)+"/stat").c_str());auto p=v.rfind(')');assert(p!=std::string::npos);std::istringstream stream(v.substr(p+2));std::string word;unsigned long total=0;for(int i=0;i<=12;++i){stream>>word;if(i==11||i==12)total+=std::stoul(word);}return total;}
static void resources(pid_t pid){
 auto limits=readfile(("/proc/"+std::to_string(pid)+"/limits").c_str());auto p=limits.find("Max core file size");assert(p!=std::string::npos);std::istringstream row(limits.substr(p));std::string word;for(int i=0;i<4;++i)row>>word;unsigned long soft=1,hard=1;row>>soft>>hard;assert(soft==0&&hard==0);
 for(int n=0;n<3;++n){auto data=readfile(("/proc/"+std::to_string(pid)+"/smaps_rollup").c_str());auto at=data.find("\nPss:");assert(at!=std::string::npos);unsigned long pss=0;assert(sscanf(data.c_str()+at," Pss: %lu",&pss)==1&&pss>0&&pss<=12288);printf("A2_HELPER_PSS_KIB %lu\n",pss);usleep(100000);}
 auto before=ticks(pid);sleep(1);auto after=ticks(pid);assert(after-before<=2);printf("A2_HELPER_IDLE_TICKS %lu\n",after-before);
}
static std::string shadow_field(const std::string& original,int index,const std::string& value){
 auto at=original.find("zuno:");assert(at==0||(at!=std::string::npos&&original[at-1]=='\n'));auto end=original.find('\n',at);assert(end!=std::string::npos);std::string line=original.substr(at,end-at);std::vector<std::string> fields;size_t begin=0;
 for(;;){auto p=line.find(':',begin);fields.push_back(line.substr(begin,p==std::string::npos?p:p-begin));if(p==std::string::npos)break;begin=p+1;}assert(fields.size()==9);fields[index]=value;std::string out;for(size_t i=0;i<fields.size();++i){if(i)out+=':';out+=fields[i];}return original.substr(0,at)+out+original.substr(end);
}
static void passed(const char* name){printf("A2_CASE_PASS %s\n",name);fflush(stdout);}
int main(int argc,char** argv){
 assert(argc==3&&geteuid()==0);executable=argv[1];module=argv[2];mkdir("/run/zuno-a2",0755);mkdir("/run/zuno-login",0755);
 policy();auto c=start();begin(c);assert(recvline(c)=="OK");counts(1,0);resources(c.pid);send(c,"LOCK\n");assert(recvline(c)=="OK");send(c,"UNLOCK\nwrong123\n");assert(recvline(c)=="DENIED");counts(1,0);send(c,"UNLOCK\nM12LoginPassword42\n");assert(recvline(c)=="OK");counts(1,0);send(c,"END\n");assert(recvline(c)=="BYE");assert(finish(c)==0);counts(1,1);passed("real-pam-one-session-across-locks");
 policy();c=start();begin(c);assert(recvline(c)=="OK");send(c,"LOCK\n");assert(recvline(c)=="OK");send(c,"UNLOCK\nwrong123\n");assert(recvline(c)=="DENIED");send(c,"END\n");assert(recvline(c)=="BYE");assert(finish(c)==0);counts(1,1);assert(readfile("/run/zuno-a2/audit").find("HANDLE_END_OK\n")!=std::string::npos);passed("denied-unlock-does-not-poison-session-cleanup");
 policy();c=start();begin(c,"wrong123");assert(recvline(c)=="DENIED");assert(finish(c)==0);counts(0,0);passed("wrong-initial-password");
 policy();c=start(false);assert(recvline(c)=="DENIED");assert(finish(c)==1);counts(0,0);passed("unauthorized-peer");
 for(const auto& frame:{std::string("BAD\n"),std::string(80,'X')+"\n",std::string("BEGIN 1\n\0bad\n",14)}){policy();c=start();send(c,frame);assert(recvline(c)=="ERROR");assert(finish(c)==3);counts(0,0);}passed("malformed-overlong-NUL");
 const auto original_shadow=readfile("/etc/shadow");assert(!original_shadow.empty());
 for(int kind=0;kind<2;++kind){policy();writefile("/etc/shadow",shadow_field(original_shadow,kind?1:7,kind?"!":"1"));c=start();begin(c);assert(recvline(c)=="DENIED");assert(finish(c)==0);counts(0,0);writefile("/etc/shadow",original_shadow);passed(kind?"locked-real-account":"expired-real-account");}
 policy();c=start();auto started=std::chrono::steady_clock::now();send(c,"B");usleep(1100000);send(c,"E");usleep(1100000);send(c,"G");usleep(1100000);assert(recvline(c)=="ERROR");assert(std::chrono::steady_clock::now()-started<std::chrono::seconds(5));assert(finish(c)==3);counts(0,0);passed("absolute-authentication-deadline");
 policy();unlink("/run/zuno-login/owner.lock");assert(!symlink("/etc/shadow","/run/zuno-login/owner.lock"));c=start();assert(recvline(c).empty());assert(finish(c)==1);counts(0,0);unlink("/run/zuno-login/owner.lock");passed("no-follow-owner-lock");
 policy("openfail");c=start();begin(c);assert(recvline(c)=="DENIED");assert(finish(c)==4);counts(1,1);passed("partial-session-unwind");
 policy("credfail");c=start();begin(c);assert(recvline(c)=="DENIED");assert(finish(c)==0);counts(0,0);assert(readfile("/run/zuno-a2/audit").find("DELETE\n")!=std::string::npos);passed("partial-credentials-unwind");
 policy("closefail");c=start();begin(c);assert(recvline(c)=="OK");send(c,"END\n");assert(recvline(c)=="ERROR");assert(finish(c)==4);counts(1,1);passed("close-failure-reported");
 policy();c=start();begin(c);assert(recvline(c)=="OK");assert(finish(c)==0);counts(1,1);passed("client-EOF-cleanup");
 for(int sig:{SIGTERM,SIGINT,SIGHUP,SIGQUIT}){policy();c=start();begin(c);assert(recvline(c)=="OK");kill(c.pid,sig);assert(recvline(c).empty());assert(finish(c)==0);counts(1,1);}passed("graceful-signals-cleanup");
 policy();c=start();begin(c);assert(recvline(c)=="OK");auto other=start();assert(recvline(other)=="BUSY");assert(finish(other)==2);send(c,"END\n");assert(recvline(c)=="BYE");assert(finish(c)==0);counts(1,1);passed("duplicate-owner-refused");
 policy();c=start();begin(c);assert(recvline(c)=="OK");kill(c.pid,SIGKILL);assert(recvline(c).empty());assert(finish(c)==137);counts(1,0);c=start();begin(c);assert(recvline(c)=="OK");send(c,"END\n");assert(recvline(c)=="BYE");assert(finish(c)==0);counts(2,1);passed("SIGKILL-EOF-lock-release-NOT-PAM-cleanup");
 puts("A2_REAL_PAM_BACKEND_PASS");
}
