#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <cerrno>
#include <string>
int main(int argc,char**argv){
 if(argc!=2)return 2;
 std::string d=argv[1];
 if(mkdir(d.c_str(),0700))return 3;
 int dir=open(d.c_str(),O_RDONLY|O_DIRECTORY);if(dir<0)return 4;
 for(const char* name:{"unlinkfail","syncfail"}){
  std::string f=d+"/"+name+".img",p=f+".partial";int fd=open(p.c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);if(fd<0)return 5;
  if(write(fd,"probe",5)!=5||fsync(fd)||fsync(dir)||link(p.c_str(),f.c_str())||fsync(dir))return 6;
  errno=0;int r=unlink(p.c_str());
  if(std::string(name)=="unlinkfail"){if(r!=-1||errno!=EACCES)return 7;}
  else {if(r)return 8;errno=0;if(fsync(dir)!=-1||errno!=EIO)return 9;}
  close(fd);
 }
 close(dir);return 0;
}
