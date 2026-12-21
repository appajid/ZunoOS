#pragma once
#include <cairo/cairo.h>
#include <cstdio>
#include <cstdlib>
#include <csetjmp>
#include <jpeglib.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <string>
namespace zuno_wallpapers {
inline constexpr int count=10;
inline constexpr const char* titles[]={"Zuno Waves","Zuno Dawn","Mountain Lake","Quiet Cat","City Bridge","Golden Palace","Mount Fuji","Tricolour Art","Lakeside Palace","Taj Mahal"};
struct JpegError {jpeg_error_mgr base;std::jmp_buf jump;};
inline void jpeg_error(j_common_ptr p){auto*e=reinterpret_cast<JpegError*>(p->err);std::longjmp(e->jump,1);}
inline void jpeg_silent(j_common_ptr){}
inline void jpeg_message(j_common_ptr p,int level){if(level<0)jpeg_error(p);}
// All mutable decoder ownership lives on the heap: libjpeg errors may longjmp.
struct Decoder {jpeg_decompress_struct jpeg{};JpegError error{};FILE* file{};cairo_surface_t* surface{};unsigned char* row{};bool created{};};
inline void destroy(Decoder*d){if(d->created)jpeg_destroy_decompress(&d->jpeg);if(d->file)std::fclose(d->file);if(d->surface)cairo_surface_destroy(d->surface);std::free(d->row);delete d;}
inline cairo_surface_t* load(const char*path,int width,int height){
 if(!((width==1280&&height==720)||(width==160&&height==90)))return nullptr;
 int fd=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(fd<0)return nullptr;struct stat st{};
 if(fstat(fd,&st)||!S_ISREG(st.st_mode)||st.st_size<4||st.st_size>1024*1024){close(fd);return nullptr;}
 auto*d=new Decoder;d->file=fdopen(fd,"rb");if(!d->file){close(fd);delete d;return nullptr;}
 d->jpeg.err=jpeg_std_error(&d->error.base);d->error.base.error_exit=jpeg_error;d->error.base.output_message=jpeg_silent;d->error.base.emit_message=jpeg_message;
 if(setjmp(d->error.jump)){destroy(d);return nullptr;}
 jpeg_create_decompress(&d->jpeg);d->created=true;jpeg_stdio_src(&d->jpeg,d->file);
 if(jpeg_read_header(&d->jpeg,TRUE)!=JPEG_HEADER_OK||d->jpeg.image_width!=unsigned(width)||d->jpeg.image_height!=unsigned(height)){destroy(d);return nullptr;}
 d->jpeg.out_color_space=JCS_RGB;jpeg_start_decompress(&d->jpeg);
 if(d->jpeg.output_components!=3||d->jpeg.output_width!=unsigned(width)||d->jpeg.output_height!=unsigned(height)){destroy(d);return nullptr;}
 d->surface=cairo_image_surface_create(CAIRO_FORMAT_RGB24,width,height);d->row=static_cast<unsigned char*>(std::malloc(size_t(width)*3));
 if(cairo_surface_status(d->surface)!=CAIRO_STATUS_SUCCESS||!d->row){destroy(d);return nullptr;}
 while(d->jpeg.output_scanline<d->jpeg.output_height){unsigned y=d->jpeg.output_scanline;JSAMPROW row=d->row;if(jpeg_read_scanlines(&d->jpeg,&row,1)!=1){destroy(d);return nullptr;}auto*out=reinterpret_cast<unsigned*>(cairo_image_surface_get_data(d->surface)+y*cairo_image_surface_get_stride(d->surface));for(int x=0;x<width;++x)out[x]=(unsigned(row[x*3])<<16)|(unsigned(row[x*3+1])<<8)|row[x*3+2];}
 jpeg_finish_decompress(&d->jpeg);cairo_surface_mark_dirty(d->surface);auto*result=d->surface;d->surface=nullptr;destroy(d);return result;
}
inline std::string path(int id,bool thumbnail=false){return "/usr/share/zunoos/wallpapers/"+std::to_string(id)+(thumbnail?"-thumb.jpg":".jpg");}
struct Cache {int id{-1};cairo_surface_t* image{};cairo_surface_t* thumbs[count]{};~Cache(){if(image)cairo_surface_destroy(image);for(auto*s:thumbs)if(s)cairo_surface_destroy(s);}};
inline Cache& cache(){static Cache value;return value;}
inline cairo_surface_t* selected(int id){if(id<0||id>=count)id=0;auto&c=cache();if(id!=c.id){if(c.image)cairo_surface_destroy(c.image);c.image=nullptr;c.id=id;c.image=load(path(id).c_str(),1280,720);std::printf("ZUNO_M151_WALLPAPER id=%d ok=%d width=1280 height=720\n",id,c.image!=nullptr);std::fflush(stdout);}return c.image;}
inline cairo_surface_t* thumbnail(int id){if(id<0||id>=count)return nullptr;auto&c=cache();if(!c.thumbs[id])c.thumbs[id]=load(path(id,true).c_str(),160,90);return c.thumbs[id];}
}
