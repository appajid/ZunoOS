#pragma once
#include <cairo/cairo.h>
#include "wallpapers.hpp"
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <cmath>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <ctime>
#include <string>
namespace zuno_skin {
inline constexpr uid_t session_uid=996,app_uid=993;
inline constexpr gid_t app_group=988;
struct Colour { double r,g,b; };
struct Palette { Colour background,surface,raised,button,selected,text,muted,accent,border; };
inline constexpr Palette dark{{.043,.063,.106},{.075,.106,.157},{.106,.149,.208},{.133,.192,.255},{.153,.286,.357},{.929,.957,.984},{.655,.741,.808},{.420,.847,.878},{.192,.263,.333}};
inline constexpr Palette light{{.918,.945,.965},{.988,.992,1},{.949,.965,.984},{.859,.910,.945},{.737,.855,.910},{.075,.129,.196},{.235,.310,.388},{.027,.357,.427},{.765,.820,.871}};
inline const Palette& palette(bool light_mode){return light_mode?light:dark;}
inline void source(cairo_t*c,Colour v){cairo_set_source_rgb(c,v.r,v.g,v.b);}
inline void rounded(cairo_t*c,double x,double y,double w,double h,double r=12){r=std::min(r,std::min(w,h)/2);cairo_new_sub_path(c);cairo_arc(c,x+w-r,y+r,r,-1.570796327,0);cairo_arc(c,x+w-r,y+h-r,r,0,1.570796327);cairo_arc(c,x+r,y+h-r,r,1.570796327,3.141592654);cairo_arc(c,x+r,y+r,r,3.141592654,4.712388981);cairo_close_path(c);}
inline void panel(cairo_t*c,double x,double y,double w,double h,Colour fill,Colour border,double r=12){rounded(c,x,y,w,h,r);source(c,fill);cairo_fill_preserve(c);source(c,border);cairo_set_line_width(c,1);cairo_stroke(c);}
inline void wallpaper(cairo_t*c,int w,int h,bool bright,bool purple){
 const auto&p=palette(bright);source(c,p.background);cairo_paint(c);
 // Original static paths: no image cache, blur surface, or animation source.
 cairo_set_source_rgba(c,purple?.48:.08,purple?.32:.55,purple?.82:.65,bright?.10:.17);
 cairo_move_to(c,w*.38,0);cairo_curve_to(c,w*.15,h*.48,w*1.18,h*.20,w*.69,h);cairo_line_to(c,w,h);cairo_line_to(c,w,0);cairo_close_path(c);cairo_fill(c);
 cairo_set_source_rgba(c,purple?.48:.20,purple?.32:.48,purple?.82:.71,bright?.07:.10);
 cairo_move_to(c,0,h*.53);cairo_curve_to(c,w*.28,h*.17,w*.39,h*1.17,w,h*.59);cairo_line_to(c,w,h);cairo_line_to(c,0,h);cairo_close_path(c);cairo_fill(c);
}
inline cairo_surface_t* load_wallpaper(const char*path){
 int fd=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(fd<0)return nullptr;
 struct stat st{};unsigned char h[24]{};
 auto be=[](const unsigned char*p){return (unsigned(p[0])<<24)|(unsigned(p[1])<<16)|(unsigned(p[2])<<8)|unsigned(p[3]);};
 bool valid=fstat(fd,&st)==0&&S_ISREG(st.st_mode)&&st.st_size>=24&&st.st_size<=1024*1024&&pread(fd,h,sizeof h,0)==ssize_t(sizeof h)&&std::memcmp(h,"\211PNG\r\n\032\n",8)==0&&std::memcmp(h+12,"IHDR",4)==0&&be(h+16)==1280&&be(h+20)==720;
 if(!valid){close(fd);return nullptr;}
 struct Reader{int fd;size_t left;};Reader reader{fd,size_t(st.st_size)};
 auto read=[](void*p,unsigned char*data,unsigned length)->cairo_status_t{auto&r=*static_cast<Reader*>(p);if(length>r.left)return CAIRO_STATUS_READ_ERROR;size_t off=0;while(off<length){ssize_t n=::read(r.fd,data+off,length-off);if(n<0&&errno==EINTR)continue;if(n<=0)return CAIRO_STATUS_READ_ERROR;off+=size_t(n);}r.left-=length;return CAIRO_STATUS_SUCCESS;};
 auto*image=cairo_image_surface_create_from_png_stream(read,&reader);close(fd);if(cairo_surface_status(image)!=CAIRO_STATUS_SUCCESS){cairo_surface_destroy(image);return nullptr;}return image;
}
inline void image_wallpaper(cairo_t*c,int w,int h,bool bright,bool quiet,int selection=0){
 auto*image=zuno_wallpapers::selected(selection);
 if(!image){wallpaper(c,w,h,bright,quiet);return;}
 cairo_save(c);cairo_rectangle(c,0,0,w,h);cairo_clip(c);double scale=std::max(w/1280.,h/720.);cairo_translate(c,(w-1280*scale)/2,(h-720*scale)/2);cairo_scale(c,scale,scale);cairo_set_source_surface(c,image,0,0);cairo_pattern_set_filter(cairo_get_source(c),CAIRO_FILTER_BILINEAR);cairo_paint(c);cairo_restore(c);
 if(quiet){cairo_set_source_rgba(c,0,0,0,.20);cairo_rectangle(c,0,0,w,h);cairo_fill(c);}
}
struct Clock {std::string time,date,short_label;};
inline Clock clock(std::time_t now=std::time(nullptr)){std::tm local{};if(!localtime_r(&now,&local))return {"--:--","Date unavailable","--:--"};char t[16]{},d[64]{},label[64]{};std::strftime(t,sizeof t,"%H:%M",&local);std::strftime(d,sizeof d,"%A, %d %B %Y",&local);std::strftime(label,sizeof label,"%a %d %b  %H:%M",&local);return {t,d,label};}
inline int clock_timeout(std::time_t now=std::time(nullptr)){return int(60-((now%60+60)%60))*1000;}
inline void mode_icon(cairo_t*c,double x,double y,bool bright,Colour colour){cairo_save(c);cairo_translate(c,x,y);cairo_new_path(c);source(c,colour);cairo_set_line_width(c,1.6);cairo_set_line_cap(c,CAIRO_LINE_CAP_ROUND);if(bright){cairo_arc(c,12,12,4,0,6.283185307);for(int i=0;i<8;++i){double a=i*.785398163;cairo_move_to(c,12+7*std::cos(a),12+7*std::sin(a));cairo_line_to(c,12+10*std::cos(a),12+10*std::sin(a));}}else{cairo_arc(c,12,12,9,.3,5.3);cairo_curve_to(c,5,6,5,17,20,15);cairo_close_path(c);}cairo_stroke(c);cairo_restore(c);}
inline double luminance(Colour c){auto f=[](double v){return v<=.04045?v/12.92:std::pow((v+.055)/1.055,2.4);};return .2126*f(c.r)+.7152*f(c.g)+.0722*f(c.b);}
inline double contrast(Colour a,Colour b){double x=luminance(a),y=luminance(b);return (std::max(x,y)+.05)/(std::min(x,y)+.05);}
// This file publishes only a public colour choice; it never exposes private preferences.
inline int capsule(const char*path,int flags,uid_t owner,gid_t group){
 int fd=open(path,flags|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(fd<0)return -1;
 struct stat s{};if(fstat(fd,&s)||!S_ISREG(s.st_mode)||s.st_nlink!=1||s.st_size!=1||s.st_uid!=owner||s.st_gid!=group||(s.st_mode&0777)!=0640){close(fd);return -1;}return fd;
}
inline bool read_light(const char*path="/run/zuno-bus/appearance",uid_t owner=session_uid,gid_t group=app_group){int fd=capsule(path,O_RDONLY,owner,group);if(fd<0)return false;char b[2]{};bool ok=read(fd,b,2)==1&&b[0]=='1';close(fd);return ok;}
inline bool publish(bool bright,const char*path="/run/zuno-bus/appearance",uid_t owner=session_uid,gid_t group=app_group){int fd=capsule(path,O_WRONLY,owner,group);if(fd<0)return false;char b=bright?'1':'0';bool ok=pwrite(fd,&b,1,0)==1;close(fd);return ok;}
// Small original line icons share stroke and bounds across launcher/dock.
inline void icon(cairo_t*c,int id,double x,double y,double size,Colour colour){cairo_save(c);cairo_new_path(c);cairo_translate(c,x,y);cairo_scale(c,size/32,size/32);source(c,colour);cairo_set_line_width(c,1.8);cairo_set_line_cap(c,CAIRO_LINE_CAP_ROUND);cairo_set_line_join(c,CAIRO_LINE_JOIN_ROUND);
 switch(id){
 case 0:cairo_move_to(c,4,10);cairo_line_to(c,13,10);cairo_line_to(c,16,13);cairo_line_to(c,28,13);cairo_line_to(c,28,26);cairo_line_to(c,4,26);cairo_close_path(c);break;
 case 1:for(int i=0;i<3;++i){int yy=8+i*8;cairo_move_to(c,5,yy);cairo_line_to(c,27,yy);cairo_new_sub_path(c);cairo_arc(c,i==1?21:12,yy,3,0,6.283185307);}break;
 case 2:for(int i=0;i<3;++i){cairo_new_sub_path(c);cairo_arc(c,16,25,6+i*6,3.85,5.57);}break;
 case 3:cairo_move_to(c,5,13);cairo_line_to(c,11,13);cairo_line_to(c,18,7);cairo_line_to(c,18,27);cairo_line_to(c,11,21);cairo_line_to(c,5,21);cairo_close_path(c);cairo_new_sub_path(c);cairo_arc(c,17,17,10,-.7,.7);break;
 case 4:cairo_rectangle(c,5,6,22,21);cairo_move_to(c,5,12);cairo_line_to(c,27,12);cairo_move_to(c,11,12);cairo_line_to(c,11,27);break;
 case 5:cairo_arc(c,16,18,11,-1.05,4.19);cairo_move_to(c,16,3);cairo_line_to(c,16,16);break;
 default:cairo_move_to(c,4,15);cairo_line_to(c,16,5);cairo_line_to(c,28,15);cairo_move_to(c,8,13);cairo_line_to(c,8,27);cairo_line_to(c,24,27);cairo_line_to(c,24,13);break;
 }cairo_stroke(c);cairo_restore(c);}
inline void status_icon(cairo_t*c,int id,double x,double y,Colour colour){cairo_save(c);cairo_translate(c,x,y);cairo_new_path(c);source(c,colour);cairo_set_line_width(c,1.5);cairo_set_line_cap(c,CAIRO_LINE_CAP_ROUND);cairo_set_line_join(c,CAIRO_LINE_JOIN_ROUND);if(id==0){cairo_move_to(c,7,5);cairo_line_to(c,17,16);cairo_line_to(c,12,21);cairo_line_to(c,12,2);cairo_line_to(c,17,7);cairo_line_to(c,7,18);}else{rounded(c,1,5,23,15,3);for(int yy=9;yy<=13;yy+=4)for(int xx=5;xx<=21;xx+=4){cairo_move_to(c,xx,yy);cairo_line_to(c,xx+.5,yy);}cairo_move_to(c,6,17);cairo_line_to(c,19,17);}cairo_stroke(c);cairo_restore(c);}
inline constexpr Colour icon_colours[]={{.12,.47,.89},{.39,.43,.50},{.06,.56,.47},{.55,.30,.82},{.86,.37,.10},{.84,.20,.29},{.22,.40,.78}};
inline void colourful_icon(cairo_t*c,int id,double x,double y,double size){id=id>=0&&id<7?id:6;auto fill=icon_colours[id];panel(c,x,y,size,size,fill,fill,size/4);icon(c,id,x+size*.18,y+size*.18,size*.64,{1,1,1});}

}
