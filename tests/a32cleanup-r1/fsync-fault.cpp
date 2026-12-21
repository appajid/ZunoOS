#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <cstdio>
#include <cstring>
#include <cerrno>
static void marker(const char* msg,size_t len){int c=open("/dev/console",O_WRONLY|O_CLOEXEC);if(c>=0){syscall(SYS_write,c,msg,len);close(c);}}
extern "C" int unlink(const char* path){
 static auto real=reinterpret_cast<int(*)(const char*)>(dlsym(RTLD_NEXT,"unlink"));if(!real)_exit(125);
 if(strstr(path,"/build/a32cleanup-r1-")&&strstr(path,"/unlinkfail.img.partial")){
  char final[8192];size_t len=strlen(path);struct stat a{},b{};
  if(len>8&&len<sizeof(final)){memcpy(final,path,len-8);final[len-8]=0;
   if(stat(path,&a)==0&&stat(final,&b)==0&&S_ISREG(a.st_mode)&&a.st_dev==b.st_dev&&a.st_ino==b.st_ino&&a.st_nlink==2){
    constexpr char m[]="CLEANUP_INJECTED_UNLINK_EACCES\n";marker(m,sizeof(m)-1);errno=EACCES;return -1;
   }
  }
 }
 return real(path);
}
extern "C" int fsync(int fd){
 static auto real=reinterpret_cast<int(*)(int)>(dlsym(RTLD_NEXT,"fsync"));if(!real)_exit(125);
 struct stat dir{},a{},b{};char proc[64],path[4096],final[8192],partial[8192];
 if(fstat(fd,&dir)==0&&S_ISDIR(dir.st_mode)){
  snprintf(proc,sizeof proc,"/proc/self/fd/%d",fd);ssize_t n=readlink(proc,path,sizeof(path)-1);
  if(n>0&&n<3500){path[n]=0;
   if(strstr(path,"/build/a32cleanup-r1-")){
    snprintf(final,sizeof final,"%s/syncfail.img",path);snprintf(partial,sizeof partial,"%s/syncfail.img.partial",path);
    if(stat(final,&a)==0&&S_ISREG(a.st_mode)&&a.st_nlink==1&&lstat(partial,&b)!=0&&errno==ENOENT){
     constexpr char m[]="CLEANUP_INJECTED_FINAL_FSYNC_EIO\n";marker(m,sizeof(m)-1);errno=EIO;return -1;
    }
   }
  }
 }
 return real(fd);
}
