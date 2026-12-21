#pragma once
#include "input-layouts.hpp"
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <fcntl.h>
#include <unistd.h>
#include <cstring>
#include <cerrno>
#include <cstdio>
#include <chrono>
#include <string>
#include <algorithm>
namespace zuno_input {
class Client {
 int socket_{-1};std::chrono::steady_clock::time_point deadline_{};
 void close_socket(){if(socket_>=0)close(socket_);socket_=-1;}
public:
 bool available{},changed{};int selected{};std::string status="Keyboard service unavailable";
 ~Client(){close_socket();}int fd()const{return socket_;}
 int timeout()const{return socket_<0?-1:std::max(0,int(std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count()));}
 void request(int id=-1,const char*path="/run/zuno/keyboard.sock"){
  if(socket_>=0){return;}if(id>=count||id<-1){return;}changed=true;available=false;status="Keyboard service unavailable";struct stat st{};
  if(lstat(path,&st)||!S_ISSOCK(st.st_mode)||st.st_uid!=996||(st.st_mode&0777)!=0600||st.st_nlink!=1||strlen(path)>=sizeof(sockaddr_un{}.sun_path))return;
  socket_=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0);if(socket_<0)return;sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,path);
  ucred cred{};socklen_t len=sizeof cred;
  if(connect(socket_,reinterpret_cast<sockaddr*>(&a),sizeof a)||getsockopt(socket_,SOL_SOCKET,SO_PEERCRED,&cred,&len)||len!=sizeof cred||cred.uid!=996){close_socket();return;}
  char command[]={'S',char('0'+std::max(id,0))};if(id<0)command[0]='G';int n=id<0?1:2;
  if(send(socket_,command,n,MSG_NOSIGNAL)!=n){close_socket();return;}deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(3);status="Reading keyboard selection...";
 }
 void pump(){if(socket_<0)return;char b[32]{};ssize_t n=recv(socket_,b,sizeof b,MSG_DONTWAIT|MSG_TRUNC);if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK)&&timeout()>0)return;
  bool ok=n==5&&b[0]=='O'&&b[1]=='K'&&b[2]=='\t'&&b[3]>='0'&&b[3]<'0'+count&&b[4]=='\n';
  bool warn=n==7&&std::memcmp(b,"WARN\t",5)==0&&b[5]>='0'&&b[5]<'0'+count&&b[6]=='\n';
  available=ok||warn;if(available){selected=b[ok?3:5]-'0';status=warn?"Selected; saving could not be confirmed":"Keyboard selection saved";}else status="Keyboard service unavailable; refresh to check";
  changed=true;close_socket();std::printf("ZUNO_INPUT_REPLY ok=%d selected=%d durable=%d\n",available,selected,ok);std::fflush(stdout);
 }
};
}
