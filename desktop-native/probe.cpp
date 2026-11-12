#include <wayland-client.h>
#include "desktop-shell-client-protocol.h"
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <unistd.h>
struct Probe{weston_desktop_shell* shell{};};
static const wl_registry_listener listener{
 [](void* p,wl_registry* r,uint32_t name,const char* interface,uint32_t){if(!std::strcmp(interface,"weston_desktop_shell"))static_cast<Probe*>(p)->shell=static_cast<weston_desktop_shell*>(wl_registry_bind(r,name,&weston_desktop_shell_interface,1));},
 [](void*,wl_registry*,uint32_t){}
};
int main(){
 auto* d=wl_display_connect(nullptr);if(!d)return 1;auto* r=wl_display_get_registry(d);Probe p;wl_registry_add_listener(r,&listener,&p);wl_display_roundtrip(d);bool denied=wl_display_roundtrip(d)<0 && wl_display_get_error(d)==EPROTO && p.shell;
 if(p.shell)weston_desktop_shell_destroy(p.shell);
 wl_registry_destroy(r);wl_display_disconnect(d);if(!denied)return 1;
 std::printf("M6_SHELL_ROLE_DENIED uid=%u\n",getuid());return 0;
}
