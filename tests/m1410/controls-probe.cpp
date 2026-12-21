#include "system-info.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cerrno>
#include <cstring>
#include <cstdio>
#include <string>
#include <stdexcept>
static std::string call(const char*request,bool deny_fs=false){int f=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);if(f<0)throw std::runtime_error("socket");sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-controls/socket");if(connect(f,(sockaddr*)&a,sizeof a)<0){int e=errno;close(f);if(deny_fs&&e==EACCES)return "FS_DENIED";throw std::runtime_error("connect");}timeval t{3,0};setsockopt(f,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t);setsockopt(f,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t);if(getuid()!=0&&send(f,request,strlen(request),MSG_NOSIGNAL)!=ssize_t(strlen(request)))throw std::runtime_error("send");std::string s;char b[2048];ssize_t n;while((n=read(f,b,sizeof b))>0){s.append(b,n);if(s.size()>2048)throw std::runtime_error("size");}close(f);if(n<0)throw std::runtime_error("timeout/transport is not denial");return s;}
int main(){try{auto uid=getuid();if(uid==993){if(call("SYSTEM\n",true)!="FS_DENIED")return 2;puts("M1410_CONTROLS_APP_FS_DENIED");return 0;}if(uid==0){if(call("SYSTEM\n")!="ERR\nAccess denied\n")return 3;puts("M1410_CONTROLS_ROOT_PEER_DENIED");return 0;}if(uid!=996)return 4;
 auto s=call("SYSTEM\n");if(!s.starts_with("OK\n")||s.back()!='\n')return 5;auto body=s.substr(3);body.pop_back();zuno_system::Snapshot snapshot;if(!zuno_system::decode(body,snapshot))return 6;
 for(auto request:{"SYSTEM\textra\n","SYSTEM\t../../etc/shadow\n"})if(call(request)!="ERR\nRequest rejected\n")return 7;
 printf("M1410_CONTROLS_ALLOWED arch=%s slot=%s version=%s update=%s source=%s\n",snapshot.arch.c_str(),snapshot.slot.c_str(),snapshot.version.c_str(),snapshot.update.c_str(),snapshot.source.c_str());return 0;
 }catch(const std::exception&e){fprintf(stderr,"M1410_PROBE_FAILED %s\n",e.what());return 1;}}
