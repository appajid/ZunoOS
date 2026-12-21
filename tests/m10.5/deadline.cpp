#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
#include <chrono>
#include <thread>
#include <filesystem>
#include <iostream>
int main(){char tmp[]="/tmp/zuno-m105-deadline-XXXXXX";auto root=mkdtemp(tmp);if(!root)return 2;std::string path=std::string(root)+"/socket";int s=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,path.c_str());if(s<0||bind(s,reinterpret_cast<sockaddr*>(&a),sizeof a)||listen(s,1))return 3;alarm(85);int result=1;
{Desktop d(root,path.c_str());auto begin=std::chrono::steady_clock::now();d.key(KEY_F5,"",false);int c=accept4(s,nullptr,nullptr,SOCK_CLOEXEC);char buf[32]{};if(c<0||read(c,buf,sizeof buf)!=7)return 4;
// A peer that always supplies another byte must not extend the fixed deadline.
for(int i=0;i<370&&d.fd()>=0;++i){if(send(c,"x",1,MSG_NOSIGNAL)!=1)break;d.pump();std::this_thread::sleep_for(std::chrono::milliseconds(200));}
auto elapsed=std::chrono::duration<double>(std::chrono::steady_clock::now()-begin).count();bool ok=d.fd()<0&&d.timeout()==-1&&!d.quick_valid&&d.status=="Operation timed out"&&elapsed>=69&&elapsed<76;close(c);std::cout<<"M105_DEADLINE_"<<(ok?"VERIFIED":"FAILED")<<" elapsed_s="<<elapsed<<"\n";result=ok?0:1;}
close(s);std::filesystem::remove_all(root);return result;}
