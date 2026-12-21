#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
namespace fs=std::filesystem;
static int checks;
static void check(bool b,const char*s){if(!b){throw std::runtime_error(s);}++checks;std::cout<<"M103_PASS "<<s<<'\n';}
static std::string read(const fs::path&p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
static void panel(Desktop&d){d.key(KEY_F7,"",false);}
static int fds(){int n=0;for(int fd=0;fd<256;++fd){if(fcntl(fd,F_GETFD)>=0){++n;}}return n;}
int main(){char temp[]="/tmp/zuno-m103-XXXXXX";char*root=mkdtemp(temp);if(!root){return 2;}fs::path p=root;
 try{
  {
   Desktop d(root);check(!d.light&&!d.theme,"missing preferences default to dark and calm");check(!fs::exists(p/".color-scheme"),"reading defaults does not create state");d.click(160,16,1024,768);d.click(200,180,1024,768);check(d.page==7&&d.field==-1,"File menu opens appearance panel");
   d.key(KEY_L,"l",false);check(d.light&&read(p/".color-scheme")=="1","keyboard light mode saves exact byte");struct stat st{};stat((p/".color-scheme").c_str(),&st);check((st.st_mode&0777)==0600&&st.st_uid==getuid(),"saved color preference is private and owned by caller");
   {Desktop again(root);check(again.light,"light choice survives reconstruction");}
   d.key(KEY_D,"d",false);check(!d.light&&read(p/".color-scheme")=="0","keyboard dark choice saves exact byte");
   d.click(100,205,1024,768);check(d.light,"pointer selects light");d.click(300,205,1024,768);check(!d.light,"pointer selects dark");
   d.click(300,330,1024,768);check(d.theme&&read(p/".appearance")=="1","pointer selects dimmed wallpaper");d.click(100,330,1024,768);check(!d.theme&&read(p/".appearance")=="0","pointer selects original wallpaper");
   d.click(120,430,1024,768);check(d.launch_settings,"appearance opens existing System Settings");
   fs::create_directory(p/"nested");d.key(KEY_1,"",true);d.key(KEY_HOME,"",false);d.key(KEY_ENTER,"",false);check(d.folder_depth()==1,"entered nested folder for root-capability preference test");panel(d);d.key(KEY_L,"",false);d.click(300,330,1024,768);check(d.light&&d.theme&&!fs::exists(p/"nested/.color-scheme")&&!fs::exists(p/"nested/.appearance"),"nested appearance choices save only at personal root");
   {Desktop again(root);check(again.light&&again.theme,"both independent preferences survive reconstruction");}
   int before=fds();for(int i=0;i<40;++i){d.key(i%2?KEY_L:KEY_D,"",false);}check(fds()==before,"repeated preference writes do not leak file descriptors");
   int transient=0;for(const auto&entry:fs::directory_iterator(p)){if(entry.path().filename().string().starts_with(".zuno-pref-")){++transient;}}check(transient==0,"successful writes leave no temporary files");
  }
  auto fresh=[&](const char*n){auto q=p/n;fs::create_directory(q);return q;};
  auto outside=p/"outside";std::ofstream(outside)<<"0";
  {
   auto q=fresh("symlink");fs::create_symlink(outside,q/".color-scheme");Desktop d(q.c_str());check(!d.light,"symlink preference is not followed while loading");panel(d);d.key(KEY_L,"",false);check(!d.light&&fs::is_symlink(q/".color-scheme")&&read(outside)=="0","symlink preference write rejected without external changes");
  }
  {
   auto q=fresh("hardlink");fs::create_hard_link(outside,q/".color-scheme");Desktop d(q.c_str());panel(d);d.key(KEY_L,"",false);check(d.light&&read(outside)=="0"&&read(q/".color-scheme")=="1","atomic replace never modifies a hardlinked external inode");
  }
  {
   auto q=fresh("fifo");mkfifo((q/".color-scheme").c_str(),0600);mkfifo((q/".appearance").c_str(),0600);alarm(3);Desktop d(q.c_str());alarm(0);check(!d.light&&!d.theme,"FIFO preferences cannot block startup");panel(d);d.key(KEY_L,"",false);d.click(300,330,1024,768);check(!d.light&&!d.theme&&fs::is_fifo(q/".color-scheme"),"FIFO preferences rejected without changing active state");
  }
  {
   auto q=fresh("directory");fs::create_directory(q/".color-scheme");Desktop d(q.c_str());panel(d);d.key(KEY_L,"",false);check(!d.light&&fs::is_directory(q/".color-scheme"),"directory preference safely rejected");
  }
  for(const std::string& bytes:{std::string(),std::string("11"),std::string("X"),std::string("1\n")}){
   auto q=fresh(("invalid-"+std::to_string(checks)).c_str());std::ofstream(q/".color-scheme")<<bytes;Desktop d(q.c_str());check(!d.light,"malformed preference falls back to dark");panel(d);d.key(KEY_L,"",false);check(d.light&&read(q/".color-scheme")=="1","malformed regular preference recovers through an atomic save");
  }
  {
   auto q=fresh("collision");for(int i=1;i<=16;++i){std::ofstream(q/(".zuno-pref-"+std::to_string(getpid())+"-"+std::to_string(i)))<<"keep";}Desktop d(q.c_str());panel(d);d.key(KEY_L,"",false);check(!d.light&&!fs::exists(q/".color-scheme"),"temporary-name collisions fail within bounded retries");d.key(KEY_L,"",false);check(d.light&&read(q/(".zuno-pref-"+std::to_string(getpid())+"-1"))=="keep","later save recovers without removing unrelated collision files");
  }
  {
   Desktop d((p/"missing").c_str());panel(d);d.key(KEY_L,"",false);check(!d.light,"missing personal storage cannot create fallback preferences");
  }
  {
   auto q=fresh("render");Desktop d(q.c_str());cairo_surface_t*logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);int values[2]{};
   for(int mode=0;mode<2;++mode){panel(d);d.key(mode?KEY_L:KEY_D,"",false);cairo_surface_t*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);cairo_t*c=cairo_create(s);for(int page=0;page<8;++page){d.page=page;d.draw(c,1024,768,logo);}check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"all desktop pages render in the selected palette");cairo_surface_flush(s);unsigned pixel=reinterpret_cast<unsigned*>(cairo_image_surface_get_data(s))[550*1024+900];values[mode]=int((pixel>>16)&255)+int((pixel>>8)&255)+int(pixel&255);cairo_destroy(c);cairo_surface_destroy(s);}
   check(values[1]>values[0]+300,"light palette changes visible output brightness");cairo_surface_destroy(logo);
  }
  std::cout<<"M103_APPEARANCE_VERIFIED checks="<<checks<<'\n';fs::remove_all(p);return 0;
 }catch(const std::exception&e){std::cerr<<"M103_FAIL "<<e.what()<<'\n';fs::remove_all(p);return 1;}
}
