#include "system-report.hpp"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <cstring>
static void ck(bool v,const char*s){if(!v)throw std::runtime_error(s);std::cout<<"M1410_REPORT_PASS "<<s<<'\n';}
static std::string read(const std::filesystem::path&p){std::ifstream f(p,std::ios::binary);return std::string(std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>());}
int main(){namespace fs=std::filesystem;using zuno_report::Result;char pattern[]="/tmp/m1410-report-XXXXXX";auto tmp=mkdtemp(pattern);ck(tmp,"isolated directory");fs::path root=tmp;int d=open(tmp,O_RDONLY|O_DIRECTORY|O_CLOEXEC);ck(d>=0,"directory descriptor");
 zuno_system::Snapshot s{"M14.10","aarch64","7.3.4-zuno-m12","v1","A","none","-",1024,512};std::string name;
 ck(zuno_report::save(d,s,name)==Result::saved&&name=="system-report-001.txt","first export");auto text=read(root/name);ck(text==zuno_report::format(s)&&text.size()<2048&&text.find("Memory available (KiB): 512")!=std::string::npos,"exact bounded contents");struct stat st{};ck(fstatat(d,name.c_str(),&st,AT_SYMLINK_NOFOLLOW)==0&&S_ISREG(st.st_mode)&&(st.st_mode&0777)==0600&&st.st_uid==getuid(),"private regular file");
 fs::create_symlink("system-report-001.txt",root/"system-report-002.txt");fs::create_directory(root/"system-report-003.txt");ck(zuno_report::save(d,s,name)==Result::saved&&name=="system-report-004.txt","existing files symlinks and directories skipped");ck(read(root/"system-report-001.txt")==text,"original untouched");
 auto bad=s;bad.kernel="secret\nInjected: value";ck(zuno_report::save(d,bad,name)==Result::unavailable&&name.empty(),"invalid snapshot refused");ck(!fs::exists(root/"system-report-005.txt"),"invalid export creates nothing");ck(zuno_report::save(-1,s,name)==Result::unavailable,"missing location refused");
 for(unsigned i=5;i<=128;++i){char file[32];std::snprintf(file,sizeof file,"system-report-%03u.txt",i);std::ofstream(root/file)<<"keep";}
 ck(zuno_report::save(d,s,name)==Result::full&&name.empty(),"bounded exhaustion refused");ck(read(root/"system-report-128.txt")=="keep","exhaustion preserves content");close(d);fs::remove_all(root);std::cout<<"M1410_REPORT_TEST_PASS\n";
}
