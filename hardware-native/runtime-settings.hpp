#pragma once
#include <dbus/dbus.h>
#include <unistd.h>

// The Settings app may ask the desktop to show a review page. It cannot
// specify an operation, a device, a file or a command.
namespace runtime_settings {
inline constexpr char name[]="org.zunoos.WindowsSupport1";
inline constexpr char path[]="/org/zunoos/WindowsSupport1";
inline bool supported(){
#if defined(__aarch64__)
    static const bool available=access("/usr/lib/zunoos/fex-manage",F_OK)==0;
    return available;
#else
    return false;
#endif
}
inline bool open(){
    auto* bus=dbus_bus_get_private(DBUS_BUS_SESSION,nullptr);
    if(!bus)return false;
    dbus_connection_set_exit_on_disconnect(bus,false);
    auto* m=dbus_message_new_method_call(name,path,name,"Open");
    auto* reply=m?dbus_connection_send_with_reply_and_block(bus,m,1200,nullptr):nullptr;
    bool ok=reply && dbus_message_get_type(reply)==DBUS_MESSAGE_TYPE_METHOD_RETURN;
    if(reply)dbus_message_unref(reply);
    if(m)dbus_message_unref(m);
    dbus_connection_close(bus);
    dbus_connection_unref(bus);
    return ok;
}
}
