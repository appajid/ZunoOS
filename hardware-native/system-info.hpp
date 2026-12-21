#pragma once
#include <string>
#include <array>
#include <charconv>
#include <algorithm>
namespace zuno_system {
struct Snapshot {std::string build,arch,kernel,version,slot,update,source;unsigned long long total{},available{};};
inline bool token(const std::string&s,size_t max){return !s.empty()&&s.size()<=max&&std::all_of(s.begin(),s.end(),[](unsigned char c){return(c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='.'||c=='_'||c=='+'||c=='-';});}
inline bool decode(const std::string&s,Snapshot&result){
 result={};if(s.size()>1024||!s.starts_with("ZUNO_SYSTEM_V1\n"))return false;
 const std::array<const char*,9>keys={"build=","arch=","kernel=","version=","slot=","total_kib=","available_kib=","update=","update_source="};std::array<std::string,9>v;size_t at=std::string("ZUNO_SYSTEM_V1\n").size();
 for(size_t i=0;i<keys.size();++i){auto end=s.find('\n',at);std::string key=keys[i];if(end==std::string::npos)return false;if(s.compare(at,key.size(),key)!=0)return false;v[i]=s.substr(at+key.size(),end-at-key.size());at=end+1;}
 if(at!=s.size()||v[0]!="M14.10"||(v[1]!="aarch64"&&v[1]!="x86_64")||!token(v[2],96)||!token(v[3],32)||(v[4]!="A"&&v[4]!="B"))return false;
 unsigned long long total{},available{};auto num=[](const std::string&t,unsigned long long&out){if(t.empty()||t.size()>16||!std::all_of(t.begin(),t.end(),[](unsigned char c){return c>='0'&&c<='9';}))return false;auto r=std::from_chars(t.data(),t.data()+t.size(),out);return r.ec==std::errc{}&&r.ptr==t.data()+t.size();};
 if(!num(v[5],total)||!num(v[6],available)||total==0||total>(1ull<<50)||available>total)return false;
 bool empty=v[7]=="none"||v[7]=="unavailable";if(empty?v[8]!="-":((v[7]!="pending"&&v[7]!="ready"&&v[7]!="failed")||(v[8]!="A"&&v[8]!="B")))return false;
 result={v[0],v[1],v[2],v[3],v[4],v[7],v[8],total,available};return true;
}
}
