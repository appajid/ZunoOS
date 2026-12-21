#include "notifications.hpp"
#include "runtime-settings.hpp"
#include "desktop.hpp"
#include "text-render.hpp"
#include "skin.hpp"
#include "keyboard-settings.hpp"
#include "accessibility-sink.hpp"
#include <algorithm>
#include <cstdio>
#include <stdexcept>
#include <cstring>
#include <climits>
using Clock=std::chrono::steady_clock;
Notifications::~Notifications(){if(keyboard_pending_)dbus_message_unref(keyboard_pending_);if(keyboard_bus_){dbus_connection_close(keyboard_bus_);dbus_connection_unref(keyboard_bus_);}if(bus_){dbus_connection_close(bus_);dbus_connection_unref(bus_);}}
void Notifications::connect(){
 DBusError e;dbus_error_init(&e);bus_=dbus_bus_get_private(DBUS_BUS_SESSION,&e);
 if(!bus_){dbus_error_free(&e);throw std::runtime_error("notification bus unavailable");}
 dbus_connection_set_exit_on_disconnect(bus_,false);
 if(dbus_bus_request_name(bus_,"org.freedesktop.Notifications",DBUS_NAME_FLAG_DO_NOT_QUEUE,&e)!=DBUS_REQUEST_NAME_REPLY_PRIMARY_OWNER){dbus_error_free(&e);throw std::runtime_error("notification name unavailable");}
 keyboard_bus_=dbus_bus_get_private(DBUS_BUS_SESSION,&e);if(!keyboard_bus_){dbus_error_free(&e);throw std::runtime_error("keyboard settings bus unavailable");}dbus_connection_set_exit_on_disconnect(keyboard_bus_,false);dbus_connection_set_max_message_size(keyboard_bus_,16384);dbus_connection_set_max_received_size(keyboard_bus_,65536);
 if(dbus_bus_request_name(keyboard_bus_,zuno_input::bus_name,DBUS_NAME_FLAG_DO_NOT_QUEUE,&e)!=DBUS_REQUEST_NAME_REPLY_PRIMARY_OWNER){dbus_error_free(&e);throw std::runtime_error("keyboard settings name unavailable");}
 if(runtime_settings::supported() && dbus_bus_request_name(keyboard_bus_,runtime_settings::name,DBUS_NAME_FLAG_DO_NOT_QUEUE,&e)!=DBUS_REQUEST_NAME_REPLY_PRIMARY_OWNER){
    dbus_error_free(&e);
    std::puts("ZUNO_F7_BUS_UNAVAILABLE");
 }
 dbus_connection_set_max_message_size(bus_,16384);dbus_connection_set_max_received_size(bus_,65536);
 std::puts("ZUNO_M109 NOTIFICATIONS_READY");std::fflush(stdout);
}
int Notifications::fd()const{int n=-1;if(bus_)dbus_connection_get_unix_fd(bus_,&n);return n;}
int Notifications::keyboard_fd()const{int n=-1;if(keyboard_bus_)dbus_connection_get_unix_fd(keyboard_bus_,&n);return n;}
int Notifications::timeout()const{int t=((bus_&&dbus_connection_get_dispatch_status(bus_)==DBUS_DISPATCH_DATA_REMAINS)||(keyboard_bus_&&dbus_connection_get_dispatch_status(keyboard_bus_)==DBUS_DISPATCH_DATA_REMAINS))?0:-1;for(const auto& n:items_)if(!n.persistent){auto d=std::chrono::duration_cast<std::chrono::milliseconds>(n.expires-Clock::now()).count();int v=int(std::clamp<long long>(d,0,INT_MAX));t=t<0?v:std::min(t,v);}return t;}
void Notifications::close(size_t i,dbus_uint32_t why){
 auto n=items_.at(i);auto*m=dbus_message_new_signal("/org/freedesktop/Notifications","org.freedesktop.Notifications","NotificationClosed");
 // Unicast keeps notification IDs out of unrelated clients' event streams.
 dbus_message_set_destination(m,n.sender.c_str());dbus_message_append_args(m,DBUS_TYPE_UINT32,&n.id,DBUS_TYPE_UINT32,&why,DBUS_TYPE_INVALID);dbus_connection_send(bus_,m,nullptr);dbus_message_unref(m);
 items_.erase(items_.begin()+i);changed=true;std::printf("ZUNO_M109 CLOSED id=%u reason=%u count=%zu\n",n.id,why,items_.size());std::fflush(stdout);
}
void Notifications::dismiss(){while(!items_.empty())close(0,2);}
void Notifications::service_keyboard(Desktop&desktop,bool locked){if(!keyboard_pending())return;if(locked){finish_keyboard(false,0,false,DBUS_ERROR_ACCESS_DENIED);return;}if(!keyboard_started()&&!desktop.input_pending()){desktop.request_input(keyboard_command());keyboard_started(true);}if(keyboard_started()&&!desktop.input_pending())finish_keyboard(desktop.input_available(),desktop.input_selected(),desktop.input_durable());}
void Notifications::finish_keyboard(bool available,unsigned selected,bool durable,const char*error){if(!keyboard_pending_)return;DBusMessage*r=nullptr;if(!available)r=dbus_message_new_error(keyboard_pending_,error?error:DBUS_ERROR_FAILED,"Keyboard request unavailable");else{r=dbus_message_new_method_return(keyboard_pending_);dbus_uint32_t id=selected;dbus_bool_t saved=durable,open=keyboard_command_<0&&open_keyboard_on_next_get;dbus_message_append_args(r,DBUS_TYPE_UINT32,&id,DBUS_TYPE_BOOLEAN,&saved,DBUS_TYPE_BOOLEAN,&open,DBUS_TYPE_INVALID);if(open)open_keyboard_on_next_get=false;}if(r){dbus_connection_send(keyboard_bus_,r,nullptr);dbus_message_unref(r);}dbus_message_unref(keyboard_pending_);keyboard_pending_=nullptr;keyboard_started_=false;dbus_connection_read_write(keyboard_bus_,0);}
void Notifications::dispatch(DBusMessage*m,bool keyboard){
 if(dbus_message_get_type(m)!=DBUS_MESSAGE_TYPE_METHOD_CALL)return;
 DBusMessage*r=nullptr;
 auto error=[&](const char* name,const char* detail){r=dbus_message_new_error(m,name,detail);};
 if(keyboard){
  if(runtime_settings::supported() && dbus_message_has_destination(m,runtime_settings::name)
     && dbus_message_has_path(m,runtime_settings::path) && dbus_message_is_method_call(m,runtime_settings::name,"Open")
     && dbus_message_has_signature(m,"")){
     open_runtime=true;
     if(auto* reply=dbus_message_new_method_return(m)){
         dbus_connection_send(keyboard_bus_,reply,nullptr);
         dbus_message_unref(reply);
         dbus_connection_read_write(keyboard_bus_,0);
     }
     return;
  }
  if(!dbus_message_has_path(m,zuno_input::bus_path)||!dbus_message_has_interface(m,zuno_input::bus_name)){auto*reply=dbus_message_new_error(m,DBUS_ERROR_UNKNOWN_OBJECT,"Unknown keyboard object or interface");if(reply){dbus_connection_send(keyboard_bus_,reply,nullptr);dbus_message_unref(reply);}return;}
  int command=-2;dbus_uint32_t id{};if(dbus_message_is_method_call(m,zuno_input::bus_name,"Get")&&dbus_message_has_signature(m,""))command=-1;
  else if(dbus_message_is_method_call(m,zuno_input::bus_name,"Select")&&dbus_message_has_signature(m,"u")&&dbus_message_get_args(m,nullptr,DBUS_TYPE_UINT32,&id,DBUS_TYPE_INVALID)&&id<6)command=int(id);
  if(command==-2)error(DBUS_ERROR_INVALID_ARGS,"Invalid keyboard method or arguments");else if(keyboard_pending_)error(DBUS_ERROR_LIMITS_EXCEEDED,"Keyboard request pending");else if(command>=0&&Clock::now()-last_keyboard_select_<std::chrono::milliseconds(250))error(DBUS_ERROR_LIMITS_EXCEEDED,"Keyboard selection rate limited");else{keyboard_pending_=dbus_message_ref(m);keyboard_command_=command;keyboard_started_=false;if(command>=0)last_keyboard_select_=Clock::now();}
  if(r){dbus_connection_send(keyboard_bus_,r,nullptr);dbus_message_unref(r);}return;
 }
 if(!dbus_message_has_path(m,"/org/freedesktop/Notifications"))error(DBUS_ERROR_UNKNOWN_OBJECT,"Unknown object");
 else if(dbus_message_is_method_call(m,"org.freedesktop.DBus.Peer","Ping")&&dbus_message_has_signature(m,""))r=dbus_message_new_method_return(m);
 else if(dbus_message_is_method_call(m,"org.freedesktop.Notifications","GetCapabilities")&&dbus_message_has_signature(m,"")){
  r=dbus_message_new_method_return(m);DBusMessageIter a,b;dbus_message_iter_init_append(r,&a);dbus_message_iter_open_container(&a,DBUS_TYPE_ARRAY,"s",&b);const char*s="body";dbus_message_iter_append_basic(&b,DBUS_TYPE_STRING,&s);dbus_message_iter_close_container(&a,&b);
 }else if(dbus_message_is_method_call(m,"org.freedesktop.Notifications","GetServerInformation")&&dbus_message_has_signature(m,"")){
  r=dbus_message_new_method_return(m);const char*a="ZunoOS",*b="ZunoOS",*c="M10.9",*d="1.2";dbus_message_append_args(r,DBUS_TYPE_STRING,&a,DBUS_TYPE_STRING,&b,DBUS_TYPE_STRING,&c,DBUS_TYPE_STRING,&d,DBUS_TYPE_INVALID);
 }else if(dbus_message_is_method_call(m,"org.freedesktop.Notifications","Notify")&&dbus_message_has_signature(m,"susssasa{sv}i")){
  DBusMessageIter it;dbus_message_iter_init(m,&it);const char*app,*icon,*summary,*body;dbus_uint32_t replaces;dbus_int32_t delay;
  dbus_message_iter_get_basic(&it,&app);dbus_message_iter_next(&it);dbus_message_iter_get_basic(&it,&replaces);dbus_message_iter_next(&it);dbus_message_iter_get_basic(&it,&icon);dbus_message_iter_next(&it);dbus_message_iter_get_basic(&it,&summary);dbus_message_iter_next(&it);dbus_message_iter_get_basic(&it,&body);dbus_message_iter_next(&it);dbus_message_iter_next(&it);dbus_message_iter_next(&it);dbus_message_iter_get_basic(&it,&delay);(void)app;(void)icon;
  const char*sender=dbus_message_get_sender(m);auto pos=std::find_if(items_.begin(),items_.end(),[&](const auto& n){return n.id==replaces;});
  if(strlen(summary)>160||strlen(body)>512||delay>86400000||delay< -1)error(DBUS_ERROR_INVALID_ARGS,"Text or timeout exceeds limits");
  else if(pos!=items_.end()&&pos->sender!=sender)error(DBUS_ERROR_ACCESS_DENIED,"Notification belongs to another connection");
  else {
   dbus_uint32_t id=pos!=items_.end()?pos->id:next_++;if(!id)id=next_++;
   Item n{id,sender,summary,body,Clock::now()+std::chrono::milliseconds(delay<0?8000:delay),delay==0};
   if(pos!=items_.end())*pos=n;else{if(items_.size()==8)close(0,4);items_.push_back(n);}
   r=dbus_message_new_method_return(m);dbus_message_append_args(r,DBUS_TYPE_UINT32,&id,DBUS_TYPE_INVALID);changed=true;
   std::printf("ZUNO_M109 NOTIFY id=%u count=%zu\n",id,items_.size());std::fflush(stdout);
  }
 }else if(dbus_message_is_method_call(m,"org.freedesktop.Notifications","CloseNotification")&&dbus_message_has_signature(m,"u")){
  dbus_uint32_t id;dbus_message_get_args(m,nullptr,DBUS_TYPE_UINT32,&id,DBUS_TYPE_INVALID);auto p=std::find_if(items_.begin(),items_.end(),[&](const auto& n){return n.id==id;});
  if(p==items_.end())error(DBUS_ERROR_INVALID_ARGS,"Unknown notification");else if(p->sender!=dbus_message_get_sender(m))error(DBUS_ERROR_ACCESS_DENIED,"Notification belongs to another connection");else{close(size_t(p-items_.begin()),3);r=dbus_message_new_method_return(m);}
 }else error(DBUS_ERROR_UNKNOWN_METHOD,"Unknown method or signature");
 if(r){dbus_connection_send(bus_,r,nullptr);dbus_message_unref(r);}
}
void Notifications::pump(){if(!bus_)return;if(keyboard_bus_){if(!dbus_connection_read_write(keyboard_bus_,0))throw std::runtime_error("keyboard settings bus disconnected");for(int i=0;i<16;++i){auto*m=dbus_connection_pop_message(keyboard_bus_);if(!m)break;dispatch(m,true);dbus_message_unref(m);}dbus_connection_read_write(keyboard_bus_,0);}if(!dbus_connection_read_write(bus_,0))throw std::runtime_error("notification bus disconnected");for(int i=0;i<32;++i){auto*m=dbus_connection_pop_message(bus_);if(!m)break;dispatch(m);dbus_message_unref(m);}for(size_t i=0;i<items_.size();)if(!items_[i].persistent&&items_[i].expires<=Clock::now())close(i,1);else ++i;dbus_connection_read_write(bus_,0);}
void Notifications::draw(cairo_t*c,int w,int h,bool light)const{
 const auto&skin=zuno_skin::palette(light);
 auto text=[&](double x,double y,int size,const std::string&s){cairo_set_font_size(c,size);zuno_text::draw(c,x,y,size,s);if(zuno::ax::capture)zuno::ax::capture->label(x,y,size,s);};
 if(visible){zuno_skin::source(c,skin.background);cairo_rectangle(c,0,64,w,h-148);cairo_fill(c);}
 if(!visible)return;
 zuno_skin::panel(c,20,105,w-40,h-196,skin.surface,skin.border,18);zuno_skin::source(c,skin.text);text(40,140,24,"Notifications");text(40,170,14,"Escape returns    Delete dismisses all");
 int y=200;for(auto i=items_.rbegin();i!=items_.rend()&&y<h-130;++i){cairo_save(c);cairo_rectangle(c,38,y-18,w-76,56);cairo_clip(c);text(42,y,17,i->summary);text(42,y+23,14,i->body);cairo_restore(c);y+=58;}
 if(items_.empty())text(42,215,16,"No notifications");
}
