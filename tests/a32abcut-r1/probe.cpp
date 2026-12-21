#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <signal.h>
#include <string>
#include <cstdio>
static int fill(const char* path){int fd=open(path,O_CREAT|O_EXCL|O_WRONLY,0600);if(fd<0)return 1;char buf[65536]{};for(int i=0;i<320;++i){ssize_t n=write(fd,buf,sizeof buf);if(n!=ssize_t(sizeof buf))return 2;}if(fsync(fd))return 3;close(fd);return 0;}
int main(int argc,char**argv){
 if(argc!=2)return 4;
 std::string p=std::string(argv[1])+"/abcut-probe.slot";
 if(fill(p.c_str()))return 5;
 struct stat st{};if(stat(p.c_str(),&st)||st.st_size!=20*1024*1024)return 6;
 if(unlink(p.c_str()))return 7;
 int f=open("/run/abcut-arm",O_CREAT|O_EXCL|O_WRONLY,0600);if(f<0)return 8;close(f);
 pid_t c=fork();if(c<0)return 9;if(!c)_exit(fill(p.c_str()));
 for(int i=0;i<400 && access("/run/abcut-hit",F_OK);++i)usleep(50000);
 if(access("/run/abcut-hit",F_OK)){kill(c,SIGTERM);waitpid(c,nullptr,0);return 10;}
 if(stat(p.c_str(),&st)||st.st_size!=16*1024*1024){kill(c,SIGTERM);waitpid(c,nullptr,0);return 11;}
 kill(c,SIGTERM);int status=0;waitpid(c,&status,0);if(!WIFSIGNALED(status)||WTERMSIG(status)!=SIGTERM)return 12;
 unlink("/run/abcut-arm");unlink("/run/abcut-hit");puts("ABCUT_NATIVE_PROBE_PASS");return 0;
}
