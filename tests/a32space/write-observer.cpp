#define _GNU_SOURCE 1
#include <dlfcn.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <fcntl.h>
#include <cerrno>
extern "C" ssize_t write(int fd,const void* p,size_t n){
 static auto real=reinterpret_cast<ssize_t(*)(int,const void*,size_t)>(dlsym(RTLD_NEXT,"write"));
 if(!real)_exit(125);
 ssize_t r=real(fd,p,n);int saved=errno;
 if(r<0&&saved==ENOSPC){int c=open("/dev/console",O_WRONLY|O_CLOEXEC);if(c>=0){constexpr char msg[]="SPACE_KERNEL_WRITE_ENOSPC\n";syscall(SYS_write,c,msg,sizeof(msg)-1);close(c);}}
 errno=saved;return r;
}
