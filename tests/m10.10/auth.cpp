#define _GNU_SOURCE 1
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <unistd.h>
#include <grp.h>
#include <poll.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
void check(bool b,const char*s){if(!b){fprintf(stderr,"FAIL %s\n",s);exit(1);}}
int main(int argc,char**argv){check(argc==2,"helper argument");int n=0;for(auto uid:{0,993,996})for(auto password:{std::string(""), std::string("wrong"), std::string("ZunoTest42"),std::string(128,'a'),std::string(129,'b')}){
 const char*path="/tmp/m110-auth-test.sock";unlink(path);int server=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,path);check(bind(server,reinterpret_cast<sockaddr*>(&a),sizeof a)==0&&listen(server,1)==0,"listener");chmod(path,0777);
 pid_t client=fork();check(client>=0,"client fork");if(!client){setgroups(0,nullptr);check(setgid(uid)==0&&setuid(uid)==0,"client identity");int fd=socket(AF_UNIX,SOCK_STREAM,0);check(connect(fd,reinterpret_cast<sockaddr*>(&a),sizeof a)==0,"client connect");std::string p=password;p+='\n';send(fd,p.data(),p.size(),MSG_NOSIGNAL);shutdown(fd,SHUT_WR);pollfd event{fd,POLLIN,0};check(poll(&event,1,5000)>0,"reply deadline");char b[32]{};ssize_t got=read(fd,b,sizeof(b)-1);bool ok=uid==996&&password==(getenv("VALID_PASSWORD")?getenv("VALID_PASSWORD"):"ZunoTest42");check(ok?got==3&&std::string(b)=="OK\n":(got<=0||std::string(b)=="DENIED\n"),"peer/auth decision");close(fd);_exit(0);}
 int fd=accept(server,nullptr,nullptr);check(fd>=0,"accept");pid_t helper=fork();check(helper>=0,"helper fork");if(!helper){dup2(fd,0);dup2(fd,1);close(fd);close(server);execl(argv[1],argv[1],nullptr);_exit(127);}close(fd);close(server);int status;waitpid(client,&status,0);check(WIFEXITED(status)&&WEXITSTATUS(status)==0,"client assertions");waitpid(helper,&status,0);check(WIFEXITED(status),"helper exited");unlink(path);++n;
 }printf("M110_AUTH_VERIFIED cases=%d\n",n);}
