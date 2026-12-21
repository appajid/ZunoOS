#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <pthread.h>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <algorithm>
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static size_t total=0;
static bool selected(int fd){
 if(access("/run/abcut-arm",F_OK))return false;
 struct stat st{};if(fstat(fd,&st))return false;
 char proc[64],path[4096];snprintf(proc,sizeof proc,"/proc/self/fd/%d",fd);ssize_t n=readlink(proc,path,sizeof(path)-1);if(n<0)return false;path[n]=0;
 if(S_ISBLK(st.st_mode))return !strcmp(path,"/dev/vda5");
 const char* probe=getenv("ABCUT_PROBE");return probe&&!strcmp(probe,"1")&&S_ISREG(st.st_mode)&&strstr(path,"/build/a32abcut-r1-")&&strstr(path,"/abcut-probe.slot");
}
static size_t cap(size_t n){return std::min(n,std::min(size_t(1024*1024),size_t(16*1024*1024)-total));}
static void account(int fd,ssize_t r){
 if(r>0)total+=size_t(r);
 if(total==16*1024*1024){
  if(syscall(SYS_fdatasync,fd))_exit(126);
  int h=int(syscall(SYS_openat,AT_FDCWD,"/run/abcut-hit",O_WRONLY|O_CREAT|O_EXCL,0600));if(h>=0){constexpr char hit[]="16MiB real writes synced\n";syscall(SYS_write,h,hit,sizeof(hit)-1);close(h);}
  int c=open("/dev/console",O_WRONLY|O_CLOEXEC);if(c>=0){constexpr char m[]="ABCUT_REAL_B_WRITE_GATE bytes=16777216 synced=1\n";syscall(SYS_write,c,m,sizeof(m)-1);close(c);}
  for(;;)pause();
 }
 pthread_mutex_unlock(&lock);
}
extern "C" ssize_t write(int fd,const void* p,size_t n){
 static auto real=reinterpret_cast<ssize_t(*)(int,const void*,size_t)>(dlsym(RTLD_NEXT,"write"));if(!real)_exit(125);
 if(!selected(fd))return real(fd,p,n);
 pthread_mutex_lock(&lock);ssize_t r=real(fd,p,cap(n));account(fd,r);return r;
}
extern "C" ssize_t pwrite(int fd,const void* p,size_t n,off_t off){
 static auto real=reinterpret_cast<ssize_t(*)(int,const void*,size_t,off_t)>(dlsym(RTLD_NEXT,"pwrite"));if(!real)_exit(125);
 if(!selected(fd))return real(fd,p,n,off);
 pthread_mutex_lock(&lock);ssize_t r=real(fd,p,cap(n),off);account(fd,r);return r;
}
extern "C" ssize_t pwrite64(int fd,const void* p,size_t n,off64_t off){
 static auto real=reinterpret_cast<ssize_t(*)(int,const void*,size_t,off64_t)>(dlsym(RTLD_NEXT,"pwrite64"));if(!real)_exit(125);
 if(!selected(fd))return real(fd,p,n,off);
 pthread_mutex_lock(&lock);ssize_t r=real(fd,p,cap(n),off);account(fd,r);return r;
}
