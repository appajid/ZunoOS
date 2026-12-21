#include "auth.hpp"
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <cstring>
#include <cerrno>
Auth::~Auth(){disconnect();}
void Auth::disconnect(){if(socket_>=0)close(socket_);socket_=-1;waiting_=false;reply_.clear();}
void Auth::finish(bool ok){if(locking_){locking_=false;waiting_=false;reply_.clear();if(!ok){lost=true;logged_in=false;disconnect();}return;}waiting_=false;reply_.clear();success=ok;done=true;if(ok)logged_in=true;else if(!logged_in)disconnect();}
int Auth::timeout()const{if(!waiting_)return -1;auto n=std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count();return n>0?int(n):0;}
bool Auth::send_command(const std::string& s){return socket_>=0&&send(socket_,s.data(),s.size(),MSG_NOSIGNAL)==ssize_t(s.size());}
void Auth::start(std::string&password){
 if(waiting_)return;
 done=false;success=false;reply_.clear();
 if(!logged_in){disconnect();socket_=socket(AF_UNIX,SOCK_STREAM|SOCK_NONBLOCK|SOCK_CLOEXEC,0);sockaddr_un a{};a.sun_family=AF_UNIX;strcpy(a.sun_path,"/run/zuno-login/socket");if(socket_<0||connect(socket_,reinterpret_cast<sockaddr*>(&a),sizeof a)<0){finish(false);explicit_bzero(password.data(),password.size());password.clear();return;}}
 std::string request=logged_in?"UNLOCK\n":"BEGIN 1\n";request+=password;request+='\n';
 bool sent=send_command(request);explicit_bzero(request.data(),request.size());explicit_bzero(password.data(),password.size());password.clear();
 waiting_=sent;deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(30);if(!sent){lost=logged_in;logged_in=false;disconnect();done=true;}
}
void Auth::lock(){if(!logged_in||waiting_)return;if(!send_command("LOCK\n")){lost=true;logged_in=false;disconnect();return;}locking_=true;waiting_=true;reply_.clear();deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(7);}
void Auth::logout(){send_command("END\n");logged_in=false;disconnect();}
void Auth::pump(){
 if(socket_<0)return;
 if(waiting_&&timeout()==0){lost=logged_in;logged_in=false;disconnect();done=true;success=false;return;}
 char b[32];auto n=recv(socket_,b,sizeof b,MSG_DONTWAIT);
 if(n>0){if(!waiting_){lost=true;logged_in=false;disconnect();return;}reply_.append(b,size_t(n));if(reply_.find('\n')!=std::string::npos||reply_.size()>8)finish(reply_=="OK\n");}
 else if(n==0||(n<0&&errno!=EAGAIN&&errno!=EINTR)){lost=logged_in;logged_in=false;disconnect();done=true;success=false;}
}
