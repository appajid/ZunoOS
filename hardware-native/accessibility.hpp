#pragma once
#include "accessibility-sink.hpp"
#include <poll.h>
#include <memory>
#include <functional>
#include <vector>
class __attribute__((visibility("default"))) Accessibility final:public zuno::ax::Sink {
 struct Impl;std::unique_ptr<Impl> impl_;
public:
 Accessibility();~Accessibility();void shutdown();void conceal();
 void init(const std::string&);void begin(const std::string&,int,int,int);void end();
 void active(bool);
 void dispatcher(std::function<void(double,double)>);void action(double,double,double,double,const std::string&,std::function<void()>,bool=false,bool=true,bool=false);
 void label(double,double,int,const std::string&)override;
 void button(double,double,double,double,const std::string&)override;
 void choice(double,double,double,double,const std::string&,bool)override;
 void entry(double,double,double,double,const std::string&,const std::string&,bool,bool)override;
 void protect(double,double,double,double)override;void focus(double,double,double,double)override;
 int prepare(std::vector<pollfd>&);void dispatch(const std::vector<pollfd>&,size_t);void pump();
};
