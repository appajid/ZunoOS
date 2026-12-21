#include "accessibility.hpp"
#include <poll.h>
#include <cstdio>
int main(){Accessibility a;bool checked=false,dirty=true;a.init("ZunoTest");while(true){a.pump();if(dirty){dirty=false;a.begin("Test frame",0,1024,768);a.label(20,30,20,"Public text");a.action(20,50,200,40,"Test toggle",[&]{checked=!checked;dirty=true;},checked,true,true);a.entry(20,120,200,40,"Password","must-not-export",true,true);a.end();}std::vector<pollfd> f;int t=a.prepare(f);int n=poll(f.data(),f.size(),t);if(n<0)return 1;a.dispatch(f,0);}}
