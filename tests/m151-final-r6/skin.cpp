#include "skin.hpp"
#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
#include <sys/wait.h>
namespace fs=std::filesystem;
static void check(bool v,const char*n){if(!v)throw std::runtime_error(n);std::cout<<"M151_PASS "<<n<<'\n';}
int main(){char t[]="/tmp/zuno-skin-XXXXXX";if(!mkdtemp(t))return 2;fs::path root=t;
 try{
  for(bool bright:{false,true}){const auto&p=zuno_skin::palette(bright);for(auto bg:{p.background,p.surface,p.raised,p.button,p.selected}){check(zuno_skin::contrast(p.text,bg)>=4.5,"normal text contrast >=4.5");check(zuno_skin::contrast(p.muted,bg)>=4.5,"secondary text contrast >=4.5");}}
  auto path=root/"appearance";auto make=[&](const std::string&v,mode_t m=0640){fs::remove(path);std::ofstream(path,std::ios::binary)<<v;chmod(path.c_str(),m);};auto read=[&]{return zuno_skin::read_light(path.c_str(),getuid(),getgid());};auto write=[&](bool v){return zuno_skin::publish(v,path.c_str(),getuid(),getgid());};
  check(!read()&&!write(true),"missing capsule does not create fallback");make("0");check(!read()&&write(true)&&read(),"private runtime capsule publishes light");check(write(false)&&!read(),"capsule publishes dark");
  make("X");check(!read(),"invalid byte defaults dark");for(auto value:{"","11","1\n"}){make(value);check(!read()&&!write(true),"invalid length refused");}
  make("1",0600);check(!read()&&!write(false),"unexpected mode refused");make("1");check(!zuno_skin::read_light(path.c_str(),getuid()+1,getgid()),"wrong owner refused");check(!zuno_skin::publish(false,path.c_str(),getuid(),getgid()+1),"wrong group refused");
  auto original=root/"original";fs::rename(path,original);fs::create_symlink(original,path);check(!read()&&!write(false),"symlink not followed");fs::remove(path);fs::create_hard_link(original,path);check(!read()&&!write(false),"hard links refused");fs::remove(path);mkfifo(path.c_str(),0640);alarm(3);check(!read()&&!write(false),"FIFO does not block");alarm(0);fs::remove(path);fs::create_directory(path);check(!read()&&!write(false),"directory refused");fs::remove_all(path);
  auto shared=root/"shared";fs::create_directory(shared);chmod(root.c_str(),0711);chmod(shared.c_str(),0750);chown(shared.c_str(),zuno_skin::session_uid,zuno_skin::app_group);auto published=shared/"appearance";std::ofstream(published)<<"1";chmod(published.c_str(),0640);chown(published.c_str(),zuno_skin::session_uid,zuno_skin::app_group);
  pid_t child=fork();check(child>=0,"permission test fork");if(child==0){if(setgid(zuno_skin::app_group)||setuid(zuno_skin::app_uid))_exit(2);bool readable=zuno_skin::read_light(published.c_str());bool denied=!zuno_skin::publish(false,published.c_str());_exit(readable&&denied?0:3);}int status{};check(waitpid(child,&status,0)==child&&WIFEXITED(status)&&WEXITSTATUS(status)==0,"actual app UID reads colour but cannot write capsule");chmod(root.c_str(),0700);
  for(int id=0;id<7;++id){auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,64,64);auto*c=cairo_create(s);cairo_set_source_rgb(c,1,1,1);cairo_paint(c);cairo_move_to(c,1,63);zuno_skin::icon(c,id,16,0,32,{0,0,0});cairo_surface_flush(s);auto*px=reinterpret_cast<unsigned*>(cairo_image_surface_get_data(s));bool clean=true;for(int y=0;y<64;++y)for(int x=0;x<64;++x)if((x<16||x>48||y>32)&&px[y*64+x]!=0xffffffff)clean=false;check(clean,"icon path never connects to a previous control");cairo_destroy(c);cairo_surface_destroy(s);}
  for(auto fill:zuno_skin::icon_colours)check(zuno_skin::contrast({1,1,1},fill)>=3,"colourful icon glyph contrast >=3");
  auto*actual=zuno_skin::load_wallpaper("/usr/share/zunoos/branding/wallpaper.png");check(actual&&cairo_image_surface_get_width(actual)==1280&&cairo_image_surface_get_height(actual)==720,"bounded supplied wallpaper loads");cairo_surface_destroy(actual);
  auto bad=root/"bad.png";std::ofstream(bad)<<"bad";check(!zuno_skin::load_wallpaper(bad.c_str()),"invalid PNG rejected");fs::resize_file(bad,1024*1024+1);check(!zuno_skin::load_wallpaper(bad.c_str()),"oversized asset rejected before decoding");fs::remove(bad);fs::create_symlink("/usr/share/zunoos/branding/wallpaper.png",bad);check(!zuno_skin::load_wallpaper(bad.c_str()),"wallpaper symlink rejected");fs::remove(bad);mkfifo(bad.c_str(),0600);alarm(3);check(!zuno_skin::load_wallpaper(bad.c_str()),"wallpaper FIFO cannot block");alarm(0);fs::remove(bad);
  auto logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);
  for(bool bright:{false,true})for(bool purple:{false,true})for(auto wh:std::vector<std::pair<int,int>>{{1024,768},{800,680}}){Desktop d(root.c_str());d.light=bright;d.theme=purple;auto surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,wh.first,wh.second);auto*c=cairo_create(surface);for(int page:{0,1,2,3,4,5,6,7,8,9,10,11,12,13,15}){d.page=page;d.draw(c,wh.first,wh.second,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"all pages render at both supported sizes and skins");}cairo_destroy(c);cairo_surface_destroy(surface);}
  for(bool bright:{false,true}){Desktop d(root.c_str());d.light=bright;d.volume=100;d.page=3;auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto*c=cairo_create(s);d.draw(c,1024,768,logo);cairo_surface_flush(s);unsigned pixel=reinterpret_cast<unsigned*>(cairo_image_surface_get_data(s))[190*1024+100];zuno_skin::Colour fill{double((pixel>>16)&255)/255,double((pixel>>8)&255)/255,double(pixel&255)/255};check(zuno_skin::contrast(zuno_skin::palette(bright).text,fill)>=4.5,"actual full-volume bar text contrast >=4.5");cairo_destroy(c);cairo_surface_destroy(s);}
  cairo_surface_destroy(logo);fs::remove_all(root);std::cout<<"M151_SKIN_VERIFIED\n";return 0;
 }catch(const std::exception&e){std::cerr<<"M151_FAIL "<<e.what()<<'\n';fs::remove_all(root);return 1;}
}
