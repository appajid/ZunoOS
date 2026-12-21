#include <sys/socket.h>
#include <sys/un.h>
#include <arpa/inet.h>
#include <unistd.h>
#include <fstream>
#include <string>
#include <cstdio>
#include <cstring>
int main(int argc,char**argv){
 if(argc==3&&!strcmp(argv[1],"ctl")){int f=socket(AF_UNIX,SOCK_STREAM,0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-controls/socket");if(connect(f,(sockaddr*)&a,sizeof a))return 1;std::string s=std::string(argv[2])+"\n";if(write(f,s.data(),s.size())!=(ssize_t)s.size())return 2;char b[2048];std::string r;ssize_t n;while((n=read(f,b,sizeof b))>0)r.append(b,n);close(f);fwrite(r.data(),1,r.size(),stdout);return r.starts_with("OK\n")?0:3;}
 if(argc!=3||strcmp(argv[1],"serve"))return 64;
 std::ifstream input(argv[2],std::ios::binary);std::string body((std::istreambuf_iterator<char>(input)),{});if(body.empty())return 1;
 int f=socket(AF_INET,SOCK_STREAM,0),yes=1;setsockopt(f,SOL_SOCKET,SO_REUSEADDR,&yes,sizeof yes);sockaddr_in a{};a.sin_family=AF_INET;a.sin_port=htons(8080);a.sin_addr.s_addr=htonl(INADDR_ANY);if(bind(f,(sockaddr*)&a,sizeof a)||listen(f,8))return 2;
 for(;;){int c=accept(f,nullptr,nullptr);if(c<0)continue;timeval tv{2,0};setsockopt(c,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);char b[1024]{};auto n=read(c,b,sizeof b-1);bool ok=n>0&&std::string(b,n).starts_with("GET /network-test.bin ");std::string data=ok?body:"Not found";std::string response=std::string(ok?"HTTP/1.1 200 OK\r\n":"HTTP/1.1 404 Not Found\r\n")+"Connection: close\r\nContent-Length: "+std::to_string(data.size())+"\r\n\r\n"+data;size_t off=0;while(off<response.size()){auto k=send(c,response.data()+off,response.size()-off,MSG_NOSIGNAL);if(k<=0)break;off+=k;}close(c);}
}
