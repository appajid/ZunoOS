#define _GNU_SOURCE 1
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <fcntl.h>
#include <termios.h>
#include <unistd.h>
#include <signal.h>
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <cstdlib>
#include <initializer_list>
#include <string>
static volatile sig_atomic_t interrupted=0;
static void stop(int){interrupted=1;}
struct Secret {char bytes[129]{};size_t size{};~Secret(){explicit_bzero(bytes,sizeof bytes);}};
struct Terminal {termios original{};bool saved{};~Terminal(){if(saved)tcsetattr(0,TCSANOW,&original);}bool hide(){if(tcgetattr(0,&original))return false;saved=true;auto t=original;t.c_lflag&=~(ECHO|ECHONL);return tcsetattr(0,TCSAFLUSH,&t)==0;}};
static bool read_secret(const char* prompt,Secret& s){
 printf("%s",prompt);fflush(stdout);bool overflow=false;
 while(!interrupted){char c;ssize_t n=read(0,&c,1);if(n<0&&errno==EINTR)continue;if(n!=1)return false;if(c=='\n'){printf("\n");return !overflow&&s.size>=16;}if(c<32||static_cast<unsigned char>(c)>126)overflow=true;if(s.size<128)s.bytes[s.size++]=c;else overflow=true;}
 return false;
}
static bool pair(const char* first,const char* second,Secret& s){Secret confirm;return read_secret(first,s)&&read_secret(second,confirm)&&s.size==confirm.size&&!memcmp(s.bytes,confirm.bytes,s.size);}
static bool same(const Secret& a,const Secret& b){return a.size==b.size&&!memcmp(a.bytes,b.bytes,a.size);}
static int descriptor(const Secret& s){int fd=memfd_create("zuno-credential",MFD_CLOEXEC|MFD_ALLOW_SEALING);if(fd<0)return -1;if(write(fd,s.bytes,s.size)!=ssize_t(s.size)||lseek(fd,0,SEEK_SET)<0||fcntl(fd,F_ADD_SEALS,F_SEAL_WRITE|F_SEAL_GROW|F_SEAL_SHRINK|F_SEAL_SEAL)<0){close(fd);return -1;}int high=fcntl(fd,F_DUPFD_CLOEXEC,10);close(fd);return high;}
static bool supported_filesystem(const std::string& parent){
 int f[2];if(pipe(f))return false;pid_t child=fork();if(child<0){close(f[0]);close(f[1]);return false;}
 if(child==0){dup2(f[1],1);close(f[0]);close(f[1]);execl("/usr/bin/findmnt","findmnt","-n","-o","FSTYPE","-T",parent.c_str(),nullptr);_exit(127);}
 close(f[1]);char b[64]{};ssize_t n=read(f[0],b,sizeof(b)-1);close(f[0]);int status=0;
 return waitpid(child,&status,0)==child&&WIFEXITED(status)&&WEXITSTATUS(status)==0&&n==5&&!memcmp(b,"ext4\n",5);
}
int main(int argc,char** argv){
 const bool desktop=argc==7 && !strcmp(argv[6],"--desktop-storage");
 if((argc!=6 && !desktop)||strcmp(argv[5],"--create-new-image")||geteuid()!=0||!isatty(0)||!isatty(1)){fprintf(stderr,"Usage: zuno-provision SOURCE NEW.img ARCH SHA256 --create-new-image [--desktop-storage] (root, interactive terminal required)\n");return 2;}
 struct stat st{};if(lstat(argv[2],&st)==0){fprintf(stderr,"Destination already exists; refused.\n");return 2;}
 std::string partial=std::string(argv[2])+".partial";std::string header=argv[2];auto dot=header.find_last_of('.');if(dot==std::string::npos)header+=".luks-header";else header.replace(dot,std::string::npos,".luks-header");
 if(lstat(partial.c_str(),&st)==0||lstat(header.c_str(),&st)==0){fprintf(stderr,"Unfinished image or header backup exists; choose a new destination.\n");return 2;}
 std::string destination=argv[2];auto slash=destination.find_last_of('/');
 if(destination.empty()||destination[0]!='/'||slash==std::string::npos){fprintf(stderr,"Absolute destination required.\n");return 2;}
 std::string parent=slash==0?"/":destination.substr(0,slash);struct statvfs space{};
 if(statvfs(parent.c_str(),&space)||space.f_frsize==0){fprintf(stderr,"Cannot inspect target filesystem space.\n");return 2;}
 if(!supported_filesystem(parent)){fprintf(stderr,"Unsupported destination filesystem. Only ext4 regular-image destinations are qualified. No credentials requested.\n");return 2;}
 const unsigned long long required=(2788ULL + (desktop ? 6144ULL : 0ULL))*1024*1024;
 if(space.f_bavail<required/space.f_frsize+(required%space.f_frsize!=0)){fprintf(stderr,"Insufficient target filesystem space. No credentials requested.\n");return 2;}
 rlimit limit{0,0};if(setrlimit(RLIMIT_CORE,&limit)||prctl(PR_SET_DUMPABLE,0))return 2;
 struct sigaction action{};action.sa_handler=stop;sigemptyset(&action.sa_mask);for(int signum:{SIGINT,SIGTERM,SIGHUP})if(sigaction(signum,&action,nullptr))return 2;
 int fds[3]{-1,-1,-1};
 {
  Terminal terminal;if(!terminal.hide())return 2;
  printf("ZunoOS single-account setup\nCreates a NEW virtual disk image. Physical disks are unsupported.\nChoose three different credentials, 16-128 printable English keyboard characters each.\nUnfinished work stays in NEW.img.partial; do not boot or overwrite it.\nThe login belongs to the single ZunoOS desktop account. Keep recovery and header backup safe.\n");
  printf("Encrypted state partition: %s MiB.\n", desktop ? "6656" : "512");
  Secret disk,recovery,login;
  if(!pair("Disk unlock: ","Confirm disk unlock: ",disk)||!pair("Recovery: ","Confirm recovery: ",recovery)||!pair("Desktop password: ","Confirm desktop password: ",login)||same(disk,recovery)||same(disk,login)||same(recovery,login)){fprintf(stderr,"Setup cancelled: invalid, mismatched or reused credential. No destination created.\n");return 3;}
  fds[0]=descriptor(disk);fds[1]=descriptor(recovery);fds[2]=descriptor(login);
  for(int fd:fds)if(fd<0){for(int x:fds)if(x>=0)close(x);return 4;}
 }
 if(interrupted)return 3;
 for(int i=0;i<3;i++){if(dup2(fds[i],3+i)<0)return 4;close(fds[i]);if(fcntl(3+i,F_SETFD,0)<0)return 4;}
 char* args[]={const_cast<char*>("/usr/bin/zuno-install"),const_cast<char*>("install"),argv[1],argv[2],argv[3],argv[4],const_cast<char*>("--erase-new-virtual-disk"),desktop ? argv[6] : nullptr,nullptr};
 execv(args[0],args);perror("Installer unavailable");return 4;
}
