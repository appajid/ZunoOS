// ZunoOS M6 desktop increment. Production code: C++20, Wayland + Cairo, no toolkit daemon.
#define _GNU_SOURCE 1
#include <wayland-client.h>
#include "ipc.hpp"
#include "portal.hpp"
#include "control.hpp"
#include "desktop-shell-client-protocol.h"
#include <poll.h>
#include "xdg-shell-client-protocol.h"
#include <cairo/cairo.h>
#include <linux/input-event-codes.h>
#include <sys/mman.h>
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
    std::printf("ZUNO_M6 %s mono=%.6f %s\n", name,
                double(ts.tv_sec) + double(ts.tv_nsec) / 1e9, detail.c_str());
    std::fflush(stdout);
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
    zuno::Ipc ipc;
    Portal portal;
    bool picker{}, launcher{}, maximized{}, activated{};
    int normal_width{800}, normal_height{680};
    wl_output* output{};
    weston_desktop_shell* desktop{};
    wl_surface* background{};
    wl_surface* grab_surface{};
    bool ready_sent{};
    std::unique_ptr<Buffer> backdrop;
    Session(bool l,bool p):ipc(!l&&!p),portal(!l&&!p),picker(p),launcher(l){width=l?720:800;height=l?480:680;normal_width=width;normal_height=height;}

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
    double px{}, py{};
    bool running{true}, configured{}, dirty{true}, selected{}, focus_logout{}, failed{};
    bool first_frame{true};
    unsigned draws{};
    unsigned actions{};
    cairo_surface_t* logo{};

    ~Session() {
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
        if(launcher){control.pump();if(control.changed){control.changed=false;dirty=true;}return;}
        if(picker)return;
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
    [](void*, wl_keyboard*, uint32_t, int32_t fd, uint32_t) { close(fd); },
    [](void* p, wl_keyboard*, uint32_t, wl_surface*, wl_array*) {auto& s=*static_cast<Session*>(p);event("FOCUS_ENTER",s.launcher?"role=launcher":(s.picker?"role=picker":"role=settings"));},
    [](void* p, wl_keyboard*, uint32_t, wl_surface*) {auto& s=*static_cast<Session*>(p);event("FOCUS_LEAVE",s.launcher?"role=launcher":(s.picker?"role=picker":"role=settings"));},
    [](void* p, wl_keyboard*, uint32_t, uint32_t, uint32_t key, uint32_t state) {
        if (state != WL_KEYBOARD_KEY_STATE_PRESSED) return;
        auto& s = *static_cast<Session*>(p);
        if(key==KEY_F10){s.maximize();return;}
        if(key==KEY_M && !s.launcher && !s.picker){s.minimize();return;}
        if(s.launcher && (key==KEY_ENTER || key==KEY_SPACE)){s.toggle("keyboard");return;}
        if (s.picker && key==KEY_ESC){s.portal.choose(false);s.running=false;}
        else if (key==KEY_O && !s.picker && !s.launcher){s.portal.request();s.dirty=true;}
        else if (key == KEY_ESC) s.logout("escape");
        else if (key == KEY_TAB) { s.focus_logout = !s.focus_logout; s.dirty = true; event("FOCUS",std::string("pending=")+(s.ipc.busy() ? "1" : "0")); }
        else if (key == KEY_ENTER && s.focus_logout) s.logout("enter");
        else if (key == KEY_SPACE || key == KEY_ENTER) s.toggle("keyboard");
    },
    [](void*, wl_keyboard*, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) {},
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
    [](void* p, wl_pointer*, uint32_t serial, uint32_t, uint32_t button, uint32_t state) {
        if (button != BTN_LEFT || state != WL_POINTER_BUTTON_STATE_PRESSED) return;
        auto& s = *static_cast<Session*>(p);
        if(s.launcher){
            if(s.px>=48 && s.px<s.width-48 && s.py>=250 && s.py<350){s.focus_logout=false;s.toggle("pointer");}
            else if(s.px>=48 && s.px<s.width-48 && s.py>=365 && s.py<420){s.focus_logout=true;s.toggle("pointer");}
            return;
        }
        if(!s.picker){
            if(s.py>=32 && s.py<88 && s.px>=s.width-204 && s.px<s.width-156){s.minimize();return;}
            if(s.py>=32 && s.py<88 && s.px>=s.width-148 && s.px<s.width-100){s.maximize();return;}
            if(s.py>=32 && s.py<88 && s.px>=s.width-92 && s.px<s.width-36){s.logout("pointer");return;}
            if(s.py<100 && s.px>=116 && s.px<s.width-220){event("WINDOW_REQUEST","action=move");xdg_toplevel_move(s.top,s.seat,serial);return;}
            if(s.px>=s.width-28 && s.py>=s.height-28){event("WINDOW_REQUEST","action=resize");xdg_toplevel_resize(s.top,s.seat,serial,XDG_TOPLEVEL_RESIZE_EDGE_BOTTOM_RIGHT);return;}
        }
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
    [](void*,wl_output*,uint32_t,int32_t,int32_t,int32_t){},
    [](void*,wl_output*){},[](void*,wl_output*,int32_t){},
    [](void*,wl_output*,const char*){},[](void*,wl_output*,const char*){}
};
static const wl_registry_listener registry_listener{
    [](void* p, wl_registry* r, uint32_t name, const char* interface, uint32_t version) {
        auto& s = *static_cast<Session*>(p);
        if (!std::strcmp(interface,"wl_output") && !s.output){s.output=static_cast<wl_output*>(wl_registry_bind(r,name,&wl_output_interface,1));wl_output_add_listener(s.output,&output_listener,&s);}
        else if(s.launcher && !std::strcmp(interface,"weston_desktop_shell")) s.desktop=static_cast<weston_desktop_shell*>(wl_registry_bind(r,name,&weston_desktop_shell_interface,1));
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
        if(w>0)s.width=(!max&&w<640)?640:w;
        if(h>0)s.height=(!max&&h<(s.launcher?420:600))?(s.launcher?420:600):h;
        s.maximized=max;s.activated=active;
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
        if(w!=1024||h!=768){event("ERROR","unsupported-desktop-output");s.failed=true;s.running=false;}
    },
    [](void*,weston_desktop_shell* d){weston_desktop_shell_unlock(d);event("LOCK_UNSUPPORTED");},
    [](void*,weston_desktop_shell*,uint32_t){}
};
void Session::make_background(){
    if(!desktop||!output)throw std::runtime_error("desktop protocol or output unavailable");
    weston_desktop_shell_add_listener(desktop,&desktop_listener,this);
    background=wl_compositor_create_surface(compositor);
    grab_surface=wl_compositor_create_surface(compositor);
    weston_desktop_shell_set_grab_surface(desktop,grab_surface);
    weston_desktop_shell_set_background(desktop,output,background);
    backdrop=std::make_unique<Buffer>();backdrop->size=1024*768*4;
    int fd=memfd_create("zuno-desktop",MFD_CLOEXEC);
    if(fd<0)throw std::runtime_error("desktop memfd");
    if(ftruncate(fd,static_cast<off_t>(backdrop->size))<0){close(fd);throw std::runtime_error("desktop sizing");}
    backdrop->data=mmap(nullptr,backdrop->size,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    if(backdrop->data==MAP_FAILED){close(fd);throw std::runtime_error("desktop mapping");}
    auto* pool=wl_shm_create_pool(shm,fd,static_cast<int32_t>(backdrop->size));
    backdrop->object=wl_shm_pool_create_buffer(pool,0,1024,768,4096,WL_SHM_FORMAT_XRGB8888);
    wl_shm_pool_destroy(pool);close(fd);
    auto* image=cairo_image_surface_create_for_data(static_cast<unsigned char*>(backdrop->data),CAIRO_FORMAT_RGB24,1024,768,4096);
    auto* c=cairo_create(image);cairo_set_source_rgb(c,.08,.15,.18);cairo_paint(c);
    cairo_set_source_rgb(c,.65,.80,.79);cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);cairo_set_font_size(c,16);cairo_move_to(c,32,738);cairo_show_text(c,"ZunoOS   Alt Tab switches windows");
    cairo_destroy(c);cairo_surface_flush(image);cairo_surface_destroy(image);
    wl_surface_attach(background,backdrop->object,0,0);wl_surface_damage_buffer(background,0,0,1024,768);wl_surface_commit(background);
}
void Session::init() {
    display = wl_display_connect(nullptr);
    if (!display) throw std::runtime_error("Wayland connection failed");
    registry = wl_display_get_registry(display);
    wl_registry_add_listener(registry, &registry_listener, this);
    if (wl_display_roundtrip(display) < 0 || !compositor || !shm || !wm || !seat)
        throw std::runtime_error("missing required Wayland globals");
    if(launcher)make_background();
    surface = wl_compositor_create_surface(compositor);
    xsurface = xdg_wm_base_get_xdg_surface(wm, surface);
    xdg_surface_add_listener(xsurface, &surface_listener, this);
    top = xdg_surface_get_toplevel(xsurface);
    xdg_toplevel_add_listener(top, &top_listener, this);
    xdg_toplevel_set_title(top, launcher ? "ZunoOS Launcher" : (picker ? "ZunoOS file picker" : "ZunoOS Settings"));
    xdg_toplevel_set_app_id(top, launcher ? "org.zunoos.launcher" : (picker ? "org.zunoos.picker" : "org.zunoos.settings"));
    xdg_toplevel_set_min_size(top,640,launcher?420:600);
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
    wl_surface_commit(surface);
    if(!picker&&!launcher)ipc.get();
    event("CONNECTED", "uid=" + std::to_string(getuid()));
}
void Session::render() {
    if (!configured || !dirty || frame || !running) return;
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
    auto box = [c](double x, double y, double w, double h, double r, double g, double blue) {
        cairo_set_source_rgb(c, r,g,blue); cairo_rectangle(c,x,y,w,h); cairo_fill(c);
    };
    auto text = [c](double x, double y, double size, const char* value, bool muted = false) {
        cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);
        cairo_set_font_size(c,size); cairo_set_source_rgb(c,muted ? .36 : .07,muted ? .43 : .14,muted ? .45 : .17);
        cairo_move_to(c,x,y); cairo_show_text(c,value);
    };
    box(0,0,width,height,.96,.97,.96);
    box(0,0,width,120,1,1,1);
    cairo_save(c); cairo_translate(c,48,34); cairo_scale(c,52.0/cairo_image_surface_get_width(logo),52.0/cairo_image_surface_get_height(logo));
    cairo_set_source_surface(c,logo,0,0); cairo_paint(c); cairo_restore(c);
    text(116,70,30,"ZunoOS");
    if(!launcher){
        if(picker){box(width-204,32,168,56,focus_logout?.72:.88,.94,.92);text(width-170,67,18,"Cancel");}
        else{box(width-204,32,48,56,.88,.94,.92);text(width-188,67,18,"_");box(width-148,32,48,56,.88,.94,.92);text(width-138,67,16,maximized?"<>":"[]");box(width-92,32,56,56,.96,.84,.82);text(width-72,67,18,"X");}
    }
    text(48,200,38,launcher ? "Applications" : (picker ? "Open a document" : "Settings"));
    text(48,243,18,launcher ? "Small native apps for your desktop" : (picker ? "ZunoOS trusted picker   Read only access" : "Make ZunoOS feel right for you"),true);
    box(48,304,400,112,selected ? .70 : .86,.93,.90);
    text(72,348,22,!ipc.available ? (ipc.busy() ? "Loading settings" : "Service unavailable") : (selected ? "Reduced motion is on" : "Reduced motion is off"));
    text(72,382,16,ipc.available ? "Click or press Space to change" : "Click or press Space to retry",true);
    if(picker)text(48,height-90,16,picker ? "Enter opens the selected file. Escape cancels." : "Tab + Enter or Escape closes this app.",true);
    if(picker)text(48,height-56,14,picker ? "ZUNOOS FILE PICKER" : "NATIVE APPLICATION PREVIEW",true);
    if(picker){
        box(48,304,width-96,112,.86,.93,.90);text(72,348,22,"welcome.txt");text(72,382,16,"Enter to open   Escape to cancel",true);
    }else if(!launcher){
        box(48,450,width-96,112,.88,.94,.92);text(72,486,20,"Open document   Press O");text(72,530,15,portal.status.c_str(),true);
    }
    if(launcher){
        box(0,245,width,height-245,.96,.97,.96);
        box(48,250,width-96,100,focus_logout?.88:.70,.93,.90);text(72,290,24,"Settings");text(72,326,16,"Preferences and document access",true);
        box(48,365,width-96,55,focus_logout?.70:.88,.93,.90);text(72,400,19,"Close Settings");
        text(48,height-25,14,control.status.c_str(),true);
    }else if(!picker){text(48,height-18,14,"F10 maximize or restore   M minimize   Alt Tab switch",true);text(width-22,height-12,16,"/");}
    const auto status = cairo_status(c);
    cairo_destroy(c); cairo_surface_flush(image); cairo_surface_destroy(image);
    if (status != CAIRO_STATUS_SUCCESS) throw std::runtime_error("Cairo rendering failed");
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
            session.pump_ipc(); session.render();
            if (!session.running) break;
            while (wl_display_prepare_read(session.display)!=0) {
                if (wl_display_dispatch_pending(session.display)<0) throw std::runtime_error("Wayland disconnected");
                session.pump_ipc(); session.render();
            }
            int flush=wl_display_flush(session.display);
            if (flush<0 && errno!=EAGAIN) { wl_display_cancel_read(session.display); throw std::runtime_error("Wayland flush failed"); }
            pollfd fds[4]{{wl_display_get_fd(session.display),static_cast<short>(POLLIN|(flush<0 ? POLLOUT : 0)),0},
                          {session.ipc.fd(),static_cast<short>(POLLIN|(session.ipc.writing() ? POLLOUT : 0)),0},
                          {session.portal.fd(),POLLIN,0},{session.control.fd(),POLLIN,0}};
            int a=session.ipc.timeout_ms(),b=session.portal.timeout();
            int timeout=a<0 ? b : (b<0 ? a : std::min(a,b));
            int c=session.control.timeout();if(c>=0)timeout=timeout<0?c:std::min(timeout,c);
            int ready=poll(fds,4,timeout);
            if (ready<0) { wl_display_cancel_read(session.display); if (errno==EINTR) continue; throw std::runtime_error("poll failed"); }
            if (fds[0].revents&POLLIN) {
                if (wl_display_read_events(session.display)<0) throw std::runtime_error("Wayland disconnected");
            } else wl_display_cancel_read(session.display);
            if (fds[0].revents&(POLLHUP|POLLERR|POLLNVAL)) throw std::runtime_error("Wayland disconnected");
            if (wl_display_dispatch_pending(session.display)<0) throw std::runtime_error("Wayland disconnected");
        }
        event("EXIT", session.failed ? "clean=0" : "clean=1");
        return session.failed ? 1 : 0;
    } catch (const std::exception& e) {
        event("ERROR",e.what()); return 1;
    }
}
