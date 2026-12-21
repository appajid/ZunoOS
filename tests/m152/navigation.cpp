#include "keyboard-pane.hpp"
#include <array>
#include <string>
#include <stdexcept>
#include <cstdio>
#include <cstring>
static void check(bool v,const char*s){if(!v)throw std::runtime_error(s);}
template<class P> bool key(P&p,unsigned k,bool shift=false){if constexpr(requires{p.key(k,shift);})return p.key(k,shift);else return p.key(k);}
int main(int argc,char**argv){try{check(argc==3,"mode output");std::string mode=argv[1];
 if(mode=="navigation") {zuno_input::KeyboardPane p;p.section=true;p.focus=0;
 check(key(p,KEY_TAB,true)&&p.focus==6,"Shift+Tab wraps from first language to General");
 for(int n=5;n>=0;--n){key(p,KEY_TAB,true);check(p.focus==n,"reverse Tab follows all six languages");}
 for(int n=1;n<=7;++n){key(p,KEY_TAB);check(p.focus==n%7,"forward Tab cycles six languages and General");}
 key(p,KEY_END);check(p.focus==6,"End reaches General");key(p,KEY_ENTER);check(!p.section,"General activates without changing input language");
 p.section=true;key(p,KEY_HOME);key(p,KEY_UP);check(p.focus==6,"Up wraps");key(p,KEY_RIGHT);check(p.focus==0,"Right wraps");key(p,KEY_ESC);check(!p.section,"Escape returns General");
 check(!key(p,KEY_TAB,true),"General pane does not consume reverse Tab");
 std::puts("M152_NAVIGATION_PASS");}
 else {check(mode=="render","known mode");for(bool bright:{false,true})for(auto wh:{std::array<int,2>{800,600},{800,680},{1024,768}}){auto [w,h]=wh;
 auto*a=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,w,h);auto*b=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,w,h);
 zuno_input::KeyboardPane p;p.section=true;p.focus=0;auto*c=cairo_create(a);zuno_skin::source(c,zuno_skin::palette(bright).background);cairo_paint(c);p.draw(c,w,h,bright);cairo_destroy(c);
 p.focus=6;c=cairo_create(b);zuno_skin::source(c,zuno_skin::palette(bright).background);cairo_paint(c);p.draw(c,w,h,bright);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"Cairo success");cairo_destroy(c);
 cairo_surface_flush(a);cairo_surface_flush(b);int changed=0;auto*aa=cairo_image_surface_get_data(a);auto*bb=cairo_image_surface_get_data(b);int stride=cairo_image_surface_get_stride(a);
 for(int y=172;y<218;++y)for(int x=w-254;x<w-46;++x)if(memcmp(aa+y*stride+x*4,bb+y*stride+x*4,4))++changed;
 check(changed>300,"General keyboard focus is visibly rendered");check(zuno_skin::contrast(zuno_skin::palette(bright).accent,zuno_skin::palette(bright).button)>=3,"focus contrast >=3");
 auto name=std::string(argv[2])+"/general-focus-"+std::to_string(w)+"x"+std::to_string(h)+(bright?"-light.png":"-dark.png");check(cairo_surface_write_to_png(b,name.c_str())==CAIRO_STATUS_SUCCESS,"PNG");cairo_surface_destroy(a);cairo_surface_destroy(b);}
 std::puts("M152_FOCUS_RENDER_PASS");}
 return 0;}catch(const std::exception&e){std::fprintf(stderr,"M152_FAIL %s\n",e.what());return 1;}}
