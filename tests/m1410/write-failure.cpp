#include "system-report.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/resource.h>
#include <signal.h>
int main(){namespace fs=std::filesystem;char tmp[]="/tmp/m1410-write-fail-XXXXXX";auto dir=mkdtemp(tmp);if(!dir)throw std::runtime_error("temp directory");int fd=open(dir,O_RDONLY|O_DIRECTORY|O_CLOEXEC);if(fd<0)throw std::runtime_error("directory");auto old=fs::path(dir)/"keep.txt";std::ofstream(old)<<"untouched";
 struct rlimit before{};if(getrlimit(RLIMIT_FSIZE,&before)!=0)throw std::runtime_error("getrlimit");struct sigaction action{},previous{};action.sa_handler=SIG_IGN;sigemptyset(&action.sa_mask);if(sigaction(SIGXFSZ,&action,&previous)!=0)throw std::runtime_error("sigaction");auto limit=before;limit.rlim_cur=64;if(setrlimit(RLIMIT_FSIZE,&limit)!=0)throw std::runtime_error("setrlimit");
 zuno_system::Snapshot s{"M14.10","x86_64","7.3.4-zuno-m12","v1","A","none","-",1024,512};std::string name;auto result=zuno_report::save(fd,s,name);
 bool restored=setrlimit(RLIMIT_FSIZE,&before)==0&&sigaction(SIGXFSZ,&previous,nullptr)==0;
 if(!restored||result!=zuno_report::Result::failed||!name.empty()||fs::exists(fs::path(dir)/"system-report-001.txt")||fs::file_size(old)!=9)throw std::runtime_error("partial export cleanup failed");
 close(fd);fs::remove_all(dir);std::cout<<"M1410_REAL_PARTIAL_WRITE_CLEANUP_VERIFIED\n";
}
