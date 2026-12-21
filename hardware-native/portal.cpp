#include "portal.hpp"
#include "session-request.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <algorithm>
#include <array>
#include <fstream>
static constexpr char socket_path[]="/run/zuno-portal/socket";
static int connect_portal() {
 int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);if(fd<0) return -1;
 sockaddr_un addr{};addr.sun_family=AF_UNIX;std::strcpy(addr.sun_path,socket_path);
 if(connect(fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))<0){close(fd);return -1;}
 return fd;
}
Portal::Portal(bool enabled){
 if(!enabled)return;
 std::ifstream f("/var/lib/zuno-app/state");std::string tail;unsigned n=0;
 if(f>>n && n<=1000000 && !(f>>tail)){opened=n;status="Restored opens: "+std::to_string(opened)+"  Reopen requires approval";}
 std::printf("ZUNO_M5 RESTORE opened=%u grant=none\n",opened);std::fflush(stdout);
}
Portal::~Portal(){if(socket_>=0) close(socket_);}
void Portal::save(){
 int fd=open("/var/lib/zuno-app/state.tmp",O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW|O_CLOEXEC,0600);
 std::string s=std::to_string(opened)+"\n";
 if(fd<0)throw std::runtime_error("state open");
 bool okay=write(fd,s.data(),s.size())==static_cast<ssize_t>(s.size()) && fsync(fd)==0;close(fd);
 if(!okay || rename("/var/lib/zuno-app/state.tmp","/var/lib/zuno-app/state")<0)throw std::runtime_error("state commit");
 int d=open("/var/lib/zuno-app",O_DIRECTORY|O_CLOEXEC);if(d<0 || fsync(d)<0){if(d>=0)close(d);throw std::runtime_error("state directory sync");}close(d);
}
void Portal::finish(const std::string& s){if(socket_>=0)close(socket_);socket_=-1;status=s;changed=true;}
int Portal::timeout() const {if(socket_<0)return -1;return std::max(0,static_cast<int>(std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count()));}
void Portal::request(){
 if(socket_>=0)return;
 socket_=connect_portal();if(socket_<0){finish("File service unavailable");return;}
 auto wire=session_request("OPEN 1\n");if(send(socket_,wire.data(),wire.size(),MSG_NOSIGNAL)!=ssize_t(wire.size())){finish("File request failed");return;}
 fcntl(socket_,F_SETFL,fcntl(socket_,F_GETFL)|O_NONBLOCK);deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(35);
 status="Choose a file in the trusted picker";changed=true;
 std::puts("ZUNO_M5 OPEN_REQUEST");std::fflush(stdout);
}
void Portal::choose(bool accept){int fd=connect_portal();if(fd<0)throw std::runtime_error("picker connection");auto wire=session_request(accept?"SELECT welcome.txt\n":"CANCEL\n");const char* s=wire.c_str();if(send(fd,s,std::strlen(s),MSG_NOSIGNAL)!=static_cast<ssize_t>(std::strlen(s))){close(fd);throw std::runtime_error("picker send");}close(fd);std::printf("ZUNO_M5 PICKER_CHOICE accept=%d uid=%u\n",accept,getuid());std::fflush(stdout);}
void Portal::pump(){
 if(socket_<0)return;
 if(timeout()==0){finish("File request timed out");return;}
 char code=0;alignas(cmsghdr) std::array<char,CMSG_SPACE(sizeof(int)*4)> control{};iovec io{&code,1};msghdr m{};m.msg_iov=&io;m.msg_iovlen=1;m.msg_control=control.data();m.msg_controllen=control.size();
 auto n=recvmsg(socket_,&m,MSG_DONTWAIT|MSG_CMSG_CLOEXEC);
 if(n<0 && (errno==EAGAIN || errno==EWOULDBLOCK))return;
 std::array<int,4> received{-1,-1,-1,-1};unsigned count=0;
 for(auto* c=CMSG_FIRSTHDR(&m);n>0 && c;c=CMSG_NXTHDR(&m,c))if(c->cmsg_level==SOL_SOCKET && c->cmsg_type==SCM_RIGHTS){size_t bytes=c->cmsg_len-CMSG_LEN(0);for(size_t i=0;i+sizeof(int)<=bytes;i+=sizeof(int)){int f;std::memcpy(&f,CMSG_DATA(c)+i,sizeof(f));if(count<received.size())received[count++]=f;else close(f);}}
 if(n!=1 || code!='F' || count!=1 || m.msg_flags&(MSG_CTRUNC|MSG_TRUNC)){for(auto f:received)if(f>=0)close(f);finish(code=='C'?"File selection cancelled":"No file granted");std::puts("ZUNO_M5 NO_GRANT");std::fflush(stdout);return;}
 int fd=received[0];struct stat st{};int mode=fcntl(fd,F_GETFL);if(mode<0 || (mode&O_ACCMODE)!=O_RDONLY || fstat(fd,&st)<0 || !S_ISREG(st.st_mode) || st.st_size<0 || st.st_size>65536){close(fd);finish("Invalid file grant");return;}
 std::array<char,81> buf{};auto len=read(fd,buf.data(),80);errno=0;bool readonly=write(fd,"x",1)==-1 && errno==EBADF;close(fd);
 if(len<=0 || !readonly){finish("File read failed");return;}
 for(int i=0;i<len;++i)if(buf[i]<32 || buf[i]>126)buf[i]=' ';
 if(opened>=1000000)throw std::runtime_error("open counter exhausted");
 ++opened;save();
 finish(std::string(buf.data(),static_cast<size_t>(len)));std::printf("ZUNO_M5 FILE_READ opened=%u bytes=%zd readonly=1 fd_closed=1\n",opened,len);std::fflush(stdout);
 for(const char* path:{"/var/lib/zuno-documents/welcome.txt","/var/lib/zuno-documents/private.txt","/var/lib/zuno-documents/link.txt"}){errno=0;int outside=open(path,O_RDONLY|O_CLOEXEC);int e=errno;if(outside>=0){close(outside);throw std::runtime_error("outside grant readable");}if(e!=EACCES && e!=EPERM)throw std::runtime_error("unexpected denial errno");std::printf("ZUNO_M5 OUTSIDE_DENIED path=%s errno=%d\n",path,e);}std::fflush(stdout);
}
