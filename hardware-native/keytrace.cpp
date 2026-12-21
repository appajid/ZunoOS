// Opt-in, bounded function-key diagnostics. Never grabs devices or records text keys.
#include <linux/input.h>
#include <fcntl.h>
#include <poll.h>
#include <unistd.h>
#include <time.h>
#include <cstdio>
#include <vector>
#include <cstring>

static bool allowed(unsigned code) {
    return (code >= KEY_F1 && code <= KEY_F10) || code == KEY_F11 || code == KEY_F12 ||
        code == KEY_FN || code == KEY_SWITCHVIDEOMODE || code == KEY_LEFTCTRL ||
        code == KEY_RIGHTCTRL || code == KEY_LEFTALT || code == KEY_RIGHTALT ||
        code == KEY_LEFTSHIFT || code == KEY_RIGHTSHIFT || code == KEY_LEFTMETA || code == KEY_RIGHTMETA ||
        (code >= KEY_FN && code <= KEY_FN_F12) || code == KEY_PREVIOUSSONG ||
        code == KEY_NEXTSONG || code == KEY_PLAYPAUSE || code == KEY_STOPCD ||
        code == KEY_REWIND || code == KEY_FASTFORWARD || code == KEY_MUTE ||
        code == KEY_VOLUMEUP || code == KEY_VOLUMEDOWN || code == KEY_MICMUTE ||
        code == KEY_BRIGHTNESSUP || code == KEY_BRIGHTNESSDOWN || code == KEY_DISPLAYTOGGLE ||
        code == KEY_RFKILL || code == KEY_WLAN || code == KEY_BLUETOOTH || code == KEY_WWAN ||
        code == KEY_TOUCHPAD_TOGGLE || code == KEY_TOUCHPAD_ON || code == KEY_TOUCHPAD_OFF ||
        code == KEY_CAMERA || code == KEY_CONFIG || code == KEY_SEARCH || code == KEY_UNKNOWN ||
        (code >= KEY_PROG1 && code <= KEY_PROG2) || code == KEY_PROG3 || code == KEY_PROG4;
}
static double now() { timespec t{}; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec+t.tv_nsec/1e9; }
int main() {
    if (geteuid()!=0 || access("/etc/zunoos-m8-diagnostic",F_OK)!=0) return 64;
    std::vector<pollfd> fds;
    for(int i=0;i<64;++i) {
        char path[64]; std::snprintf(path,sizeof path,"/dev/input/event%d",i);
        int fd=open(path,O_RDONLY|O_NONBLOCK|O_CLOEXEC); if(fd<0)continue;
        char name[256]{}; ioctl(fd,EVIOCGNAME(sizeof name),name);
        std::printf("DEVICE fd=%d path=%s name=%s\n",fd,path,name);
        fds.push_back({fd,POLLIN,0});
    }
    std::puts("KEYTRACE_BEGIN seconds=25 whitelist=function_keys,modifiers,fn,media,brightness,radio,touchpad,display_switch; no text keys, no grab");
    std::fflush(stdout);
    const double end=now()+25; unsigned count=0;
    while(now()<end && count<256) {
        int result=poll(fds.data(),fds.size(),100); if(result<0)break;
        for(auto &p:fds) if(p.revents&POLLIN) {
            input_event e{};
            while(now()<end && read(p.fd,&e,sizeof e)==sizeof e) {
                if(e.type==EV_KEY && allowed(e.code) && e.value<=2 && count<256) {
                    std::printf("KEYTRACE mono=%.6f fd=%d code=%u value=%d\n",now(),p.fd,e.code,e.value);++count;
                }
            }
        }
    }
    for(auto p:fds)close(p.fd);
    std::printf("KEYTRACE_END events=%u\n",count);
    return fds.empty()?1:0;
}
