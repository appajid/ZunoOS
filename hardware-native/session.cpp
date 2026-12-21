// ZunoOS M8 hardware diagnostic prototype. Production code: C++20, Wayland + Cairo, no toolkit daemon.
#define _GNU_SOURCE 1
#include <wayland-client.h>
#include "ipc.hpp"
#include "portal.hpp"
#include "control.hpp"
#include "desktop.hpp"
#include "skin.hpp"
#include "auth-keyboard.hpp"
#include "keyboard-pane.hpp"
#include "runtime-settings.hpp"
#include "notifications.hpp"
#include "auth.hpp"
#include "compose.hpp"
#include "accessibility.hpp"
#include <xkbcommon/xkbcommon.h>
#include "desktop-shell-client-protocol.h"
#include <poll.h>
#include "xdg-shell-client-protocol.h"
#include <cairo/cairo.h>
#include <linux/input-event-codes.h>
#include <sys/mman.h>
#include <sys/inotify.h>
#include <unistd.h>
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include <time.h>

static void event(const char* name, const std::string& detail = "") {
    timespec ts{};
    clock_gettime(CLOCK_MONOTONIC, &ts);
    std::printf("ZUNO_M8 %s mono=%.6f %s\n", name,
                double(ts.tv_sec) + double(ts.tv_nsec) / 1e9, detail.c_str());
    std::fflush(stdout);
}
static bool preparing_for_sleep() {
    return access("/run/zuno-sleep", F_OK) == 0;
}
struct Buffer {
    wl_buffer* object{};
    void* data{MAP_FAILED};
    size_t size{};
    int width{}, height{};
    bool busy{};
    ~Buffer() {
        if (object) wl_buffer_destroy(object);
        if (data != MAP_FAILED) munmap(data, size);
    }
};
static const wl_buffer_listener buffer_listener{
    [](void* p, wl_buffer*) { static_cast<Buffer*>(p)->busy = false; }
};

