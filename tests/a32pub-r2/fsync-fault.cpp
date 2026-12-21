#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <cstdio>
#include <cstring>
#include <cerrno>
extern "C" int fsync(int fd){
 static auto real=reinterpret_cast<int(*)(int)>(dlsym(RTLD_NEXT,"fsync"));if(!real)_exit(125);
 struct stat dir{},a{},b{};char proc[64],path[4096],final[8192],partial[8192];
 if(fstat(fd,&dir)==0&&S_ISDIR(dir.st_mode)){
  snprintf(proc,sizeof proc,"/proc/self/fd/%d",fd);ssize_t n=readlink(proc,path,sizeof(path)-1);
  if(n>0&&n<3500){path[n]=0;
   if(strstr(path,"/build/a32pub-r2-")!=nullptr){
    snprintf(final,sizeof final,"%s/published.img",path);snprintf(partial,sizeof partial,"%s/published.img.partial",path);
    if(stat(final,&a)==0&&stat(partial,&b)==0&&S_ISREG(a.st_mode)&&a.st_dev==b.st_dev&&a.st_ino==b.st_ino&&a.st_nlink==2){
     int c=open("/dev/console",O_WRONLY|O_CLOEXEC);if(c>=0){constexpr char msg[]="PUB_INJECTED_POSTLINK_FSYNC_EIO\n";syscall(SYS_write,c,msg,sizeof(msg)-1);close(c);}errno=EIO;return -1;
    }
   }
  }
 }
 return real(fd);
}
