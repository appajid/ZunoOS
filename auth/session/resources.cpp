#define _GNU_SOURCE 1
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <fcntl.h>
#include <unistd.h>
#include <cstdio>
#include <cerrno>
#include <signal.h>
#include <cstring>
#include <string>
#include <vector>
static constexpr const char* active="/run/zuno-login/active";
static constexpr const char* dirty="/run/zuno-login/dirty";
static bool command(const std::vector<const char*>& args){
 auto pid=fork();if(pid<0)return false;
 if(!pid){sigset_t empty;sigemptyset(&empty);sigprocmask(SIG_SETMASK,&empty,nullptr);std::vector<char*> v;v.push_back(const_cast<char*>("/usr/bin/timeout"));v.push_back(const_cast<char*>("-k"));v.push_back(const_cast<char*>("2"));v.push_back(const_cast<char*>("15"));v.push_back(const_cast<char*>("/usr/bin/systemctl"));for(auto a:args)v.push_back(const_cast<char*>(a));v.push_back(nullptr);execv(v[0],v.data());_exit(127);}
 int status=0;while(waitpid(pid,&status,0)<0){if(errno!=EINTR)return false;}return WIFEXITED(status)&&WEXITSTATUS(status)==0;
}
// During machine shutdown PID 1 already owns teardown. Starting replacement
// desktop/bus jobs then conflicts with its shutdown transaction.
static bool system_stopping(){
 int output[2];if(pipe2(output,O_CLOEXEC))return false;
 pid_t pid=fork();if(pid<0){close(output[0]);close(output[1]);return false;}
 if(!pid){close(output[0]);dup2(output[1],1);close(output[1]);sigset_t empty;sigemptyset(&empty);sigprocmask(SIG_SETMASK,&empty,nullptr);execl("/usr/bin/timeout","timeout","-k","2","15","/usr/bin/systemctl","is-system-running",nullptr);_exit(127);}
 close(output[1]);char value[32]{};size_t used=0;
 while(used<sizeof(value)-1){ssize_t n=read(output[0],value+used,sizeof(value)-1-used);if(n<0&&errno==EINTR)continue;if(n<=0)break;used+=size_t(n);}
 close(output[0]);int status=0;while(waitpid(pid,&status,0)<0){if(errno!=EINTR)return false;}
 return WIFEXITED(status)&&used==9&&!memcmp(value,"stopping\n",9);
}
static bool delegate_shutdown(){
 if(!system_stopping())return false;
 if(unlink(dirty)&&errno!=ENOENT)return false;
 dprintf(2,"ZUNO_A22 CLEANUP_DELEGATED_SHUTDOWN\n");return true;
}
static bool trusted(const char* p){struct stat s{};return !lstat(p,&s)&&S_ISREG(s.st_mode)&&s.st_uid==0&&s.st_nlink==1&&!(s.st_mode&0022);}
static bool stamp(const char* path,const std::string& value){int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0644);if(fd<0)return false;bool ok=write(fd,value.data(),value.size())==ssize_t(value.size());if(close(fd))ok=false;return ok;}
static bool clear_apps(){
 // Only units in the qualified native profile. Optional Windows runtimes are
 // absent there; their future admission requires extending this fixed closure.
 return command({"stop","zuno-controls.service","zuno-first-app.service","zuno-app.service","zuno-picker.service","zuno-portal.service","zuno-platform.service"});
}
static bool close_session(){
 unlink(active); // Revoke first. New queued starts must pass ExecCondition again.
 if(delegate_shutdown())return true;
 bool concealed=command({"stop","zuno-session.service"});
 bool stopped=clear_apps();bool bus=command({"restart","zuno-session-bus.service"});
 if(!concealed||!stopped||!bus){if(delegate_shutdown())return true;dprintf(2,"ZUNO_A22 CLEANUP_FAILED\n");return false;}
 if(unlink(dirty)&&errno!=ENOENT)return false;
 bool start=command({"start","--no-block","zuno-session.service"});
 dprintf(2,"ZUNO_A22 CLEANUP_COMPLETE restart=%d\n",start);return start;
}
int main(int argc,char** argv){
 if(geteuid()!=0||argc!=2)return 1;
 const std::string action=argv[1];
 int fd=open("/run/zuno-login/owner.lock",O_RDWR|O_NOFOLLOW|O_CLOEXEC);
 if(fd<0)return 1;
 struct stat s{};if(fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_uid||s.st_nlink!=1||(s.st_mode&0077)){close(fd);return 1;}
 if(action=="admit"){
  // A marker without the kernel-held owner lock is stale, including after kill.
  bool live=flock(fd,LOCK_SH|LOCK_NB)<0&&(errno==EWOULDBLOCK||errno==EAGAIN);
  bool ok=live&&trusted(active)&&trusted(dirty);close(fd);return ok?0:1;
 }
 if(action=="recover"){
  if(flock(fd,LOCK_EX|LOCK_NB)){close(fd);return 0;}
  bool ok=!trusted(dirty)||close_session();close(fd);return ok?0:1;
 }
 close(fd);
 if(action=="close")return close_session()?0:1;
 if(action!="open"||access(dirty,F_OK)==0)return 1;
 if(!stamp(dirty,"desktop session owns cleanup\n"))return 1;
 if(!clear_apps())return 1;
 char uuid[64]{};int random=open("/proc/sys/kernel/random/uuid",O_RDONLY|O_CLOEXEC);if(random<0)return 1;auto n=read(random,uuid,sizeof(uuid)-1);close(random);if(n!=37)return 1;
 if(!stamp(active,std::string(uuid,size_t(n))))return 1;
 if(!command({"start","zuno-portal.service"})){unlink(active);return 1;}
 dprintf(2,"ZUNO_A22 SESSION_ADMITTED generation=%s",uuid);return 0;
}
