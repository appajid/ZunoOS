#include "lifetime.hpp"
#include <cassert>
#include <vector>
#include <cstdio>
struct Fake:zuno_session::Backend{
 int fail{},step{},end_status{-1};std::vector<int> calls;
 int call(int n){calls.push_back(n);++step;return step==fail?1:0;}
 int start()override{return call(1);}int authenticate()override{return call(2);}
 int reauthenticate()override{int s=authenticate();return s?s:account();}
 int account()override{return call(3);}int credentials(bool up)override{return call(up?4:7);}
 int session(bool up)override{return call(up?5:6);}int finish(int status)override{end_status=status;return call(8);}
};
int main(){
 using namespace zuno_session;
 for(int failure=1;failure<=5;++failure){Fake b;b.fail=failure;{Lifetime l(b);assert(!l.begin());assert(l.state()==State::ended);assert(l.end());}
  if(failure==4)assert((b.calls==std::vector<int>{1,2,3,4,7,8}));
  if(failure==5)assert((b.calls==std::vector<int>{1,2,3,4,5,6,7,8}));
 }
 Fake b;{Lifetime l(b);assert(!l.unlock());assert(!l.lock());assert(l.begin());assert(!l.begin());assert(l.lock());assert(l.lock());b.fail=b.step+1;assert(!l.unlock());assert(l.state()==State::locked);b.fail=0;assert(l.unlock());assert(l.state()==State::active);assert(l.end());assert(l.end());assert(!l.begin());}
 assert((b.calls==std::vector<int>{1,2,3,4,5,2,2,3,6,7,8}));
 for(int failure=6;failure<=8;++failure){Fake f;f.fail=failure;Lifetime l(f);assert(l.begin());assert(!l.end());assert(!l.end());assert(f.calls.back()==8);}
 Fake isolated;{Lifetime l(isolated);assert(l.begin());assert(l.lock());isolated.fail=isolated.step+1;assert(!l.unlock());assert(l.end());}assert(isolated.end_status==0);
 Fake eof;{Lifetime l(eof);assert(l.begin());}assert((eof.calls==std::vector<int>{1,2,3,4,5,6,7,8}));
 puts("A2_LIFETIME_UNIT_PASS");
}
