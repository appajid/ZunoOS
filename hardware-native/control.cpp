#include "control.hpp"
#include "session-request.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <algorithm>
#include <cstring>
#include <cstdio>
#include <cerrno>
Control::~Control(){if(socket_>=0)close(socket_);}
void Control::finish(const std::string& s){if(socket_>=0)close(socket_);socket_=-1;status=s;changed=true;}
int Control::timeout() const {return socket_<0 ? -1 : std::max(0,static_cast<int>(std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count()));}
void Control::request(bool launch){
 if(socket_>=0)return;
 socket_=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
 sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,"/run/zuno-portal/socket");
 if(socket_<0 || connect(socket_,reinterpret_cast<sockaddr*>(&a),sizeof(a))<0){finish("Application service unavailable");return;}
 auto wire=session_request(launch?"LAUNCH 1\n":"STOP 1\n");const char* req=wire.c_str();auto len=wire.size();
 if(send(socket_,req,len,MSG_NOSIGNAL)!=static_cast<ssize_t>(len)){finish("Request failed");return;}
 deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(5);status=launch?"Opening Settings":"Closing Settings";changed=true;
 std::printf("ZUNO_M8 SHELL_REQUEST action=%s\n",launch?"launch":"stop");std::fflush(stdout);
}
void Control::pump(){
 if(socket_<0)return;
 if(timeout()==0){finish("Application request timed out");return;}
 char c{};auto n=recv(socket_,&c,1,MSG_DONTWAIT);
 if(n<0 && (errno==EAGAIN || errno==EWOULDBLOCK))return;
 bool okay=n==1 && c=='A';finish(okay?"Ready  Alt Tab switches windows":"Application request failed");
 std::printf("ZUNO_M8 SHELL_REPLY ok=%d\n",okay);std::fflush(stdout);
}
