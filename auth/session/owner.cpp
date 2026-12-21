#define _GNU_SOURCE 1
#include "lifetime.hpp"
#include <security/pam_appl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/signalfd.h>
#include <poll.h>
#include <pwd.h>
#include <fcntl.h>
#include <unistd.h>
#include <signal.h>
#include <sys/wait.h>
#include <chrono>
#include <cstring>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
using Clock=std::chrono::steady_clock;
struct Pam final:zuno_session::Backend {
 pam_handle_t* handle{};char secret[129]{};
 ~Pam(){explicit_bzero(secret,sizeof secret);if(handle)pam_end(handle,PAM_ABORT);}
 static int conversation(int n,const pam_message** messages,pam_response** result,void* data){
  if(n<1||n>4)return PAM_CONV_ERR;
  auto* rows=static_cast<pam_response*>(calloc(n,sizeof(pam_response)));if(!rows)return PAM_BUF_ERR;
  auto& self=*static_cast<Pam*>(data);
  for(int i=0;i<n;++i){
   if(messages[i]->msg_style==PAM_PROMPT_ECHO_OFF){rows[i].resp=strdup(self.secret);if(!rows[i].resp){for(int j=0;j<i;++j){if(rows[j].resp){explicit_bzero(rows[j].resp,strlen(rows[j].resp));free(rows[j].resp);}}free(rows);return PAM_BUF_ERR;}}
   else if(messages[i]->msg_style!=PAM_TEXT_INFO&&messages[i]->msg_style!=PAM_ERROR_MSG){for(int j=0;j<i;++j){if(rows[j].resp){explicit_bzero(rows[j].resp,strlen(rows[j].resp));free(rows[j].resp);}}free(rows);return PAM_CONV_ERR;}
  }
  *result=rows;return PAM_SUCCESS;
 }
 int start()override{pam_conv c{conversation,this};int s=pam_start("zuno-session","zuno",&c,&handle);if(!s)s=pam_set_item(handle,PAM_TTY,"zuno-session");if(s&&handle){pam_end(handle,s);handle=nullptr;}return s;}
 static int record(const char* operation,int status){dprintf(2,"A2_PAM op=%s result=%d\n",operation,status);return status;}
 int authenticate()override{return record("auth",pam_authenticate(handle,PAM_DISALLOW_NULL_AUTHTOK));}
 int account()override{return record("account",pam_acct_mgmt(handle,0));}
 int reauthenticate()override{Pam check;memcpy(check.secret,secret,sizeof secret);int s=check.start();if(!s)s=check.authenticate();if(!s)s=check.account();check.wipe();int end=check.handle?check.finish(s):0;return s?s:end;}
 int credentials(bool up)override{return record(up?"credentials.establish":"credentials.delete",pam_setcred(handle,up?PAM_ESTABLISH_CRED:PAM_DELETE_CRED));}
 int session(bool up)override{return record(up?"session.open":"session.close",up?pam_open_session(handle,0):pam_close_session(handle,0));}
 int finish(int s)override{auto* h=handle;handle=nullptr;return record("end",pam_end(h,s));}
 void wipe(){explicit_bzero(secret,sizeof secret);}
};
static int signal_source=-1;
static bool reply(const char* s){
 size_t n=strlen(s);auto deadline=Clock::now()+std::chrono::seconds(3);
 while(n){ssize_t k=send(0,s,n,MSG_NOSIGNAL);if(k<0&&(errno==EAGAIN||errno==EWOULDBLOCK)){
  auto left=std::chrono::duration_cast<std::chrono::milliseconds>(deadline-Clock::now()).count();if(left<=0)return false;
  pollfd f[2]{{0,POLLOUT,0},{signal_source,POLLIN,0}};if(poll(f,signal_source<0?1:2,int(left))<=0||f[1].revents)return false;continue;
 }if(k<=0)return false;s+=k;n-=size_t(k);}return true;
}
// Absolute deadline defeats a peer extending authentication forever byte by byte.
static bool line(char* out,size_t capacity,int signal_fd,int seconds){
 size_t used=0;auto deadline=Clock::now()+std::chrono::seconds(seconds);
 for(;;){
  int timeout=-1;if(seconds>=0){auto left=std::chrono::duration_cast<std::chrono::milliseconds>(deadline-Clock::now()).count();if(left<=0)return false;timeout=int(left);}
  pollfd fds[2]{{0,POLLIN,0},{signal_fd,POLLIN,0}};int r=poll(fds,2,timeout);
  if(r<0&&errno==EINTR)continue;
  if(r<=0||fds[1].revents){if(seconds<0)dprintf(2,"ZUNO_A22 OWNER_READ_END poll=%d signal=%d errno=%d\n",r,fds[1].revents,errno);return false;}
  char c;ssize_t n=recv(0,&c,1,0);if(n!=1||c=='\0'){if(seconds<0)dprintf(2,"ZUNO_A22 OWNER_READ_END bytes=%zd errno=%d\n",n,errno);return false;}
  if(c=='\n'){out[used]=0;return used>0;}
  if(used+1>=capacity)return false;
  out[used++]=c;
 }
}
static bool resources(const char* action){
 pid_t pid=fork();if(pid<0)return false;
 if(!pid){sigset_t empty;sigemptyset(&empty);sigprocmask(SIG_SETMASK,&empty,nullptr);execl("/usr/lib/zunoos/zuno-session-resources","zuno-session-resources",action,nullptr);_exit(127);}
 int status=0;while(waitpid(pid,&status,0)<0){if(errno!=EINTR)return false;}return WIFEXITED(status)&&WEXITSTATUS(status)==0;
}
int main(int argc,char** argv){
 const bool desktop=argc==2&&!strcmp(argv[1],"--desktop");
 if(argc!=1&&!desktop)return 1;
 bool owned_resources=false;
 auto cleanup=[&](){if(!owned_resources)return true;owned_resources=false;return resources("close");};
 if(geteuid()!=0)return 1;
 rlimit core{0,0};if(setrlimit(RLIMIT_CORE,&core))return 1;
 int flags=fcntl(0,F_GETFL);if(flags<0||fcntl(0,F_SETFL,flags|O_NONBLOCK))return 1;
 ucred peer{};socklen_t len=sizeof peer;auto* user=getpwnam("zuno");
 if(!user||user->pw_uid==0||getsockopt(0,SOL_SOCKET,SO_PEERCRED,&peer,&len)||peer.uid!=user->pw_uid){reply("DENIED\n");return 1;}
 // The service owns this directory; clients must not create or replace the lock.
 struct stat parent{};if(lstat("/run/zuno-login",&parent)||!S_ISDIR(parent.st_mode)||parent.st_uid!=0||(parent.st_mode&0022))return 1;
 int lock=open("/run/zuno-login/owner.lock",O_CREAT|O_NOFOLLOW|O_CLOEXEC|O_RDWR,0600);struct stat st{};
 if(lock<0||fstat(lock,&st)||!S_ISREG(st.st_mode)||st.st_uid!=0||st.st_nlink!=1||(st.st_mode&0077)){if(lock>=0)close(lock);return 1;}
 if(flock(lock,LOCK_EX|LOCK_NB)){reply("BUSY\n");close(lock);return 2;}
 sigset_t signals;sigemptyset(&signals);sigaddset(&signals,SIGTERM);sigaddset(&signals,SIGINT);sigaddset(&signals,SIGHUP);sigaddset(&signals,SIGQUIT);sigprocmask(SIG_BLOCK,&signals,nullptr);
 int signal_fd=signalfd(-1,&signals,SFD_CLOEXEC|SFD_NONBLOCK);if(signal_fd<0){close(lock);return 1;}
 signal_source=signal_fd;Pam backend;int result=0;
 {
  zuno_session::Lifetime owner(backend);char command[24]{};
  if(!line(command,sizeof command,signal_fd,3)||strcmp(command,"BEGIN 1")||!line(backend.secret,sizeof backend.secret,signal_fd,3)){backend.wipe();reply("ERROR\n");result=3;}
  else if(!owner.begin()){backend.wipe();reply("DENIED\n");}
  else {
   backend.wipe();
   if(desktop){owned_resources=true;if(!resources("open")){cleanup();owner.end();close(signal_fd);close(lock);return 4;}}
   dprintf(2,"ZUNO_A2 SESSION_OPEN peer=%u\n",peer.uid);
   if(reply("OK\n"))while(line(command,sizeof command,signal_fd,-1)){
    if(!strcmp(command,"LOCK")){if(!owner.lock()||!reply("OK\n"))break;}
    else if(!strcmp(command,"UNLOCK")){
     if(!line(backend.secret,sizeof backend.secret,signal_fd,3))break;
     bool ok=owner.unlock();backend.wipe();if(!reply(ok?"OK\n":"DENIED\n"))break;
    }else if(!strcmp(command,"END")){bool released=cleanup();bool ok=owner.end()&&released;reply(ok?"BYE\n":"ERROR\n");if(!ok)result=4;break;}
    else{reply("ERROR\n");break;}
   }
  }
  backend.wipe();bool released=cleanup();bool clean=owner.end()&&released;if(!clean)result=4;dprintf(2,"ZUNO_A2 SESSION_END clean=%d\n",result!=4);
 }
 close(signal_fd);close(lock);return result;
}
