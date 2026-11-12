#pragma once
#include <dbus/dbus.h>
#include <chrono>
#include <string>

namespace zuno {
inline constexpr char destination[]="org.zunoos.Platform1";
inline constexpr char path[]="/org/zunoos/Platform1";
inline constexpr char interface[]="org.zunoos.Platform1";
struct State { dbus_uint64_t epoch{}; dbus_uint32_t revision{}; bool reduced_motion{}; };
class Ipc {
    DBusConnection* connection_{};
    DBusPendingCall* pending_{};
    std::chrono::steady_clock::time_point deadline_{};
    bool setting_{}, requested_{};
    State sent_{};
public:
    State state{};
    bool available{}, changed{}, applied{};
    std::string error;
    explicit Ipc(bool connect=true);
    ~Ipc();
    Ipc(const Ipc&)=delete;
    Ipc& operator=(const Ipc&)=delete;
    int fd() const;
    bool writing() const;
    bool busy() const { return pending_!=nullptr; }
    int timeout_ms() const;
    bool get();
    bool set(bool value);
    void pump();
private:
    bool start(DBusMessage* message,bool setting,bool requested=false);
    void fail(std::string name);
};
}
