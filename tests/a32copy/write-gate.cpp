#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <fcntl.h>
#include <cstring>
#include <cerrno>
extern "C" ssize_t write(int fd,const void* p,size_t n){
 static auto real=reinterpret_cast<ssize_t(*)(int,const void*,size_t)>(dlsym(RTLD_NEXT,"write"));if(!real)_exit(125);
 ssize_t r=real(fd,p,n);int saved=errno;
 if(r>0){char path[64],name[4096];constexpr char proc[]="/proc/self/fd/";memcpy(path,proc,sizeof(proc)-1);unsigned v=static_cast<unsigned>(fd);char digits[16];int k=0;do{digits[k++]=char('0'+v%10);v/=10;}while(v);int pos=sizeof(proc)-1;while(k)path[pos++]=digits[--k];path[pos]=0;ssize_t len=readlink(path,name,sizeof(name)-1);
  if(len>0){name[len]=0;constexpr char suffix[]="/interrupted.img.partial";size_t sl=sizeof(suffix)-1;
   if(size_t(len)>=sl&&!strcmp(name+len-sl,suffix)){static size_t total=0;total+=size_t(r);if(total>=16*1024*1024){int c=open("/dev/console",O_WRONLY|O_CLOEXEC);if(c>=0){constexpr char msg[]="COPY_REAL_WRITE_GATE\n";syscall(SYS_write,c,msg,sizeof(msg)-1);close(c);}for(;;)pause();}}}}
 errno=saved;return r;
}
