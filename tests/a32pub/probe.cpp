#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <cerrno>
#include <string>
int main(int argc,char**argv){if(argc!=2)return 2;std::string d=argv[1],p=d+"/published.img.partial",f=d+"/published.img";if(mkdir(d.c_str(),0700))return 3;int fd=open(p.c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);if(fd<0)return 4;if(write(fd,"probe",5)!=5||fsync(fd))return 5;int dir=open(d.c_str(),O_RDONLY|O_DIRECTORY);if(dir<0||fsync(dir))return 6;if(link(p.c_str(),f.c_str()))return 7;errno=0;if(fsync(dir)!=-1||errno!=EIO)return 8;close(dir);close(fd);return 0;}
