#pragma once
#include <pango/pangocairo.h>
#include <string>
namespace zuno_text {
inline PangoLayout* layout(cairo_t*c,int size,const std::string&value){auto*l=pango_cairo_create_layout(c);auto*f=pango_font_description_new();pango_font_description_set_family(f,"DejaVu Sans");pango_font_description_set_absolute_size(f,size*PANGO_SCALE);pango_layout_set_font_description(l,f);pango_font_description_free(f);pango_layout_set_text(l,value.c_str(),int(value.size()));return l;}
inline void draw(cairo_t*c,double x,double baseline,int size,const std::string&value){auto*l=layout(c,size,value);cairo_move_to(c,x,baseline-double(pango_layout_get_baseline(l))/PANGO_SCALE);pango_cairo_show_layout(c,l);g_object_unref(l);}
inline void lines(cairo_t*c,double x,double baseline,int size,const std::string&value,int width,int count){auto*l=layout(c,size,value);pango_layout_set_width(l,width*PANGO_SCALE);pango_layout_set_wrap(l,PANGO_WRAP_WORD_CHAR);pango_layout_set_spacing(l,6*PANGO_SCALE);double top=baseline-double(pango_layout_get_baseline(l))/PANGO_SCALE;cairo_save(c);cairo_rectangle(c,x,top,width,count*(size+6));cairo_clip(c);cairo_move_to(c,x,top);pango_cairo_show_layout(c,l);cairo_restore(c);g_object_unref(l);}
}
