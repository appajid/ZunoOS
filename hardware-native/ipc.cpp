#include "ipc.hpp"
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <stdexcept>

namespace zuno {
Ipc::Ipc(bool connect) {
    if(!connect)return;
    connection_=dbus_bus_get_private(DBUS_BUS_SYSTEM,nullptr);
    if (!connection_) throw std::runtime_error("System bus connection failed");
    dbus_connection_set_exit_on_disconnect(connection_,false);
    dbus_connection_set_max_message_size(connection_,4096);
    dbus_connection_set_max_received_size(connection_,16384);
}
Ipc::~Ipc() {
    if (pending_) { dbus_pending_call_cancel(pending_); dbus_pending_call_unref(pending_); }
    if (connection_) { dbus_connection_close(connection_); dbus_connection_unref(connection_); }
}
int Ipc::fd() const { if (!connection_ || !dbus_connection_get_is_connected(connection_)) return -1; int result=-1; dbus_connection_get_unix_fd(connection_,&result); return result; }
bool Ipc::writing() const { return connection_ && dbus_connection_get_is_connected(connection_) && dbus_connection_has_messages_to_send(connection_); }
int Ipc::timeout_ms() const {
    if (!pending_) return -1;
    auto remaining=std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count();
    return static_cast<int>(std::clamp<int64_t>(remaining,0,250));
}
void Ipc::fail(std::string name) {
    if (pending_) { dbus_pending_call_cancel(pending_); dbus_pending_call_unref(pending_); pending_=nullptr; }
    available=false; changed=true; applied=false; error=std::move(name);
}
bool Ipc::start(DBusMessage* message,bool setting,bool requested) {
    if (!message) throw std::runtime_error("D-Bus allocation failed");
    if (pending_) { dbus_message_unref(message); return false; }
    setting_=setting; requested_=requested; sent_=state;
    bool sent=dbus_connection_send_with_reply(connection_,message,&pending_,250);
    dbus_message_unref(message);
    if (!sent || !pending_) { fail("org.freedesktop.DBus.Error.Disconnected"); return false; }
    deadline_=std::chrono::steady_clock::now()+std::chrono::milliseconds(250);
    dbus_connection_read_write(connection_,0);
    return true;
}
bool Ipc::get() { return start(dbus_message_new_method_call(destination,path,interface,"GetState"),false); }
bool Ipc::set(bool value) {
    if (!available || pending_) return false;
    auto* message=dbus_message_new_method_call(destination,path,interface,"SetReducedMotion");
    if (!message) throw std::runtime_error("D-Bus allocation failed");
    dbus_bool_t flag=value;
    if (!dbus_message_append_args(message,DBUS_TYPE_BOOLEAN,&flag,DBUS_TYPE_UINT64,&state.epoch,DBUS_TYPE_UINT32,&state.revision,DBUS_TYPE_INVALID)) {
        dbus_message_unref(message); throw std::runtime_error("D-Bus append failed");
    }
    return start(message,true,value);
}
void Ipc::pump() {
    dbus_connection_read_write(connection_,0);
    while (dbus_connection_dispatch(connection_)==DBUS_DISPATCH_DATA_REMAINS) {}
    if (!connection_ || !dbus_connection_get_is_connected(connection_)) { if (available || pending_) fail("org.freedesktop.DBus.Error.Disconnected"); return; }
    if (!pending_) return;
    if (!dbus_pending_call_get_completed(pending_)) {
        if (std::chrono::steady_clock::now()>=deadline_) fail("org.freedesktop.DBus.Error.Timeout");
        return;
    }
    auto* reply=dbus_pending_call_steal_reply(pending_);
    dbus_pending_call_unref(pending_); pending_=nullptr;
    if (!reply) { fail("org.zunoos.Client.InvalidReply"); return; }
    if (dbus_message_get_type(reply)==DBUS_MESSAGE_TYPE_ERROR) {
        const char* name=dbus_message_get_error_name(reply);
        std::string copy=name ? name : "org.zunoos.Client.InvalidReply";
        dbus_message_unref(reply); fail(copy); return;
    }
    State value{}; dbus_bool_t flag=0;
    bool valid=std::strcmp(dbus_message_get_signature(reply),"tub")==0 &&
        dbus_message_get_args(reply,nullptr,DBUS_TYPE_UINT64,&value.epoch,DBUS_TYPE_UINT32,&value.revision,DBUS_TYPE_BOOLEAN,&flag,DBUS_TYPE_INVALID);
    value.reduced_motion=flag;
    if (setting_) {
        uint64_t expected=uint64_t(sent_.revision)+(requested_!=sent_.reduced_motion ? 1u : 0u);
        valid=valid && value.epoch==sent_.epoch && value.reduced_motion==requested_ && value.revision==expected;
    }
    dbus_message_unref(reply);
    if (!valid || !value.epoch) { fail("org.zunoos.Client.InvalidReply"); return; }
    state=value; available=true; applied=setting_; changed=true; error.clear();
}
}
