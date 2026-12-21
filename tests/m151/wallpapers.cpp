#include "desktop.hpp"
#include "wallpapers.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <sys/stat.h>
#include <unistd.h>
static void check(bool value,const char*reason){if(!value)throw std::runtime_error(reason);}
int main(int argc,char**argv){if(argc!=2)return 64;char tmp[]="/tmp/zuno-wallpapers-XXXXXX";check(mkdtemp(tmp),"temp");std::filesystem::path root(tmp);auto*logo=cairo_image_surface_create_from_png("/usr/share/zunoos/branding/symbol.png");try{
 for(int i=0;i<10;++i){auto*full=zuno_wallpapers::selected(i);check(full&&cairo_image_surface_get_width(full)==1280,"full asset");auto*thumb=zuno_wallpapers::thumbnail(i);check(thumb&&cairo_image_surface_get_height(thumb)==90,"thumbnail");check(zuno_wallpapers::cache().id==i,"single current cache");}
 {Desktop d(tmp);check(d.wallpaper_id()==0,"default");d.key(KEY_F6,"",false);check(d.page==13,"open gallery");for(int i=0;i<10;++i){d.click(45+(i%5)*184,180+(i/5)*156,1024,768);check(d.wallpaper_id()==i,"mouse apply");struct stat st{};check(stat((root/".wallpaper").c_str(),&st)==0&&(st.st_mode&0777)==0600&&st.st_size==1,"private preference");}
 d.key(KEY_HOME,"",false);d.key(KEY_ENTER,"",false);check(d.wallpaper_id()==0,"keyboard first");d.key(KEY_END,"",false);d.key(KEY_ENTER,"",false);check(d.wallpaper_id()==9,"keyboard last");
 for(bool bright:{false,true})for(int width:{800,1024}){d.light=bright;d.page=13;auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,width,768);auto*c=cairo_create(s);d.draw(c,width,768,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"gallery draw");std::string name=std::string(argv[1])+"/wallpaper-library-"+std::to_string(width)+(bright?"-light":"-dark")+".png";check(cairo_surface_write_to_png(s,name.c_str())==CAIRO_STATUS_SUCCESS,"gallery screenshot");cairo_destroy(c);cairo_surface_destroy(s);}
 d.key(KEY_ESC,"",false);check(d.page==7,"gallery back");}
 {Desktop d(tmp);check(d.wallpaper_id()==9,"fresh process model persistence");}
 // Invalid private preferences cannot redirect a wallpaper to arbitrary paths.
 std::filesystem::remove(root/".wallpaper");std::ofstream(root/"target")<<'8';std::filesystem::create_symlink(root/"target",root/".wallpaper");{Desktop d(tmp);check(d.wallpaper_id()==0,"symlink preference refusal");}
 std::filesystem::remove(root/".wallpaper");std::ofstream(root/".wallpaper")<<"99";chmod((root/".wallpaper").c_str(),0600);{Desktop d(tmp);check(d.wallpaper_id()==0,"oversize preference refusal");}
 std::ofstream(root/"bad.jpg")<<"invalid JPEG";check(!zuno_wallpapers::load((root/"bad.jpg").c_str(),1280,720),"malformed JPEG");check(!zuno_wallpapers::load(zuno_wallpapers::path(0).c_str(),160,90),"dimension refusal");
 std::filesystem::create_symlink(zuno_wallpapers::path(0),root/"link.jpg");check(!zuno_wallpapers::load((root/"link.jpg").c_str(),1280,720),"symlink JPEG refusal");mkfifo((root/"fifo").c_str(),0600);check(!zuno_wallpapers::load((root/"fifo").c_str(),1280,720),"FIFO refusal");
 auto bytes=std::filesystem::file_size(zuno_wallpapers::path(0));std::ifstream input(zuno_wallpapers::path(0),std::ios::binary);std::string partial(bytes/2,' ');input.read(partial.data(),partial.size());std::ofstream(root/"truncated.jpg",std::ios::binary).write(partial.data(),partial.size());check(!zuno_wallpapers::load((root/"truncated.jpg").c_str(),1280,720),"truncated refusal");
 std::filesystem::remove_all(root);cairo_surface_destroy(logo);std::puts("M151_WALLPAPER_LIBRARY_PASS 10 images, mouse/keyboard, private persistence, decoder refusals, light/dark 800/1024");return 0;
 }catch(const std::exception&e){std::fprintf(stderr,"%s\n",e.what());std::filesystem::remove_all(root);cairo_surface_destroy(logo);return 1;}}
