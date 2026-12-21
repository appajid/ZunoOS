from pathlib import Path
import subprocess,sys
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);out=sdk/'out-weston-a22-r1'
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
struct weston_surface{bool desktop;weston_surface* main;weston_desktop_surface* ds;};
struct weston_view{weston_surface* surface;weston_view* replacement;};
struct weston_seat{};struct desktop_shell{};
static int activations=0;
static bool weston_surface_is_desktop_surface(weston_surface*s){assert(s);return s->desktop;}
static weston_desktop_surface* weston_surface_get_desktop_surface(weston_surface*s){assert(s);return s->ds;}
static shell_surface* weston_desktop_surface_get_user_data(weston_desktop_surface*s){assert(s);return s->user;}
static bool is_black_surface_view(weston_view*v,weston_view**p){*p=v->replacement;return *p;}
static weston_surface* weston_surface_get_main_surface(weston_surface*s){return s?s->main:nullptr;}
[[maybe_unused]] static void weston_log(const char*){}
static void activate(desktop_shell*,weston_view*,weston_seat*,uint32_t){++activations;}
'''
suffix=r'''
int main(){rlimit limit{0,0};assert(!setrlimit(RLIMIT_CORE,&limit));
 shell_surface user;weston_desktop_surface ds{&user};weston_surface surface{true,nullptr,&ds};surface.main=&surface;weston_view view{&surface,nullptr};desktop_shell shell;weston_seat seat;
 activate_binding(&seat,&shell,nullptr,0);assert(activations==0);
 activate_binding(&seat,&shell,&view,0);assert(activations==1);
 surface.desktop=false;activate_binding(&seat,&shell,&view,0);assert(activations==1);surface.desktop=true;
 weston_view black{&surface,&view};activate_binding(&seat,&shell,&black,0);assert(activations==2);
 for(int direct=0;direct<2;++direct){pid_t child=fork();assert(child>=0);if(!child){surface.main=nullptr;if(direct){assert(get_shell_surface(nullptr)==nullptr);}else{activate_binding(&seat,&shell,&view,0);assert(activations==2);}_exit(0);}int status=0;assert(waitpid(child,&status,0)==child);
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
for version,src in [('before','src-weston-m144-r3'),('after','src-weston-a22-r1')]:
 text=(sdk/src/'desktop-shell/shell.c').read_text();parts=[]
 for name,start in [('get_shell_surface','struct shell_surface *\nget_shell_surface('),('activate_binding','static void\nactivate_binding(')]:
  i=text.index(start);end=text.index('\n}\n',i)+3;parts.append(text[i:end])
 code=prefix+'\n'.join(parts)+suffix;p=out/('test-'+version+'.cpp');p.write_text(code)
 args=['chroot',str(sdk),'c++','-std=c++20','-Os','-Wall','-Wextra','-Werror']
 if version=='before':args+=['-DBEFORE']
 args += ['/out-weston-a22-r1/'+p.name,'-o','/out-weston-a22-r1/test-'+version]
 subprocess.run(args,check=True);subprocess.run(['chroot',str(sdk),'/out-weston-a22-r1/test-'+version],check=True)
 dest=Path('evidence/a2.2-r7')/(arch+'-test-'+version+'.cpp');dest.write_bytes(p.read_bytes())
