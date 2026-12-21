#include <initializer_list>

#include <dbus/dbus.h>
#include <cstdio>
#include <cstring>
int main(){DBusError e;dbus_error_init(&e);auto*c=dbus_connection_open_private("unix:path=/run/zuno-a11y/bus",&e);if(!c||!dbus_bus_register(c,&e))return 1;int count=0;
for(auto*method:{"GetChildren","BecomeMonitor"}){bool monitor=strcmp(method,"BecomeMonitor")==0;auto*m=dbus_message_new_method_call(monitor?"org.freedesktop.DBus":"org.a11y.atspi.Registry",monitor?"/org/freedesktop/DBus":"/org/a11y/atspi/accessible/root",monitor?"org.freedesktop.DBus.Monitoring":"org.a11y.atspi.Accessible",method);auto*r=dbus_connection_send_with_reply_and_block(c,m,3000,&e);dbus_message_unref(m);if(r){dbus_message_unref(r);return 2;}if(!dbus_error_has_name(&e,DBUS_ERROR_ACCESS_DENIED)){fprintf(stderr,"unexpected error: %s\n",e.name);return 3;}dbus_error_free(&e);++count;}
dbus_connection_close(c);dbus_connection_unref(c);printf("M110_A11Y_POLICY_VERIFIED checks=%d\n",count);}
