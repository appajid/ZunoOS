#include <dbus/dbus.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <initializer_list>
static int checks;
static char owner[256];
static void require(bool value,const char*label){if(!value){std::fprintf(stderr,"M146_OWNER_FAIL %s\n",label);std::exit(1);}++checks;}
static DBusConnection* connection(){DBusError e;dbus_error_init(&e);auto*c=dbus_bus_get_private(DBUS_BUS_SESSION,&e);require(c!=nullptr,"connect");dbus_error_free(&e);dbus_connection_set_exit_on_disconnect(c,false);return c;}
static DBusMessage* message(const char*member,const char*destination="org.freedesktop.Notifications"){auto*m=dbus_message_new_method_call(destination,"/org/freedesktop/Notifications","org.freedesktop.Notifications",member);require(m!=nullptr,"message allocation");return m;}
static DBusMessage* invoke(DBusConnection*c,DBusMessage*m,const char*expected=nullptr){DBusError e;dbus_error_init(&e);auto*r=dbus_connection_send_with_reply_and_block(c,m,3000,&e);dbus_message_unref(m);if(expected){require(r==nullptr&&dbus_error_has_name(&e,expected),"exact error name");}else{require(r!=nullptr,"method success");}dbus_error_free(&e);return r;}
static unsigned notify(DBusConnection*c,unsigned replace,const char*expected=nullptr){auto*m=message("Notify");DBusMessageIter i,a;dbus_message_iter_init_append(m,&i);const char*s="M146",*body="Ownership regression",*summary="M14.6 test";dbus_int32_t delay=0;
 dbus_message_iter_append_basic(&i,DBUS_TYPE_STRING,&s);dbus_message_iter_append_basic(&i,DBUS_TYPE_UINT32,&replace);s="";dbus_message_iter_append_basic(&i,DBUS_TYPE_STRING,&s);dbus_message_iter_append_basic(&i,DBUS_TYPE_STRING,&summary);dbus_message_iter_append_basic(&i,DBUS_TYPE_STRING,&body);dbus_message_iter_open_container(&i,DBUS_TYPE_ARRAY,"s",&a);dbus_message_iter_close_container(&i,&a);dbus_message_iter_open_container(&i,DBUS_TYPE_ARRAY,"{sv}",&a);dbus_message_iter_close_container(&i,&a);dbus_message_iter_append_basic(&i,DBUS_TYPE_INT32,&delay);
 auto*r=invoke(c,m,expected);if(!r)return 0;unsigned id=0;require(dbus_message_get_args(r,nullptr,DBUS_TYPE_UINT32,&id,DBUS_TYPE_INVALID)&&id>0,"notification id");const char*sender=dbus_message_get_sender(r);require(sender&&sender[0]==':'&&std::strlen(sender)<sizeof(owner),"unique server owner");std::snprintf(owner,sizeof(owner),"%s",sender);dbus_message_unref(r);return id;
}
static void close_notice(DBusConnection*c,unsigned id,const char*destination,const char*expected=nullptr){auto*m=message("CloseNotification",destination);dbus_message_append_args(m,DBUS_TYPE_UINT32,&id,DBUS_TYPE_INVALID);auto*r=invoke(c,m,expected);if(r){require(dbus_message_has_signature(r,""),"void close reply");dbus_message_unref(r);}}
int main(){const auto uid=getuid();require(uid==993||uid==996,"test account");auto*c=connection();auto*d=connection();unsigned id=notify(c,0);require(notify(c,id)==id,"same connection replacement");notify(d,id,DBUS_ERROR_ACCESS_DENIED);std::printf("M146_OWNER_DENIED replace uid=%u\n",unsigned(uid));close_notice(d,id,"org.freedesktop.Notifications",DBUS_ERROR_ACCESS_DENIED);std::printf("M146_OWNER_DENIED close-well-known uid=%u\n",unsigned(uid));close_notice(d,id,owner,DBUS_ERROR_ACCESS_DENIED);std::printf("M146_OWNER_DENIED close-unique-owner uid=%u\n",unsigned(uid));close_notice(c,id,owner);for(auto*x:{c,d}){dbus_connection_close(x);dbus_connection_unref(x);}std::printf("M146_OWNER_CLIENT_VERIFIED uid=%u checks=%d\n",unsigned(uid),checks);}
