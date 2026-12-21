#pragma once
#include <dbus/dbus.h>
#include <cairo/cairo.h>
#include <chrono>
#include <string>
#include <vector>
class Desktop;
class Notifications {
 struct Item { dbus_uint32_t id; std::string sender,summary,body; std::chrono::steady_clock::time_point expires; bool persistent; };
 DBusConnection* bus_{},*keyboard_bus_{}; std::vector<Item> items_; dbus_uint32_t next_{1};
 DBusMessage*keyboard_pending_{};int keyboard_command_{-1};bool keyboard_started_{};std::chrono::steady_clock::time_point last_keyboard_select_{};
 void close(size_t,dbus_uint32_t); void dispatch(DBusMessage*,bool keyboard=false);
public:
 bool open_runtime{},changed{},visible{},open_keyboard_on_next_get{};
 bool keyboard_pending()const{return keyboard_pending_;}int keyboard_command()const{return keyboard_command_;}
 bool keyboard_started()const{return keyboard_started_;}void keyboard_started(bool value){keyboard_started_=value;}
 void service_keyboard(Desktop&,bool);
 void finish_keyboard(bool,unsigned,bool,const char*error=nullptr);
 ~Notifications();void connect();int fd()const;int keyboard_fd()const;int timeout()const;void pump();void dismiss();
 size_t count()const{return items_.size();}void draw(cairo_t*,int,int,bool light=false)const;
};