struct Session {
    Control control;
    Accessibility accessibility;
    Notifications notifications;
    Auth auth;bool locked{},lock_dirty{},lock_pending{};std::string unlock_password,unlock_status="Enter your session password";
    wl_surface* lock_surface{};wl_callback* lock_frame{};std::vector<std::unique_ptr<Buffer>> lock_buffers;
    void lock();void end_session();void render_lock();void listen_desktop();
    std::unique_ptr<Desktop> desktop_ui;
    std::unique_ptr<Compose> compose;
    xkb_context* xkb_context_{};xkb_keymap* keymap{};xkb_state* key_state{};zuno_input::PasswordKeyboard password_keyboard;
    zuno::Ipc ipc;
    Portal portal;
    zuno_input::KeyboardPane keyboard_settings;
    bool picker{}, launcher{}, maximized{}, activated{};
    int normal_width{800}, normal_height{680};
    wl_output* output{};
    weston_desktop_shell* desktop{};
    wl_surface* background{};
    wl_surface* grab_surface{};
    bool ready_sent{};
    std::unique_ptr<Buffer> backdrop;
    Session(bool l,bool p):ipc(!l&&!p),portal(!l&&!p),keyboard_settings(!l&&!p),picker(p),launcher(l){width=l?720:800;height=l?480:680;normal_width=width;normal_height=height;if(l)desktop_ui=std::make_unique<Desktop>();else{theme_watch=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);if(theme_watch>=0&&inotify_add_watch(theme_watch,"/run/zuno-bus/appearance",IN_MODIFY|IN_CLOSE_WRITE|IN_ATTRIB|IN_DELETE_SELF|IN_MOVE_SELF)<0){close(theme_watch);theme_watch=-1;}}}

    unsigned commits{};
    wl_display* display{};
    wl_registry* registry{};
    wl_compositor* compositor{};
    wl_shm* shm{};
    wl_seat* seat{};
    wl_keyboard* keyboard{};
    wl_pointer* pointer{};
    xdg_wm_base* wm{};
    wl_surface* surface{};
    wl_surface* cursor_surface{};
    std::unique_ptr<Buffer> cursor;
    xdg_surface* xsurface{};
    xdg_toplevel* top{};
    wl_callback* frame{};
    std::vector<std::unique_ptr<Buffer>> buffers;
    int width{1024}, height{768};
    int output_width{1024}, output_height{768}, physical_width{1024},physical_height{768},output_scale{1};
    double px{}, py{};
    bool running{true}, configured{}, dirty{true}, selected{}, focus_logout{}, failed{};
    bool first_frame{true};
    int published_skin{-1};int theme_watch{-1};std::time_t clock_minute{-1};
    unsigned draws{};
    unsigned actions{};
    cairo_surface_t* logo{};

    ~Session() {
        if(theme_watch>=0)close(theme_watch);
        zuno::ax::capture=nullptr;accessibility.shutdown();
        compose.reset();
        if(key_state){xkb_state_unref(key_state);}
        if(keymap){xkb_keymap_unref(keymap);}
        if(xkb_context_){xkb_context_unref(xkb_context_);}
        if(lock_frame)wl_callback_destroy(lock_frame);
        lock_buffers.clear();if(lock_surface)wl_surface_destroy(lock_surface);
        backdrop.reset();
        if(background)wl_surface_destroy(background);
        if(grab_surface)wl_surface_destroy(grab_surface);
        if(desktop)weston_desktop_shell_destroy(desktop);
        if(output)wl_output_destroy(output);
        if (logo) cairo_surface_destroy(logo);
        if (frame) wl_callback_destroy(frame);
        buffers.clear();
        cursor.reset();
        if (cursor_surface) wl_surface_destroy(cursor_surface);
        if (keyboard) wl_keyboard_destroy(keyboard);
        if (pointer) wl_pointer_destroy(pointer);
        if (top) xdg_toplevel_destroy(top);
        if (xsurface) xdg_surface_destroy(xsurface);
        if (surface) wl_surface_destroy(surface);
        if (wm) xdg_wm_base_destroy(wm);
        if (seat) wl_seat_destroy(seat);
        if (shm) wl_shm_destroy(shm);
        if (compositor) wl_compositor_destroy(compositor);
        if (registry) wl_registry_destroy(registry);
        if (display) wl_display_disconnect(display);
    }
    bool runtime_error{};
    void windows_support(){
        if(runtime_settings::open())logout("windows-support");
        else {runtime_error=true;dirty=true;}
    }
    void logout(const char* source) {
        if(launcher){event("LAUNCHER_ESCAPE","ignored");return;}
        if(picker)portal.choose(false);
        event("LOGOUT", std::string("source=") + source);
        running = false;
    }
    void toggle(const char* source) {
        if(launcher){control.request(!focus_logout);dirty=true;return;}
        if(picker){portal.choose(!focus_logout);running=false;return;}
        if (ipc.busy()) { event("BUSY", "request-ignored"); return; }
        bool retry=!ipc.available;
        if (retry) ipc.get(); else ipc.set(!ipc.state.reduced_motion);
        event("REQUEST",std::string("source=")+source+" mode="+(retry ? "retry" : "set"));
    }
    void pump_ipc() {
        if(launcher){auto minute=std::time(nullptr)/60;if(minute!=clock_minute){clock_minute=minute;dirty=true;if(locked)lock_dirty=true;event("CLOCK_TICK","minute="+std::to_string(minute));}}
        if(theme_watch>=0){alignas(inotify_event) char events[1024];bool changed=false;for(int i=0;i<4;++i){ssize_t n=read(theme_watch,events,sizeof events);if(n<=0)break;changed=true;}if(changed){dirty=true;event("SKIN_CHANGE",std::string("role=")+(picker?"picker":"settings"));}}

        if(launcher&&lock_pending){lock_pending=false;lock();}
        accessibility.pump();
        if(launcher){if(lock_pending){lock_pending=false;lock();}auth.pump();if(auth.lost){event("SESSION_OWNER_LOST");lock();running=false;return;}if(auth.done){auth.done=false;
            if(auth.success && preparing_for_sleep()){
                auth.lock();
                unlock_status="Enter your session password";
                lock_dirty=true;
            }else if(auth.success){weston_desktop_shell_unlock(desktop);locked=false;accessibility.active(activated);unlock_status="Enter your session password";if(lock_frame){wl_callback_destroy(lock_frame);lock_frame=nullptr;}if(lock_surface){wl_surface_destroy(lock_surface);lock_surface=nullptr;}lock_buffers.clear();dirty=true;event("AUTH_SUCCESS");event("LOGIN_ACTIVE");}else{unlock_status="Password rejected. Try again.";lock_dirty=true;event("AUTH_DENIED");}}if(!auth.logged_in)return;notifications.pump();
        if(notifications.open_runtime){
            notifications.open_runtime=false;
            if(!locked){notifications.visible=false;desktop_ui->show_runtime();dirty=true;}
        }
        if(notifications.changed){desktop_ui->notification_count=notifications.count();dirty=true;notifications.changed=false;}}
        if(launcher){if(desktop_ui->show_notifications){desktop_ui->show_notifications=false;notifications.visible=true;desktop_ui->close_menu();dirty=true;}desktop_ui->pump();if(desktop_ui->logout_requested){end_session();return;}if(desktop_ui->changed){desktop_ui->changed=false;dirty=true;}notifications.service_keyboard(*desktop_ui,locked);if(desktop_ui->launch_settings){desktop_ui->launch_settings=false;if(control.fd()<0){notifications.open_keyboard_on_next_get=desktop_ui->launch_keyboard_settings;control.request(true);}desktop_ui->launch_keyboard_settings=false;}
        control.pump();if(control.changed){control.changed=false;dirty=true;}return;}
        if(picker)return;
        keyboard_settings.pump();if(keyboard_settings.changed){keyboard_settings.changed=false;if(keyboard_settings.section)focus_logout=false;dirty=true;}
        portal.pump();if(portal.changed){portal.changed=false;dirty=true;}
        ipc.pump();
        if (!ipc.changed) return;
        ipc.changed=false; dirty=true;
        selected=ipc.available && ipc.state.reduced_motion;
        if (ipc.available) {
            if (ipc.applied) ++commits;
            event(ipc.applied ? "IPC_APPLIED" : "IPC_READY", "epoch="+std::to_string(ipc.state.epoch)+" revision="+std::to_string(ipc.state.revision)+" reduced_motion="+(selected ? "1" : "0")+" commits="+std::to_string(commits));
        } else {
            event("IPC_UNAVAILABLE","code="+ipc.error);
            if (ipc.error=="org.zunoos.Platform1.Error.Conflict" || ipc.error=="org.zunoos.Platform1.Error.StaleInstance") ipc.get();
        }
    }
    bool in_logout() const { return px >= width - 204 && px < width - 36 && py >= 32 && py < 88; }
    void maximize(){if(launcher||picker)return;event("WINDOW_REQUEST",maximized?"action=restore":"action=maximize");if(maximized)xdg_toplevel_unset_maximized(top);else xdg_toplevel_set_maximized(top);}
    void minimize(){if(launcher||picker)return;event("WINDOW_REQUEST","action=minimize");xdg_toplevel_set_minimized(top);}
    void render();
    void make_background();
    void init();
};
static const wl_callback_listener frame_listener{
    [](void* p, wl_callback* cb, uint32_t) {
        auto& s = *static_cast<Session*>(p);
        wl_callback_destroy(cb);
        s.frame = nullptr;
        if (s.first_frame) {
            s.first_frame = false;
            event("FRAME", "width=" + std::to_string(s.width) + " height=" + std::to_string(s.height));
        }
    }
};
static const wl_keyboard_listener keyboard_listener{
    [](void* p, wl_keyboard*, uint32_t format, int32_t fd, uint32_t size) {
        auto&s=*static_cast<Session*>(p);
        if(format==WL_KEYBOARD_KEYMAP_FORMAT_XKB_V1&&size>0&&size<=1048576){
            void*data=mmap(nullptr,size,PROT_READ,MAP_PRIVATE,fd,0);
            if(data!=MAP_FAILED){if(static_cast<char*>(data)[size-1]==0){
                if(!s.xkb_context_)s.xkb_context_=xkb_context_new(XKB_CONTEXT_NO_FLAGS);
                auto*km=xkb_keymap_new_from_string(s.xkb_context_,static_cast<char*>(data),XKB_KEYMAP_FORMAT_TEXT_V1,XKB_KEYMAP_COMPILE_NO_FLAGS);
                if(km){if(s.launcher)s.desktop_ui->refresh_input();else if(!s.picker)s.keyboard_settings.client.request();event("INPUT_KEYMAP","role="+std::string(s.launcher?"launcher":s.picker?"picker":"settings"));if(s.key_state)xkb_state_unref(s.key_state);if(s.keymap)xkb_keymap_unref(s.keymap);s.keymap=km;s.key_state=xkb_state_new(km);s.compose=std::make_unique<Compose>(s.xkb_context_);}
            }munmap(data,size);}
        }close(fd);
    },
    [](void* p, wl_keyboard*, uint32_t, wl_surface*, wl_array*) {auto& s=*static_cast<Session*>(p);s.dirty=true;if(!s.launcher&&!s.picker)s.keyboard_settings.client.request();if(s.compose)s.compose->reset();event("FOCUS_ENTER",s.launcher?"role=launcher":(s.picker?"role=picker":"role=settings"));},
    [](void* p, wl_keyboard*, uint32_t, wl_surface*) {auto& s=*static_cast<Session*>(p);event("FOCUS_LEAVE",s.launcher?"role=launcher":(s.picker?"role=picker":"role=settings"));},
    [](void* p, wl_keyboard*, uint32_t, uint32_t, uint32_t key, uint32_t state) {
        if (state != WL_KEYBOARD_KEY_STATE_PRESSED) return;
        auto& s = *static_cast<Session*>(p);
        if(s.launcher){char text[64]{};bool ctrl=false,shift=false,alt=false;
            if(s.key_state){xkb_state_key_get_utf8(s.key_state,key+8,text,sizeof text);ctrl=xkb_state_mod_name_is_active(s.key_state,XKB_MOD_NAME_CTRL,XKB_STATE_MODS_EFFECTIVE)>0;shift=xkb_state_mod_name_is_active(s.key_state,XKB_MOD_NAME_SHIFT,XKB_STATE_MODS_EFFECTIVE)>0;alt=xkb_state_mod_name_is_active(s.key_state,XKB_MOD_NAME_ALT,XKB_STATE_MODS_EFFECTIVE)>0;}
            if(s.locked){
                if(preparing_for_sleep()){
                    explicit_bzero(s.unlock_password.data(),s.unlock_password.size());
                    s.unlock_password.clear();
                    explicit_bzero(text,sizeof text);
                    return;
                }
                if(!s.password_keyboard.text(s.xkb_context_,s.key_state,key,text,sizeof text)){s.unlock_status="Password keyboard unavailable";s.lock_dirty=true;explicit_bzero(text,sizeof text);return;}
                if(!s.auth.busy()){if(key==KEY_ENTER){s.unlock_status="Checking password...";s.auth.start(s.unlock_password);}else if(key==KEY_ESC){explicit_bzero(s.unlock_password.data(),s.unlock_password.size());s.unlock_password.clear();}else if(key==KEY_BACKSPACE){if(!s.unlock_password.empty()){size_t at=s.unlock_password.size()-1;while(at>0&&(static_cast<unsigned char>(s.unlock_password[at])&0xc0)==0x80)--at;explicit_bzero(s.unlock_password.data()+at,s.unlock_password.size()-at);s.unlock_password.resize(at);}}else if(!ctrl&&static_cast<unsigned char>(text[0])>=32&&text[0]!=127&&s.unlock_password.size()+strlen(text)<=128)s.unlock_password+=text;}
                explicit_bzero(text,sizeof text);s.lock_dirty=true;return;
            }
            std::string composed=text;if(!ctrl&&s.compose&&s.key_state&&s.compose->feed(xkb_state_key_get_one_sym(s.key_state,key+8),composed)){snprintf(text,sizeof text,"%s",composed.c_str());if(composed.empty())return;}
            if(key==KEY_F10)event("F10_DELIVERED","role=launcher");
            if(key==KEY_F3){s.desktop_ui->close_menu();s.notifications.visible=!s.notifications.visible;event("NOTIFICATION_VIEW",s.notifications.visible?"open=1":"open=0");s.dirty=true;return;}
            if(s.notifications.visible){if(key==KEY_ESC)s.notifications.visible=false;else if(key==KEY_DELETE)s.notifications.dismiss();s.dirty=true;return;}
            s.desktop_ui->key(key,text,ctrl,shift,alt);s.dirty=true;return;
        }
        if(key==KEY_F10){event("F10_DELIVERED", "role="+std::string(s.launcher?"launcher":(s.picker?"picker":"settings"))+" activated="+(s.activated?"1":"0"));s.maximize();return;}
        if(key==KEY_M && !s.launcher && !s.picker){s.minimize();return;}
        if(!s.picker&&!s.keyboard_settings.section&&key==KEY_W&&runtime_settings::supported()){s.windows_support();return;}
        if(!s.picker&&s.keyboard_settings.key(key,s.key_state&&xkb_state_mod_name_is_active(s.key_state,XKB_MOD_NAME_SHIFT,XKB_STATE_MODS_EFFECTIVE)>0)){s.dirty=true;return;}
        if(s.launcher && (key==KEY_ENTER || key==KEY_SPACE)){s.toggle("keyboard");return;}
        if (s.picker && key==KEY_ESC){s.portal.choose(false);s.running=false;}
        else if (key==KEY_O && !s.picker && !s.launcher){s.portal.request();s.dirty=true;}
        else if (key == KEY_ESC) s.logout("escape");
        else if (key == KEY_TAB) { s.focus_logout = !s.focus_logout; s.dirty = true; event("FOCUS",std::string("pending=")+(s.ipc.busy() ? "1" : "0")); }
        else if (key == KEY_ENTER && s.focus_logout) s.logout("enter");
        else if (key == KEY_SPACE || key == KEY_ENTER) s.toggle("keyboard");
    },
    [](void* p, wl_keyboard*, uint32_t, uint32_t depressed, uint32_t latched, uint32_t locked, uint32_t group) {auto&s=*static_cast<Session*>(p);if(s.key_state)xkb_state_update_mask(s.key_state,depressed,latched,locked,0,0,group);event("KEY_MODIFIERS","depressed="+std::to_string(depressed)+" latched="+std::to_string(latched)+" locked="+std::to_string(locked)+" group="+std::to_string(group));},
    [](void*, wl_keyboard*, int32_t, int32_t) {}
};
static const wl_pointer_listener pointer_listener{
    [](void* p, wl_pointer* pointer, uint32_t serial, wl_surface*, wl_fixed_t x, wl_fixed_t y) {
        auto& s = *static_cast<Session*>(p); s.px = wl_fixed_to_double(x); s.py = wl_fixed_to_double(y);
        if (s.cursor_surface) wl_pointer_set_cursor(pointer, serial, s.cursor_surface, 1, 1);
    },
    [](void*, wl_pointer*, uint32_t, wl_surface*) {},
    [](void* p, wl_pointer*, uint32_t, wl_fixed_t x, wl_fixed_t y) {
        auto& s = *static_cast<Session*>(p); s.px = wl_fixed_to_double(x); s.py = wl_fixed_to_double(y);
    },
    [](void* p, wl_pointer*, uint32_t serial, uint32_t event_ms, uint32_t button, uint32_t state) {
        if (button != BTN_LEFT || state != WL_POINTER_BUTTON_STATE_PRESSED) return;
        auto& s = *static_cast<Session*>(p);
        if(s.launcher&&s.locked)return;

        if(s.launcher&&s.notifications.visible)return;
        if(s.launcher){s.desktop_ui->click(s.px,s.py,s.width,s.height,event_ms);s.dirty=true;return;}
        if(!s.picker){
            if(s.py>=32 && s.py<88 && s.px>=s.width-204 && s.px<s.width-156){s.minimize();return;}
            if(s.py>=32 && s.py<88 && s.px>=s.width-148 && s.px<s.width-100){s.maximize();return;}
            if(s.py>=32 && s.py<88 && s.px>=s.width-92 && s.px<s.width-36){s.logout("pointer");return;}
            if(s.py<100 && s.px>=116 && s.px<s.width-220){event("WINDOW_REQUEST","action=move");xdg_toplevel_move(s.top,s.seat,serial);return;}
            if(s.px>=s.width-28 && s.py>=s.height-28){event("WINDOW_REQUEST","action=resize");xdg_toplevel_resize(s.top,s.seat,serial,XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM_RIGHT);return;}
        }
        if(!s.picker&&!s.keyboard_settings.section&&runtime_settings::supported()&&s.px>=464&&s.px<s.width-48&&s.py>=304&&s.py<416){s.windows_support();return;}
        if(!s.picker&&s.keyboard_settings.click(s.px,s.py,s.width)){s.dirty=true;return;}
        if(s.picker){
            if(s.in_logout()){s.portal.choose(false);s.running=false;}
            else if(s.px>=48 && s.px<s.width-48 && s.py>=304 && s.py<416){s.portal.choose(true);s.running=false;}
        }
        else if (s.picker && s.in_logout()) s.logout("pointer");
        else if(s.px>=48 && s.px<s.width-48 && s.py>=450 && s.py<560){s.portal.request();s.dirty=true;}
        else if (s.px >= 48 && s.px < 448 && s.py >= 304 && s.py < 416) s.toggle("pointer");
    },
    [](void*, wl_pointer*, uint32_t, uint32_t, wl_fixed_t) {},
    [](void*, wl_pointer*) {},
    [](void*, wl_pointer*, uint32_t) {},
    [](void*, wl_pointer*, uint32_t, uint32_t) {},
    [](void*, wl_pointer*, uint32_t, int32_t) {},
    nullptr, nullptr
};
static const wl_seat_listener seat_listener{
    [](void* p, wl_seat* seat, uint32_t caps) {
        auto& s = *static_cast<Session*>(p);
        if ((caps & WL_SEAT_CAPABILITY_KEYBOARD) && !s.keyboard) {
            s.keyboard = wl_seat_get_keyboard(seat); wl_keyboard_add_listener(s.keyboard, &keyboard_listener, &s);
        } else if (!(caps & WL_SEAT_CAPABILITY_KEYBOARD) && s.keyboard) {
            wl_keyboard_destroy(s.keyboard); s.keyboard = nullptr;
        }
        if ((caps & WL_SEAT_CAPABILITY_POINTER) && !s.pointer) {
            s.pointer = wl_seat_get_pointer(seat); wl_pointer_add_listener(s.pointer, &pointer_listener, &s);
        } else if (!(caps & WL_SEAT_CAPABILITY_POINTER) && s.pointer) {
            wl_pointer_destroy(s.pointer); s.pointer = nullptr;
        }
    },
    [](void*, wl_seat*, const char*) {}
};
static const xdg_wm_base_listener wm_listener{
    [](void*, xdg_wm_base* wm, uint32_t serial) { xdg_wm_base_pong(wm, serial); }
};
static const wl_output_listener output_listener{
    [](void*,wl_output*,int32_t,int32_t,int32_t,int32_t,int32_t,const char*,const char*,int32_t){},
    [](void* p,wl_output*,uint32_t flags,int32_t w,int32_t h,int32_t){
        auto& s=*static_cast<Session*>(p);
        if(flags&WL_OUTPUT_MODE_CURRENT){
            s.physical_width=w;s.physical_height=h;
        }
    },
    [](void* p,wl_output*){auto&s=*static_cast<Session*>(p);s.output_width=s.physical_width/s.output_scale;s.output_height=s.physical_height/s.output_scale;if(s.output_width<1024||s.output_height<768||s.output_width>1920||s.output_height>1200){event("ERROR","unsupported-logical-output");s.failed=true;s.running=false;}event("OUTPUT","logical="+std::to_string(s.output_width)+"x"+std::to_string(s.output_height)+" scale="+std::to_string(s.output_scale));},[](void*p,wl_output*,int32_t scale){auto&s=*static_cast<Session*>(p);if(scale<1||scale>2){s.failed=true;s.running=false;return;}s.output_scale=scale;},
    [](void*,wl_output*,const char*){},[](void*,wl_output*,const char*){}
};
static const wl_registry_listener registry_listener{
    [](void* p, wl_registry* r, uint32_t name, const char* interface, uint32_t version) {
        auto& s = *static_cast<Session*>(p);
        if (!std::strcmp(interface,"wl_output") && !s.output){s.output=static_cast<wl_output*>(wl_registry_bind(r,name,&wl_output_interface,std::min(version,2u)));wl_output_add_listener(s.output,&output_listener,&s);}
        else if(s.launcher && !std::strcmp(interface,"weston_desktop_shell")){s.desktop=static_cast<weston_desktop_shell*>(wl_registry_bind(r,name,&weston_desktop_shell_interface,1));s.listen_desktop();}
        else if (!std::strcmp(interface, "wl_compositor")) s.compositor = static_cast<wl_compositor*>(wl_registry_bind(r, name, &wl_compositor_interface, std::min(version, 4u)));
        else if (!std::strcmp(interface, "wl_shm")) s.shm = static_cast<wl_shm*>(wl_registry_bind(r, name, &wl_shm_interface, 1));
        else if (!std::strcmp(interface, "xdg_wm_base")) {
            s.wm = static_cast<xdg_wm_base*>(wl_registry_bind(r, name, &xdg_wm_base_interface, 1));
            xdg_wm_base_add_listener(s.wm, &wm_listener, &s);
        } else if (!std::strcmp(interface, "wl_seat") && !s.seat) {
            s.seat = static_cast<wl_seat*>(wl_registry_bind(r, name, &wl_seat_interface, std::min(version, 5u)));
            wl_seat_add_listener(s.seat, &seat_listener, &s);
        }
    },
    [](void*, wl_registry*, uint32_t) {}
};
static const xdg_surface_listener surface_listener{
    [](void* p, xdg_surface* surface, uint32_t serial) {
        xdg_surface_ack_configure(surface, serial);
        auto& s = *static_cast<Session*>(p);
        if (!s.configured) s.dirty = true;
        s.configured = true;
    }
};
static const xdg_toplevel_listener top_listener{
    [](void* p, xdg_toplevel*, int32_t w, int32_t h, wl_array* states) {
        auto& s=*static_cast<Session*>(p);bool max=false,active=false;
        auto* begin=static_cast<uint32_t*>(states->data);
        for(size_t i=0;i<states->size/sizeof(uint32_t);++i){max|=begin[i]==XDG_TOPLEVEL_STATE_MAXIMIZED;active|=begin[i]==XDG_TOPLEVEL_STATE_ACTIVATED;}
        if(max&&!s.maximized){s.normal_width=s.width;s.normal_height=s.height;}
        if(!max&&s.maximized){if(w==0)w=s.normal_width;if(h==0)h=s.normal_height;}
        int oldw=s.width,oldh=s.height;
        // Normal configure sizes are suggestions; enforce our content minimum
        // even when a compositor ignores the advertised min_size hint.
        if(w>0)s.width=(!max&&w<(s.launcher?1024:640))?(s.launcher?1024:640):w;
        if(h>0)s.height=(!max&&h<(s.launcher?768:600))?(s.launcher?768:600):h;
        s.maximized=max;if(s.activated!=active)s.dirty=true;s.activated=active;s.accessibility.active(s.locked||active);
        if(s.width!=oldw||s.height!=oldh)s.dirty=true;
        event("CONFIGURE","role="+std::string(s.launcher?"launcher":(s.picker?"picker":"settings"))+" width="+std::to_string(s.width)+" height="+std::to_string(s.height)+" maximized="+(max?"1":"0")+" activated="+(active?"1":"0"));
        if(s.width<640||s.height<(s.launcher?420:600)||s.width>1920||s.height>1200){event("ERROR","unsupported-output-size");s.failed=true;s.running=false;}
    },
    [](void* p, xdg_toplevel*) { static_cast<Session*>(p)->logout("compositor"); },
    nullptr, nullptr
};
static const weston_desktop_shell_listener desktop_listener{
    [](void* p,weston_desktop_shell*,uint32_t,wl_surface*,int32_t w,int32_t h){
        auto& s=*static_cast<Session*>(p);
        if(w!=s.output_width||h!=s.output_height){event("ERROR","unsupported-desktop-output");s.failed=true;s.running=false;}
    },
    [](void* p,weston_desktop_shell*){auto&s=*static_cast<Session*>(p);s.accessibility.conceal();s.lock_pending=true;},
    [](void*,weston_desktop_shell*,uint32_t){}
};
void Session::end_session(){lock();accessibility.conceal();event("SESSION_LOGOUT");auth.logout();running=false;}
void Session::lock(){
 if(locked)return;
 locked=true;auth.lock();if(desktop_ui)desktop_ui->close_menu();accessibility.conceal();accessibility.active(true);lock_dirty=true;notifications.visible=false;unlock_password.clear();unlock_status="Enter your session password";
 lock_surface=wl_compositor_create_surface(compositor);weston_desktop_shell_set_lock_surface(desktop,lock_surface);event("LOCK_REQUESTED");
}
void Session::render_lock(){
 if(!locked||!lock_dirty||lock_frame||(!auth.logged_in&&!configured))return;
 auto* target=lock_surface?lock_surface:surface;
 Buffer*b=nullptr;for(auto&v:lock_buffers)if(!v->busy){b=v.get();break;}
 if(!b){if(lock_buffers.size()>=2)return;auto v=std::make_unique<Buffer>();v->size=size_t(output_width)*output_height*4;int fd=memfd_create("zuno-lock",MFD_CLOEXEC);if(fd<0||ftruncate(fd,off_t(v->size)))throw std::runtime_error("lock allocation");v->data=mmap(nullptr,v->size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);if(v->data==MAP_FAILED)throw std::runtime_error("lock mapping");auto*pool=wl_shm_create_pool(shm,fd,int(v->size));v->object=wl_shm_pool_create_buffer(pool,0,output_width,output_height,output_width*4,WL_SHM_FORMAT_XRGB8888);wl_shm_pool_destroy(pool);close(fd);wl_buffer_add_listener(v->object,&buffer_listener,v.get());b=v.get();lock_buffers.push_back(std::move(v));}
 auto*image=cairo_image_surface_create_for_data(static_cast<unsigned char*>(b->data),CAIRO_FORMAT_RGB24,output_width,output_height,output_width*4);auto*c=cairo_create(image);bool bright=desktop_ui&&desktop_ui->light;const auto&skin=zuno_skin::palette(bright);zuno_skin::image_wallpaper(c,output_width,output_height,bright,desktop_ui&&desktop_ui->theme,desktop_ui?desktop_ui->wallpaper_id():0);
 auto clock=zuno_skin::clock();cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);
 auto clock_text=[&](double y,int size,const std::string&value){cairo_set_font_size(c,size);cairo_text_extents_t e{};cairo_text_extents(c,value.c_str(),&e);cairo_new_path(c);cairo_move_to(c,output_width-40-e.width-e.x_bearing,y);cairo_text_path(c,value.c_str());cairo_set_source_rgba(c,0,0,0,.55);cairo_set_line_width(c,2.2);cairo_stroke_preserve(c);cairo_set_source_rgb(c,1,1,1);cairo_fill(c);};
 clock_text(108,56,clock.time);clock_text(145,17,clock.date);
 int cy=output_height-300,cw=std::min(600,output_width-72);zuno_skin::panel(c,36,cy,cw,240,skin.surface,skin.border,22);zuno_skin::source(c,skin.text);
 cairo_set_font_size(c,30);cairo_move_to(c,60,cy+60);cairo_show_text(c,auth.logged_in?"ZunoOS is locked":"Welcome to ZunoOS");cairo_set_font_size(c,18);cairo_move_to(c,60,cy+103);cairo_show_text(c,unlock_status.c_str());std::string masked;for(unsigned char ch:unlock_password)if((ch&0xc0)!=0x80)masked+='*';cairo_move_to(c,60,cy+151);cairo_show_text(c,masked.c_str());cairo_set_font_size(c,14);cairo_move_to(c,60,cy+202);cairo_show_text(c,auth.logged_in?"English (US). Enter unlocks.":"English (US). Enter signs in.");
 accessibility.active(true);accessibility.begin(auth.logged_in?"ZunoOS locked":"ZunoOS sign-in",100,output_width,output_height);accessibility.label(output_width-360,70,56,clock.time);accessibility.label(output_width-360,145,17,clock.date);accessibility.label(60,cy+60,30,auth.logged_in?"ZunoOS is locked":"Welcome to ZunoOS");accessibility.label(60,cy+103,18,unlock_status);accessibility.entry(60,cy+119,cw-48,48,"Session password","",true,true);accessibility.action(60,cy+170,cw-48,40,auth.logged_in?"Unlock":"Sign in",[this]{if(locked&&!auth.busy()){unlock_status="Checking password...";auth.start(unlock_password);lock_dirty=true;}},false,!auth.busy());accessibility.end();

 cairo_destroy(c);cairo_surface_flush(image);cairo_surface_destroy(image);
 lock_frame=wl_surface_frame(target);static const wl_callback_listener listener{[](void*p,wl_callback*cb,uint32_t){auto&s=*static_cast<Session*>(p);wl_callback_destroy(cb);s.lock_frame=nullptr;if(!s.auth.logged_in&&s.first_frame){s.first_frame=false;event("FRAME","kind=initial-login");event("GREETER_FRAME");}}};wl_callback_add_listener(lock_frame,&listener,this);b->busy=true;lock_dirty=false;wl_surface_attach(target,b->object,0,0);wl_surface_damage_buffer(target,0,0,output_width,output_height);wl_surface_commit(target);if(!ready_sent){weston_desktop_shell_desktop_ready(desktop);ready_sent=true;event("GREETER_READY");}event("LOCK_DRAW");
}
void Session::listen_desktop(){weston_desktop_shell_add_listener(desktop,&desktop_listener,this);}
void Session::make_background(){
    if(!desktop||!output)throw std::runtime_error("desktop protocol or output unavailable");
    background=wl_compositor_create_surface(compositor);
    grab_surface=wl_compositor_create_surface(compositor);
    weston_desktop_shell_set_grab_surface(desktop,grab_surface);
    weston_desktop_shell_set_background(desktop,output,background);
    backdrop=std::make_unique<Buffer>();backdrop->size=static_cast<size_t>(output_width)*output_height*4;
    int fd=memfd_create("zuno-desktop",MFD_CLOEXEC);
    if(fd<0)throw std::runtime_error("desktop memfd");
    if(ftruncate(fd,static_cast<off_t>(backdrop->size))<0){close(fd);throw std::runtime_error("desktop sizing");}
    backdrop->data=mmap(nullptr,backdrop->size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    if(backdrop->data==MAP_FAILED){close(fd);throw std::runtime_error("desktop mapping");}
    auto* pool=wl_shm_create_pool(shm,fd,static_cast<int32_t>(backdrop->size));
    backdrop->object=wl_shm_pool_create_buffer(pool,0,output_width,output_height,output_width*4,WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);close(fd);
    auto* image=cairo_image_surface_create_for_data(static_cast<unsigned char*>(backdrop->data),CAIRO_FORMAT_RGB24,output_width,output_height,output_width*4);
    auto* c=cairo_create(image);cairo_set_source_rgb(c,.08,.15,.18);cairo_paint(c);
    cairo_set_source_rgb(c,.65,.80,.79);cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);cairo_set_font_size(c,16);cairo_move_to(c,32,output_height-30);cairo_show_text(c,"ZunoOS   Alt Tab switches windows");
    cairo_destroy(c);cairo_surface_flush(image);cairo_surface_destroy(image);
    wl_surface_attach(background,backdrop->object,0,0);wl_surface_damage_buffer(background,0,0,output_width,output_height);wl_surface_commit(background);
}
void Session::init() {
    display = wl_display_connect(nullptr);
    if (!display) throw std::runtime_error("Wayland connection failed");
    registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &registry_listener, this);
    if (wl_display_roundtrip(display) < 0 || !compositor || !shm || !wm || !seat)
        throw std::runtime_error("missing required Wayland globals");
    if(wl_display_roundtrip(display)<0||failed)throw std::runtime_error("output discovery failed");
    accessibility.init(launcher?"ZunoOS Desktop":picker?"ZunoOS File Picker":"ZunoOS Settings");
    accessibility.dispatcher([this](double x,double y){if(launcher&&!locked&&!notifications.visible){desktop_ui->click(x,y,width,height);dirty=true;}else if(!launcher&&!picker&&keyboard_settings.click(x,y,width)){dirty=true;}});
    if(launcher){make_background();notifications.connect();lock();event("LOGIN_REQUIRED");}
    surface = wl_compositor_create_surface(compositor);
    xsurface = xdg_wm_base_get_xdg_surface(wm, surface);
    xdg_surface_add_listener(xsurface, &surface_listener, this);
    top = xdg_surface_get_toplevel(xsurface);
    xdg_toplevel_add_listener(top, &top_listener, this);
    xdg_toplevel_set_title(top, launcher ? "ZunoOS Launcher" : (picker ? "ZunoOS file picker" : "ZunoOS Settings"));
    xdg_toplevel_set_app_id(top, launcher ? "org.zunoos.launcher" : (picker ? "org.zunoos.picker" : "org.zunoos.settings"));
    xdg_toplevel_set_min_size(top,launcher?1024:640,launcher?768:600);
    logo = cairo_image_surface_create_from_png("/usr/share/zunoos/branding/symbol.png");
    if (cairo_surface_status(logo) != CAIRO_STATUS_SUCCESS) throw std::runtime_error("branding PNG unavailable");
    cursor = std::make_unique<Buffer>();
    cursor->size = 24*32*4;
    int cursor_fd = memfd_create("zuno-cursor", MFD_CLOEXEC);
    if (cursor_fd < 0) throw std::runtime_error("cursor memfd failed");
    if (ftruncate(cursor_fd, static_cast<off_t>(cursor->size)) < 0) { close(cursor_fd); throw std::runtime_error("cursor sizing failed"); }
    cursor->data = mmap(nullptr,cursor->size,PROT_READ|PROT_WRITE,MAP_SHARED,cursor_fd,0);
    if (cursor->data == MAP_FAILED) { close(cursor_fd); throw std::runtime_error("cursor mapping failed"); }
    auto* cursor_pool = wl_shm_create_pool(shm,cursor_fd,static_cast<int32_t>(cursor->size));
    cursor->object = wl_shm_pool_create_buffer(cursor_pool,0,24,32,24*4,WL_SHM_FORMAT_ARGB8888);
    wl_shm_pool_destroy(cursor_pool); close(cursor_fd);
    auto* ci = cairo_image_surface_create_for_data(static_cast<unsigned char*>(cursor->data),CAIRO_FORMAT_ARGB32,24,32,24*4);
    auto* cc = cairo_create(ci);
    cairo_move_to(cc,1,1); cairo_line_to(cc,1,24); cairo_line_to(cc,7,18); cairo_line_to(cc,12,28);
    cairo_line_to(cc,17,26); cairo_line_to(cc,12,16); cairo_line_to(cc,21,16); cairo_close_path(cc);
    cairo_set_source_rgb(cc,1,1,1); cairo_fill_preserve(cc); cairo_set_source_rgb(cc,.05,.1,.1); cairo_set_line_width(cc,1.5); cairo_stroke(cc);
    cairo_destroy(cc); cairo_surface_flush(ci); cairo_surface_destroy(ci);
    cursor_surface = wl_compositor_create_surface(compositor);
    wl_surface_attach(cursor_surface,cursor->object,0,0); wl_surface_damage_buffer(cursor_surface,0,0,24,32); wl_surface_commit(cursor_surface);
    if(launcher)xdg_toplevel_set_maximized(top);
    wl_surface_commit(surface);
    if(!picker&&!launcher){ipc.get();keyboard_settings.client.request();}
    event("CONNECTED", "uid=" + std::to_string(getuid()));
}
void Session::render() {
    if (locked || !configured || !dirty || frame || !running) return;
    // Retire resized buffers only after compositor release; never write a busy buffer.
    std::erase_if(buffers, [this](const auto& b) { return !b->busy && (b->width != width || b->height != height); });
    Buffer* b = nullptr;
    for (auto& candidate : buffers) if (!candidate->busy && candidate->width == width && candidate->height == height) { b = candidate.get(); break; }
    if (!b) {
        if (buffers.size() >= 4) throw std::runtime_error("buffer generation limit");
        auto fresh = std::make_unique<Buffer>();
        fresh->width = width; fresh->height = height; fresh->size = size_t(width) * size_t(height) * 4;
        int fd = memfd_create("zuno-surface", MFD_CLOEXEC);
        if (fd < 0) throw std::runtime_error("memfd failed");
        if (ftruncate(fd, static_cast<off_t>(fresh->size)) < 0) { close(fd); throw std::runtime_error("buffer sizing failed"); }
        fresh->data = mmap(nullptr, fresh->size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (fresh->data == MAP_FAILED) { close(fd); throw std::runtime_error("buffer mapping failed"); }
        auto* pool = wl_shm_create_pool(shm, fd, static_cast<int32_t>(fresh->size));
        fresh->object = wl_shm_pool_create_buffer(pool, 0, width, height, width * 4, WL_SHM_FORMAT_ARGB8888);
        wl_shm_pool_destroy(pool); close(fd);
        wl_buffer_add_listener(fresh->object, &buffer_listener, fresh.get());
        b = fresh.get(); buffers.push_back(std::move(fresh));
    }
    auto* image = cairo_image_surface_create_for_data(static_cast<unsigned char*>(b->data), CAIRO_FORMAT_ARGB32, width, height, width * 4);
    auto* c = cairo_create(image);
    accessibility.active(activated);
    accessibility.begin(launcher?(notifications.visible?"ZunoOS Notifications":"ZunoOS Desktop"):(picker?"ZunoOS File Picker":"ZunoOS Settings"),launcher?(notifications.visible?200:desktop_ui->page):0,width,height);
    zuno::ax::capture=launcher&&notifications.visible?nullptr:&accessibility;
    bool bright=launcher?desktop_ui->light:zuno_skin::read_light();const auto&skin=zuno_skin::palette(bright);
    if(launcher&&published_skin!=int(bright)){bool ok=zuno_skin::publish(bright);published_skin=int(bright);event("SKIN_PUBLISH",std::string("light=")+(bright?"1":"0")+" ok="+(ok?"1":"0"));}
    if(!launcher)event("SKIN_WINDOW",std::string("role=")+(picker?"picker":"settings")+" light="+(bright?"1":"0"));
    auto box = [c,&skin](double x, double y, double w, double h, double r, double g, double blue) {
        (void)g;(void)blue;auto fill=r==1?skin.surface:r==.96?skin.background:r==.70||r==.72?skin.selected:skin.button;zuno_skin::panel(c,x,y,w,h,fill,skin.border,h>120?0:12);
    };
    auto text = [c,&skin](double x, double y, double size, const char* value, bool muted = false) {
        cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);
        cairo_set_font_size(c,size); zuno_skin::source(c,muted?skin.muted:skin.text);
        cairo_move_to(c,x,y); cairo_show_text(c,value);if(zuno::ax::capture)zuno::ax::capture->label(x,y,int(size),value);
    };
    if(launcher){desktop_ui->draw(c,width,height,logo);zuno::ax::capture=&accessibility;notifications.draw(c,width,height,bright);

    if(notifications.visible){accessibility.action(40,150,180,30,"Dismiss notifications",[this]{notifications.dismiss();dirty=true;});accessibility.action(230,150,180,30,"Close notifications",[this]{notifications.visible=false;dirty=true;});}
    }else{
    box(0,0,width,height,.96,.97,.96);
    box(0,0,width,120,1,1,1);
    cairo_save(c); cairo_translate(c,48,34); cairo_scale(c,52.0/cairo_image_surface_get_width(logo),52.0/cairo_image_surface_get_height(logo));
    cairo_set_source_surface(c,logo,0,0); cairo_paint(c); cairo_restore(c);
    text(116,70,30,"ZunoOS");
    if(!launcher){
        if(picker){box(width-204,32,168,56,focus_logout?.72:.88,.94,.92);text(width-170,67,18,"Cancel");}
        else{box(width-204,32,48,56,.88,.94,.92);text(width-188,67,18,"_");box(width-148,32,48,56,.88,.94,.92);text(width-138,67,16,maximized?"<>":"[]");box(width-92,32,56,56,.96,.84,.82);text(width-72,67,18,"X");}
    }
    text(48,200,38,launcher ? "Applications" : (picker ? "Open a document" : keyboard_settings.section?"Keyboard":"System Settings"));
    text(48,243,18,launcher ? "Small native apps for your desktop" : (picker ? "ZunoOS trusted picker   Read only access" : keyboard_settings.section?"Choose an input language":"Make ZunoOS feel right for you"),true);
    if(!picker&&!launcher&&keyboard_settings.section){keyboard_settings.draw(c,width,height,bright);}else{
    box(48,304,400,112,selected ? .70 : .86,.93,.90);
    text(72,348,22,!ipc.available ? (ipc.busy() ? "Loading settings" : "Service unavailable") : (selected ? "Reduced motion is on" : "Reduced motion is off"));
    text(72,382,16,ipc.available ? "Click or press Space to change" : "Click or press Space to retry",true);
    if(!picker&&!launcher&&runtime_settings::supported()){
        box(464,304,width-512,112,.86,.93,.90);
        text(478,348,width<720?16:21,width<720?"Windows":"Windows apps");
        text(478,382,14,runtime_error?"Retry [W]":width<720?"Manage [W]":"Manage support   [W]",true);
    }
    if(picker)text(48,height-90,16,picker ? "Enter opens the selected file. Escape cancels." : "Tab + Enter or Escape closes this app.",true);
    if(picker)text(48,height-56,14,picker ? "ZUNOOS FILE PICKER" : "NATIVE APPLICATION PREVIEW",true);
    if(picker){
        box(48,304,width-96,112,.86,.93,.90);text(72,348,22,"welcome.txt");text(72,382,16,"Enter to open   Escape to cancel",true);
    }else if(!launcher){
        box(48,450,width-96,112,.88,.94,.92);text(72,486,20,"Open document   Press O");text(72,530,15,portal.status.c_str(),true);
    }
    }
    if(!launcher&&!picker&&!keyboard_settings.section)keyboard_settings.draw(c,width,height,bright);
    if(launcher){
        box(0,245,width,height-245,.96,.97,.96);
        box(48,250,width-96,100,focus_logout?.88:.70,.93,.90);text(72,290,24,"Settings");text(72,326,16,"Preferences and document access",true);
        box(48,365,width-96,55,focus_logout?.70:.88,.93,.90);text(72,400,19,"Close Settings");
        text(48,height-25,14,control.status.c_str(),true);
    }else if(!picker){text(48,height-18,14,"F10 maximize or restore   M minimize   Alt Tab switch",true);text(width-22,height-12,16,"/");}
    }
    if(!launcher){
      if(picker){accessibility.action(48,304,width-96,112,"Open welcome.txt",[this]{portal.choose(true);running=false;});accessibility.action(width-204,32,168,56,"Cancel picker",[this]{logout("accessibility");});}
      else{if(!keyboard_settings.section){if(runtime_settings::supported())accessibility.action(464,304,width-512,112,"Manage Windows apps",[this]{windows_support();});accessibility.action(48,304,400,112,"Reduced motion",[this]{toggle("accessibility");dirty=true;},selected,ipc.available&&!ipc.busy(),true);accessibility.action(48,450,width-96,112,"Open document",[this]{portal.request();dirty=true;});}accessibility.action(width-204,32,48,56,"Minimize window",[this]{minimize();});accessibility.action(width-148,32,48,56,maximized?"Restore window":"Maximize window",[this]{maximize();});accessibility.action(width-92,32,56,56,"Close window",[this]{logout("accessibility");});}
    }
    if(!launcher){if(picker){if(focus_logout)accessibility.focus(width-204,32,168,56);else accessibility.focus(48,304,width-96,112);}else if(focus_logout)accessibility.focus(width-92,32,56,56);else if(!keyboard_settings.section)accessibility.focus(48,304,400,112);}
    zuno::ax::capture=nullptr;
    const auto status = cairo_status(c);
    cairo_destroy(c); cairo_surface_flush(image); cairo_surface_destroy(image);
    if (status != CAIRO_STATUS_SUCCESS) throw std::runtime_error("Cairo rendering failed");
    accessibility.end();
    b->busy = true; dirty = false; ++draws;
    frame = wl_surface_frame(surface); wl_callback_add_listener(frame,&frame_listener,this);
    wl_surface_attach(surface,b->object,0,0); wl_surface_damage_buffer(surface,0,0,width,height); wl_surface_commit(surface);
    if(launcher&&!ready_sent){weston_desktop_shell_desktop_ready(desktop);ready_sent=true;event("DESKTOP_READY");}
    event("DRAW", "count=" + std::to_string(draws) + " buffers=" + std::to_string(buffers.size()) + " pending=" + (ipc.busy() ? "1" : "0"));
}
int main(int argc,char** argv) {
    try {
        bool picker=argc==2 && std::strcmp(argv[1],"--picker")==0;
        bool launcher=std::string(argv[0]).ends_with("zuno-shell");
        Session session(launcher,picker);
        session.init();
        while (session.running) {
            session.pump_ipc(); session.render_lock();session.render();
            if (!session.running) break;
            while (wl_display_prepare_read(session.display)!=0) {
                if (wl_display_dispatch_pending(session.display)<0) throw std::runtime_error("Wayland disconnected");
                session.pump_ipc(); session.render_lock();session.render();
            }
            int flush=wl_display_flush(session.display);
            if (flush<0 && errno!=EAGAIN) { wl_display_cancel_read(session.display); throw std::runtime_error("Wayland flush failed"); }
            std::vector<pollfd> fds{{wl_display_get_fd(session.display),static_cast<short>(POLLIN|(flush<0 ? POLLOUT : 0)),0},
                          {session.ipc.fd(),static_cast<short>(POLLIN|(session.ipc.writing() ? POLLOUT : 0)),0},
                          {session.portal.fd(),POLLIN,0},{session.control.fd(),POLLIN,0},{session.launcher&&session.auth.logged_in?session.desktop_ui->fd():-1,POLLIN,0},{session.launcher?session.notifications.fd():-1,POLLIN,0},{session.launcher?session.auth.fd():-1,POLLIN,0},{session.theme_watch,POLLIN,0},{session.launcher?session.notifications.keyboard_fd():-1,POLLIN,0},{session.keyboard_settings.client.fd(),static_cast<short>(POLLIN|(session.keyboard_settings.client.writing()?POLLOUT:0)),0}};
            int a=session.ipc.timeout_ms(),b=session.portal.timeout();
            int timeout=a<0 ? b : (b<0 ? a : std::min(a,b));
            int kt=session.keyboard_settings.client.timeout();if(kt>=0)timeout=timeout<0?kt:std::min(timeout,kt);
            int c=session.control.timeout();if(c>=0)timeout=timeout<0?c:std::min(timeout,c);
            if(session.launcher&&session.auth.logged_in){int d=session.desktop_ui->timeout();if(d>=0)timeout=timeout<0?d:std::min(timeout,d);}
            if(session.launcher){int d=session.notifications.timeout();if(d>=0)timeout=timeout<0?d:std::min(timeout,d);}
            if(session.launcher){int d=session.auth.timeout();if(d>=0)timeout=timeout<0?d:std::min(timeout,d);}
            if(session.launcher){int d=zuno_skin::clock_timeout();timeout=timeout<0?d:std::min(timeout,d);}
            size_t ax_start=fds.size();int ax_timeout=session.accessibility.prepare(fds);if(ax_timeout>=0)timeout=timeout<0?ax_timeout:std::min(timeout,ax_timeout);
            int ready=poll(fds.data(),fds.size(),timeout);
            if (ready<0) { wl_display_cancel_read(session.display); if (errno==EINTR){session.accessibility.dispatch(fds,ax_start);continue;} throw std::runtime_error("poll failed"); }
            if (fds[0].revents&POLLIN) {
                if (wl_display_read_events(session.display)<0) throw std::runtime_error("Wayland disconnected");
            } else wl_display_cancel_read(session.display);
            if (fds[0].revents&(POLLHUP|POLLERR|POLLNVAL)) throw std::runtime_error("Wayland disconnected");
            if (wl_display_dispatch_pending(session.display)<0) throw std::runtime_error("Wayland disconnected");
            session.accessibility.dispatch(fds,ax_start);
        }
        event("EXIT", session.failed ? "clean=0" : "clean=1");
        return session.failed ? 1 : 0;
    } catch (const std::exception& e) {
        event("ERROR",e.what()); return 1;
    }
}
