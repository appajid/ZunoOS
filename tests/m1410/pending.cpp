#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <stdexcept>
#include <iostream>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
static void ck(bool b,const char*m){if(!b)throw std::runtime_error(m);std::cout<<"M1410_PENDING_PASS "<<m<<'\n';}
int main(){namespace fs=std::filesystem;char tmp[]="/tmp/m1410-pending-XXXXXX";auto root=mkdtemp(tmp);ck(root,"private test directory");auto path=std::string(root)+"/socket";int server=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,path.c_str());ck(bind(server,(sockaddr*)&a,sizeof a)==0&&listen(server,4)==0,"mock broker");
 {Desktop d(root,path.c_str());d.page=1;d.editor="private unsaved text";d.name="private-draft.txt";d.key(KEY_F12,"",false);int c=accept(server,nullptr,nullptr);char b[32];read(c,b,sizeof b);d.key(KEY_S,"",false);ck(d.status=="Refresh valid System details before saving"&&!fs::exists(std::string(root)+"/system-report-001.txt"),"pending request cannot save");std::string reply="OK\nZUNO_SYSTEM_V1\nbuild=M14.10\narch=x86_64\nkernel=7.3.4-zuno-m12\nversion=v1\nslot=A\ntotal_kib=1024\navailable_kib=512\nupdate=none\nupdate_source=-\n\n";send(c,reply.data(),reply.size(),MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();d.key(KEY_S,"",false);ck(d.status=="Saved in Personal: system-report-001.txt","completed snapshot saves");d.key(KEY_R,"",false);c=accept(server,nullptr,nullptr);read(c,b,sizeof b);d.key(KEY_S,"",false);ck(!fs::exists(std::string(root)+"/system-report-002.txt"),"refresh pending cannot reuse stale values");send(c,"ERR\nUnavailable\n",16,MSG_NOSIGNAL);close(c);for(int i=0;i<10&&d.fd()>=0;++i)d.pump();d.key(KEY_S,"",false);ck(!fs::exists(std::string(root)+"/system-report-002.txt"),"failed refresh cannot save");ck(d.editor=="private unsaved text"&&d.name=="private-draft.txt","all report attempts preserve draft");}
 close(server);fs::remove_all(root);std::cout<<"M1410_PENDING_TEST_PASS\n";
}
