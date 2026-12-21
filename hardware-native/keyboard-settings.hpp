#pragma once
#include <dbus/dbus.h>
#include <chrono>
#include <algorithm>
#include <cstring>
#include <string>
#include "input-layouts.hpp"
namespace zuno_input {
inline constexpr char bus_name[]="org.zunoos.Keyboard1",bus_path[]="/org/zunoos/Keyboard1";
class SettingsClient {
 DBusConnection*bus_{};DBusPendingCall*pending_{};std::chrono::steady_clock::time_point deadline_{};
 void fail(){available=false;changed=true;status="Keyboard service unavailable. Press R to retry.";}
 bool connect(){if(bus_&&!dbus_connection_get_is_connected(bus_)){dbus_connection_close(bus_);dbus_connection_unref(bus_);bus_=nullptr;}if(!bus_)bus_=dbus_bus_get_private(DBUS_BUS_SESSION,nullptr);if(!bus_)return false;dbus_connection_set_exit_on_disconnect(bus_,false);dbus_connection_set_max_message_size(bus_,1024);dbus_connection_set_max_received_size(bus_,8192);return true;}
public:
 bool available{},changed{},open_keyboard{},durable{};unsigned selected{};std::string status="Keyboard service unavailable";
 explicit SettingsClient(bool enabled=false){if(!enabled)return;bus_=dbus_bus_get_private(DBUS_BUS_SESSION,nullptr);if(bus_){dbus_connection_set_exit_on_disconnect(bus_,false);dbus_connection_set_max_message_size(bus_,1024);dbus_connection_set_max_received_size(bus_,8192);}}
 ~SettingsClient(){if(pending_){dbus_pending_call_cancel(pending_);dbus_pending_call_unref(pending_);}if(bus_){dbus_connection_close(bus_);dbus_connection_unref(bus_);}}
 int fd()const{int f=-1;if(bus_)dbus_connection_get_unix_fd(bus_,&f);return f;}bool writing()const{return bus_&&dbus_connection_has_messages_to_send(bus_);}
 int timeout()const{return pending_?std::clamp(int(std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count()),0,250):-1;}
 bool request(int id=-1){if(pending_||id<-1||id>=count)return false;if(!connect()){fail();return false;}auto*m=dbus_message_new_method_call(bus_name,bus_path,bus_name,id<0?"Get":"Select");if(!m)return false;if(id>=0){dbus_uint32_t v=id;dbus_message_append_args(m,DBUS_TYPE_UINT32,&v,DBUS_TYPE_INVALID);}bool ok=dbus_connection_send_with_reply(bus_,m,&pending_,7000);dbus_message_unref(m);if(!ok||!pending_){if(pending_){dbus_pending_call_cancel(pending_);dbus_pending_call_unref(pending_);pending_=nullptr;}fail();return false;}deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(7);dbus_connection_read_write(bus_,0);return true;}
 void pump(){if(!bus_)return;dbus_connection_read_write(bus_,0);while(dbus_connection_dispatch(bus_)==DBUS_DISPATCH_DATA_REMAINS){}if(!pending_)return;if(!dbus_pending_call_get_completed(pending_)){if(std::chrono::steady_clock::now()<deadline_)return;dbus_pending_call_cancel(pending_);dbus_pending_call_unref(pending_);pending_=nullptr;fail();return;}
 auto*r=dbus_pending_call_steal_reply(pending_);dbus_pending_call_unref(pending_);pending_=nullptr;dbus_uint32_t id{};dbus_bool_t saved{},open{};available=r&&dbus_message_get_type(r)==DBUS_MESSAGE_TYPE_METHOD_RETURN&&dbus_message_has_signature(r,"ubb")&&dbus_message_get_args(r,nullptr,DBUS_TYPE_UINT32,&id,DBUS_TYPE_BOOLEAN,&saved,DBUS_TYPE_BOOLEAN,&open,DBUS_TYPE_INVALID)&&id<unsigned(count);if(available){selected=id;durable=saved;open_keyboard=open_keyboard||open;status=saved?"Selection saved":"Selection active; saving unconfirmed";}else status="Keyboard service unavailable. Press R to retry.";if(r)dbus_message_unref(r);changed=true;}
};
}
