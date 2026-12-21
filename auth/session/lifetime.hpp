#pragma once
namespace zuno_session {
enum class State { idle, active, locked, ended };
struct Backend {
 virtual int start()=0; virtual int authenticate()=0; virtual int account()=0;
 virtual int reauthenticate()=0;
 virtual int credentials(bool establish)=0; virtual int session(bool open)=0;
 virtual int finish(int status)=0; virtual ~Backend()=default;
};
// The handle belongs to one connection, not to each lock/unlock transaction.
class Lifetime {
 Backend& backend_; State state_{State::idle};
 bool handle_{},credentials_attempted_{},session_attempted_{};
 int status_{};bool clean_{true};
public:
 explicit Lifetime(Backend& b):backend_(b){}
 Lifetime(const Lifetime&)=delete; Lifetime& operator=(const Lifetime&)=delete;
 ~Lifetime(){end();}
 State state()const{return state_;}
 bool begin(){
  if(state_!=State::idle)return false;
  status_=backend_.start();handle_=status_==0;
  if(!status_)status_=backend_.authenticate();
  if(!status_)status_=backend_.account();
  if(!status_){credentials_attempted_=true;status_=backend_.credentials(true);}
  if(!status_){session_attempted_=true;status_=backend_.session(true);}
  if(status_){end();return false;}
  state_=State::active;return true;
 }
 bool lock(){if(state_!=State::active&&state_!=State::locked)return false;state_=State::locked;return true;}
 bool unlock(){
  if(state_!=State::locked)return false;
  const int checked=backend_.reauthenticate();
  if(checked)return false;
  state_=State::active;return true;
 }
 bool end(){
  bool clean=clean_;
  // PAM stacks can partially establish credentials or sessions before failing.
  if(session_attempted_){session_attempted_=false;int s=backend_.session(false);if(s){clean=false;if(!status_)status_=s;}}
  if(credentials_attempted_){credentials_attempted_=false;int s=backend_.credentials(false);if(s){clean=false;if(!status_)status_=s;}}
  if(handle_){handle_=false;if(backend_.finish(status_))clean=false;}
  state_=State::ended;clean_=clean;return clean;
 }
};
}
