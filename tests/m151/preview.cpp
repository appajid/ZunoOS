#include "desktop.hpp"
#include "notifications.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <stdexcept>
#include <unistd.h>
int main(int argc,char**argv){if(argc!=2)return 64;char t[]="/tmp/zuno-preview-XXXXXX";if(!mkdtemp(t))return 1;auto*logo=cairo_image_surface_create_from_png("/usr/share/zunoos/branding/symbol.png");if(cairo_surface_status(logo)!=CAIRO_STATUS_SUCCESS)return 2;try{Desktop d(t);for(bool bright:{false,true}){d.light=bright;d.theme=false;for(int page:{0,7,13}){d.page=page==13?0:page;if(page==13)d.click(160,16,1024,768);auto*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);auto*c=cairo_create(s);d.draw(c,1024,768,logo);std::string name=std::string(argv[1])+"/"+(page==0?"home-":page==7?"appearance-":"file-menu-")+(bright?"light":"dark")+".png";if(cairo_status(c)!=CAIRO_STATUS_SUCCESS||cairo_surface_write_to_png(s,name.c_str())!=CAIRO_STATUS_SUCCESS)throw std::runtime_error("preview failed");cairo_destroy(c);cairo_surface_destroy(s);d.close_menu();}}cairo_surface_destroy(logo);std::filesystem::remove_all(t);return 0;}catch(...){cairo_surface_destroy(logo);std::filesystem::remove_all(t);return 3;}}
