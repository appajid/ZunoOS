#pragma once
#include "system-info.hpp"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cerrno>
#include <cstdio>
namespace zuno_report {
enum class Result {saved,unavailable,full,failed};
inline std::string format(const zuno_system::Snapshot&s){
 std::string wire="ZUNO_SYSTEM_V1\nbuild="+s.build+"\narch="+s.arch+"\nkernel="+s.kernel+"\nversion="+s.version+"\nslot="+s.slot+"\ntotal_kib="+std::to_string(s.total)+"\navailable_kib="+std::to_string(s.available)+"\nupdate="+s.update+"\nupdate_source="+s.source+"\n";
 zuno_system::Snapshot checked;if(!zuno_system::decode(wire,checked))return {};
 return "ZunoOS System report\nProfile: "+s.build+"\nArchitecture: "+s.arch+"\nKernel: "+s.kernel+"\nSystem version: "+s.version+"\nBooted slot: "+s.slot+"\nMemory total (KiB): "+std::to_string(s.total)+"\nMemory available (KiB): "+std::to_string(s.available)+"\nLast update request: "+s.update+"\nRequest source slot: "+s.source+"\n\nValues from the last manual System refresh. Memory is a snapshot.\nThe last update request is not restart approval.\n";
}
inline Result save(int directory,const zuno_system::Snapshot&s,std::string&name){
 name.clear();auto bytes=format(s);struct stat st{};if(bytes.empty()||bytes.size()>2048||directory<0||fstat(directory,&st)<0||!S_ISDIR(st.st_mode))return Result::unavailable;
 for(unsigned i=1;i<=128;++i){
  char candidate[32];std::snprintf(candidate,sizeof candidate,"system-report-%03u.txt",i);
  int f=openat(directory,candidate,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(f<0){if(errno==EEXIST)continue;return Result::failed;}
  bool ok=fchmod(f,0600)==0;size_t at=0;
  while(ok&&at<bytes.size()){auto n=write(f,bytes.data()+at,bytes.size()-at);if(n<0&&errno==EINTR)continue;if(n<=0){ok=false;break;}at+=size_t(n);}
  if(ok)ok=fdatasync(f)==0;
  if(close(f)<0)ok=false;
  if(ok)ok=fsync(directory)==0;
  if(!ok){unlinkat(directory,candidate,0);fsync(directory);return Result::failed;}
  name=candidate;return Result::saved;
 }
 return Result::full;
}
}
