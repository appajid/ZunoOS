#include "desktop.hpp"
#include "wallpaper-layout.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <stdexcept>
#include <cstdio>
#include <unistd.h>
static void check(bool ok,const char*why){if(!ok)throw std::runtime_error(why);}
int main(int argc,char**argv){if(argc!=2)return 64;char tmp[]="/tmp/zuno-gallery-XXXXXX";check(mkdtemp(tmp),"temporary personal folder");auto*logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);
try{for(auto wh:{std::pair{800,680},std::pair{1024,768},std::pair{800,600},std::pair{640,600},std::pair{1366,768}})for(bool bright:{true,false}){
 int w=wh.first,h=wh.second;zuno_wallpapers::GalleryLayout grid(w,h);check(grid.caption_y<=h-126,"instructions clear status line");check(grid.y(9)+grid.card_height+16==grid.caption_y,"last row and instructions remain separated");check(grid.x(grid.columns-1)+grid.card_width<=w-32,"cards remain inside width");
 Desktop d(tmp);d.light=bright;d.page=13;auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,w,h);auto*c=cairo_create(s);d.draw(c,w,h,logo);cairo_surface_flush(s);std::string name=std::string(argv[1])+"/gallery-"+std::to_string(w)+"x"+std::to_string(h)+(bright?"-light":"-dark")+".png";cairo_surface_write_to_png(s,name.c_str());
 auto*plain=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,w,h);auto*pc=cairo_create(plain);d.page=15;d.draw(pc,w,h,logo);cairo_surface_flush(plain);auto*actual=cairo_image_surface_get_data(s);auto*expected=cairo_image_surface_get_data(plain);auto stride=cairo_image_surface_get_stride(s);check(stride==cairo_image_surface_get_stride(plain),"same raster stride");
 for(int y=h-100;y<h-82;++y)for(int x=32;x<w-32;++x)check(!__builtin_memcmp(actual+y*stride+x*4,expected+y*stride+x*4,4),"gallery paint stays out of status/dock gap");
 d.page=13;for(int i=0;i<10;++i){check(grid.y(i)+grid.card_height<h-126,"each card clears status and dock");d.click(grid.x(i)+grid.card_width-2,grid.y(i)+grid.card_height-2,w,h);check(d.page==13&&d.wallpaper_id()==i,"card edge clicks select correct wallpaper without triggering dock");}
 d.key(KEY_HOME,"",false);d.key(KEY_DOWN,"",false);d.key(KEY_ENTER,"",false);check(d.wallpaper_id()==grid.columns,"arrow navigation matches rendered columns");d.click(grid.x(0)+10,grid.y(0)+grid.card_height+5,w,h);check(d.wallpaper_id()==grid.columns,"row gap has no hidden selection");
 cairo_destroy(pc);cairo_surface_destroy(plain);cairo_destroy(c);cairo_surface_destroy(s);
 }cairo_surface_destroy(logo);std::filesystem::remove_all(tmp);std::puts("M151_GALLERY_BOUNDS_PASS raster exclusion, mouse edges, gaps, arrows, 5 sizes, light/dark");return 0;
}catch(const std::exception&e){std::fprintf(stderr,"M151_GALLERY_BOUNDS_FAIL %s\n",e.what());cairo_surface_destroy(logo);std::filesystem::remove_all(tmp);return 1;}}
