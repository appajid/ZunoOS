#pragma once
#include <algorithm>
#include <string>
#include <vector>
namespace zuno_recent {
inline constexpr size_t limit=8,path_limit=2048,max_bytes=6+limit*(path_limit+2);
inline bool valid_path(const std::string& path){
 if(path.empty()||path.size()>path_limit){return false;}
 size_t at=0,parts=0;
 while(at<path.size()){
  size_t end=path.find('/',at);if(end==std::string::npos){end=path.size();}
  size_t length=end-at;
  if(length==0||length>255||path[at]=='.'||++parts>33){return false;}
  for(size_t i=at;i<end;++i){unsigned char c=path[i];if(c<32||c==127){return false;}}
  if(end==path.size()){return true;}
  at=end+1;
 }
 return false;
}
inline bool encode(const std::vector<std::string>& paths,std::string& bytes){
 if(paths.size()>limit){return false;}
 bytes="ZREC1";bytes+=char(paths.size());
 for(size_t i=0;i<paths.size();++i){
  const auto&p=paths[i];if(!valid_path(p)||std::find(paths.begin(),paths.begin()+i,p)!=paths.begin()+i){return false;}
  bytes+=char(p.size()&255);bytes+=char(p.size()>>8);bytes+=p;
 }
 return bytes.size()<=max_bytes;
}
inline bool decode(const std::string& bytes,std::vector<std::string>& paths){
 paths.clear();if(bytes.size()<6||bytes.size()>max_bytes||bytes.compare(0,5,"ZREC1")!=0){return false;}
 unsigned count=static_cast<unsigned char>(bytes[5]);if(count>limit){return false;}
 size_t at=6;std::vector<std::string> parsed;
 for(unsigned i=0;i<count;++i){
  if(at+2>bytes.size()){return false;}
  size_t n=static_cast<unsigned char>(bytes[at])|(size_t(static_cast<unsigned char>(bytes[at+1]))<<8);at+=2;
  if(n>path_limit||at+n>bytes.size()){return false;}
  std::string p=bytes.substr(at,n);at+=n;
  if(!valid_path(p)||std::find(parsed.begin(),parsed.end(),p)!=parsed.end()){return false;}
  parsed.push_back(p);
 }
 if(at!=bytes.size()){return false;}
 paths=std::move(parsed);return true;
}
}
