from pathlib import Path
import subprocess,sys
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);out=sdk/'out-weston-a22-r2-tests-r3';out.mkdir()
prefix=r'''
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <cstdint>
#include <sys/wait.h>
#include <sys/resource.h>
#include <unistd.h>
struct shell_surface{};struct weston_desktop_surface{shell_surface* user;};
struct weston_view;struct CPointer{void*p;CPointer(void*v=nullptr):p(v){}operator weston_view*()const{return static_cast<weston_view*>(p);}};
struct weston_surface;using Commit=void(*)(weston_surface*,int);using Label=int(*)(weston_surface*,char*,size_t);
struct weston_surface{bool desktop;weston_surface* main;weston_desktop_surface* ds;Commit committed{};CPointer committed_private{};Label get_label{};};
struct weston_view{weston_surface* surface;};
struct weston_seat{};struct desktop_shell{};
static int activations=0;
static bool weston_surface_is_desktop_surface(weston_surface*s){assert(s);return s->desktop;}
static weston_desktop_surface* weston_surface_get_desktop_surface(weston_surface*s){assert(s);return s->ds;}
static shell_surface* weston_desktop_surface_get_user_data(weston_desktop_surface*s){assert(s);return s->user;}
static void black_surface_committed(weston_surface*,int){}
static int black_surface_get_label(weston_surface*,char*,size_t){return 1;}
static int fade_surface_get_label(weston_surface*,char*,size_t){return 2;}
static weston_surface* weston_surface_get_main_surface(weston_surface*s){return s?s->main:nullptr;}
[[maybe_unused]] static void weston_log(const char*){}
static void activate(desktop_shell*,weston_view*,weston_seat*,uint32_t){++activations;}
'''
suffix=r'''
int main(){rlimit limit{0,0};assert(!setrlimit(RLIMIT_CORE,&limit));
 shell_surface user;weston_desktop_surface ds{&user};weston_surface surface{true,nullptr,&ds};surface.main=&surface;weston_view view{&surface};desktop_shell shell;weston_seat seat;
 activate_binding(&seat,&shell,nullptr,0);assert(activations==0);
 activate_binding(&seat,&shell,&view,0);assert(activations==1);
 surface.desktop=false;activate_binding(&seat,&shell,&view,0);assert(activations==1);surface.desktop=true;
 weston_surface backing{false,nullptr,nullptr,black_surface_committed,&view,black_surface_get_label};weston_view black{&backing};activate_binding(&seat,&shell,&black,0);assert(activations==2);
 for(int direct=0;direct<3;++direct){pid_t child=fork();assert(child>=0);if(!child){surface.main=nullptr;if(direct==2){weston_surface fade{false,nullptr,nullptr,black_surface_committed,&shell,fade_surface_get_label};weston_view curtain{&fade};weston_view* resolved=nullptr;assert(!is_black_surface_view(&curtain,&resolved));fade.main=&fade;activate_binding(&seat,&shell,&curtain,0);assert(activations==2);}else if(direct==1){assert(get_shell_surface(nullptr)==nullptr);}else{activate_binding(&seat,&shell,&view,0);assert(activations==2);}_exit(0);}int status=0;assert(waitpid(child,&status,0)==child);
#ifdef BEFORE
 assert(WIFSIGNALED(status)&&WTERMSIG(status)==SIGABRT);
#else
 assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);
#endif
 }
#ifdef BEFORE
 puts("A22_ACTIVATION_OLD_CONTRACT_FAILURES_CONFIRMED");
#else
 puts("A22_ACTIVATION_NULL_AND_ORDINARY_CASES_PASS");
#endif
}
'''
for version,src in [('before','src-weston-m144-r3'),('after','src-weston-a22-r2')]:
 text=(sdk/src/'desktop-shell/shell.c').read_text();parts=[]
 for name,start in [('is_black_surface_view','static bool\nis_black_surface_view('),('get_shell_surface','struct shell_surface *\nget_shell_surface('),('activate_binding','static void\nactivate_binding(')]:
  i=text.index(start);end=text.index('\n}\n',i)+3;parts.append(text[i:end])
 code=prefix+'\n'.join(parts)+suffix;p=out/('test-'+version+'.cpp');p.write_text(code)
 args=['chroot',str(sdk),'c++','-std=c++20','-Os','-Wall','-Wextra','-Werror']
 if version=='before':args+=['-DBEFORE']
 args += ['/out-weston-a22-r2-tests-r3/'+p.name,'-o','/out-weston-a22-r2-tests-r3/test-'+version]
 subprocess.run(args,check=True);subprocess.run(['chroot',str(sdk),'/out-weston-a22-r2-tests-r3/test-'+version],check=True)
 dest=Path('evidence/a2.2-r8')/(arch+'-test-'+version+'.cpp');dest.write_bytes(p.read_bytes())
