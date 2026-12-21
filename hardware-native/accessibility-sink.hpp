#pragma once
#include <string>
namespace zuno::ax {
struct Sink {
 virtual ~Sink()=default;
 virtual void label(double,double,int,const std::string&)=0;
 virtual void button(double,double,double,double,const std::string&)=0;
 virtual void choice(double,double,double,double,const std::string&,bool)=0;
 virtual void entry(double,double,double,double,const std::string&,const std::string&,bool,bool)=0;
 virtual void protect(double,double,double,double)=0;
 virtual void focus(double,double,double,double)=0;
};
inline thread_local Sink* capture=nullptr;
}
