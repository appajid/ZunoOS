#include "accessibility.hpp"
#include <atk/atk.h>
#include <atk-bridge.h>
#include <glib.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>
#include <utility>
#include <stdexcept>
namespace {
struct Rect {double x{},y{},w{},h{};};
struct Data {
 std::string name,value;AtkRole role{ATK_ROLE_LABEL};Rect rect;
 bool alive{true},focus{},checked{},enabled{true},password{},active{};
 AtkObject*parent{};std::vector<AtkObject*> children;std::function<void()> action;
};
struct ZunoAccessible {AtkObject parent;Data*d;};
struct ZunoAccessibleClass {AtkObjectClass parent;};
static void action_iface(AtkActionIface*);static void text_iface(AtkTextIface*);static void component_iface(AtkComponentIface*);
G_DEFINE_TYPE_WITH_CODE(ZunoAccessible,zuno_accessible,ATK_TYPE_OBJECT,
 G_IMPLEMENT_INTERFACE(ATK_TYPE_ACTION,action_iface)
 G_IMPLEMENT_INTERFACE(ATK_TYPE_TEXT,text_iface)
 G_IMPLEMENT_INTERFACE(ATK_TYPE_COMPONENT,component_iface))
Data&data(gpointer p){return *reinterpret_cast<ZunoAccessible*>(p)->d;}
static AtkObject* global_root{};
std::string valid(const std::string&s,size_t cap=8192){gchar*v=g_utf8_make_valid(s.data(),gssize(s.size()));std::string t=v;g_free(v);if(t.size()>cap){size_t n=cap;while(n>0&&(static_cast<unsigned char>(t[n])&0xc0)==0x80)--n;t.resize(n);}return t;}
static void zuno_accessible_init(ZunoAccessible*p){p->d=new Data;}
static void zuno_accessible_class_init(ZunoAccessibleClass*c){
 auto*o=ATK_OBJECT_CLASS(c);auto*g=G_OBJECT_CLASS(c);
 g->finalize=[](GObject*p){delete reinterpret_cast<ZunoAccessible*>(p)->d;G_OBJECT_CLASS(zuno_accessible_parent_class)->finalize(p);};
 o->get_name=[](AtkObject*p)->const gchar*{return data(p).alive?data(p).name.c_str():"";};
 o->get_description=[](AtkObject*)->const gchar*{return "ZunoOS native interface";};
 o->get_parent=[](AtkObject*p)->AtkObject*{return data(p).alive?data(p).parent:nullptr;};
 o->get_n_children=[](AtkObject*p)->gint{return data(p).alive?gint(data(p).children.size()):0;};
 o->ref_child=[](AtkObject*p,gint i)->AtkObject*{auto&d=data(p);if(!d.alive||i<0||size_t(i)>=d.children.size())return nullptr;return ATK_OBJECT(g_object_ref(d.children[size_t(i)]));};
 o->get_index_in_parent=[](AtkObject*p)->gint{auto&d=data(p);if(!d.alive||!d.parent)return -1;auto&v=data(d.parent).children;auto i=std::find(v.begin(),v.end(),p);return i==v.end()?-1:gint(i-v.begin());};
 o->get_role=[](AtkObject*p)->AtkRole{return data(p).alive?data(p).role:ATK_ROLE_UNKNOWN;};
 o->ref_state_set=[](AtkObject*p)->AtkStateSet*{auto*s=atk_state_set_new();auto&d=data(p);if(!d.alive){atk_state_set_add_state(s,ATK_STATE_DEFUNCT);return s;}for(auto v:{ATK_STATE_VISIBLE,ATK_STATE_SHOWING})atk_state_set_add_state(s,v);if(d.enabled){atk_state_set_add_state(s,ATK_STATE_ENABLED);atk_state_set_add_state(s,ATK_STATE_SENSITIVE);}if(d.action)atk_state_set_add_state(s,ATK_STATE_FOCUSABLE);if(d.focus)atk_state_set_add_state(s,ATK_STATE_FOCUSED);if(d.checked)atk_state_set_add_state(s,ATK_STATE_CHECKED);if(d.active)atk_state_set_add_state(s,ATK_STATE_ACTIVE);if(d.role==ATK_ROLE_ENTRY||d.password)atk_state_set_add_state(s,ATK_STATE_EDITABLE);return s;};
}
AtkObject*make(AtkRole role,const std::string&name){auto*p=ATK_OBJECT(g_object_new(zuno_accessible_get_type(),nullptr));data(p).role=role;data(p).name=name;atk_object_initialize(p,nullptr);return p;}
void retire(AtkObject*p){auto&d=data(p);d.alive=false;d.name.clear();d.value.clear();d.action={};d.parent=nullptr;atk_object_notify_state_change(p,ATK_STATE_DEFUNCT,TRUE);}
static void action_iface(AtkActionIface*i){
 i->get_n_actions=[](AtkAction*p)->gint{auto&d=data(p);return d.alive&&d.action?1:0;};
 i->get_name=[](AtkAction*p,gint n)->const gchar*{return n==0&&data(p).alive&&data(p).action?"activate":nullptr;};
 i->get_description=[](AtkAction*,gint n)->const gchar*{return n==0?"Activate the native control":nullptr;};
 i->get_keybinding=[](AtkAction*,gint)->const gchar*{return nullptr;};
 i->do_action=[](AtkAction*p,gint n)->gboolean{auto&d=data(p);if(n||!d.alive||!d.enabled||!d.action)return FALSE;try{auto action=d.action;action();return TRUE;}catch(...){return FALSE;}};
}
static void text_iface(AtkTextIface*i){
 i->get_text=[](AtkText*p,gint a,gint b)->gchar*{auto&d=data(p);if(!d.alive||d.password)return g_strdup("");const auto&t=(d.role==ATK_ROLE_ENTRY)?d.value:(d.value.empty()?d.name:d.value);gint n=gint(g_utf8_strlen(t.c_str(),-1));a=std::clamp(a,0,n);b=b<0?n:std::clamp(b,a,n);return g_utf8_substring(t.c_str(),a,b);};
 i->get_character_count=[](AtkText*p)->gint{auto&d=data(p);if(!d.alive||d.password)return 0;const auto&t=(d.role==ATK_ROLE_ENTRY)?d.value:(d.value.empty()?d.name:d.value);return gint(g_utf8_strlen(t.c_str(),-1));};
 i->get_caret_offset=[](AtkText*p)->gint{auto&d=data(p);return !d.alive||d.password?0:gint(g_utf8_strlen(d.value.c_str(),-1));};
 i->get_character_at_offset=[](AtkText*p,gint n)->gunichar{auto&d=data(p);if(!d.alive||d.password)return 0;const auto&t=(d.role==ATK_ROLE_ENTRY)?d.value:(d.value.empty()?d.name:d.value);if(n<0||n>=g_utf8_strlen(t.c_str(),-1))return 0;return g_utf8_get_char(g_utf8_offset_to_pointer(t.c_str(),n));};
 i->get_n_selections=[](AtkText*)->gint{return 0;};
}
static void component_iface(AtkComponentIface*i){
 i->get_extents=[](AtkComponent*p,gint*x,gint*y,gint*w,gint*h,AtkCoordType type){auto&d=data(p);if(w)*w=d.alive?gint(d.rect.w):0;if(h)*h=d.alive?gint(d.rect.h):0;if(x)*x=d.alive&&type==ATK_XY_WINDOW?gint(d.rect.x):G_MININT;if(y)*y=d.alive&&type==ATK_XY_WINDOW?gint(d.rect.y):G_MININT;};
 i->get_layer=[](AtkComponent*)->AtkLayer{return ATK_LAYER_WIDGET;};
 i->grab_focus=[](AtkComponent*p)->gboolean{auto&d=data(p);if(!d.alive||!d.enabled||!d.action||(d.role!=ATK_ROLE_ENTRY&&!d.password))return FALSE;try{d.action();return TRUE;}catch(...){return FALSE;}};
}
}
struct Accessibility::Impl {
 AtkObject*app{},*frame{};int scope{-1},next_scope{},w{},h{};bool started{},active{true};
 Rect protected_rect{};std::vector<Data> next;std::function<void(double,double)> dispatch;
 GMainContext*context{g_main_context_default()};std::vector<GPollFD> fds;gint priority{};bool acquired{};
 void append(Data d){if(next.size()<128&&d.rect.y<h&&d.rect.y+d.rect.h>0&&d.rect.x<w&&d.rect.x+d.rect.w>0)next.push_back(std::move(d));}
};
Accessibility::Accessibility():impl_(std::make_unique<Impl>()){}
Accessibility::~Accessibility(){shutdown();}
void Accessibility::shutdown(){auto&p=*impl_;if(p.acquired){g_main_context_release(p.context);p.acquired=false;}if(!p.started)return;for(auto*c:data(p.frame).children)retire(c);global_root=nullptr;atk_bridge_adaptor_cleanup();for(auto*c:data(p.frame).children)g_object_unref(c);data(p.frame).children.clear();data(p.app).children.clear();g_object_unref(p.frame);g_object_unref(p.app);p.frame=nullptr;p.app=nullptr;p.started=false;p.next.clear();}
void Accessibility::init(const std::string&name){auto&p=*impl_;if(p.started)return;g_set_prgname("zuno-native");g_set_application_name(name.c_str());p.app=make(ATK_ROLE_APPLICATION,name);p.frame=make(ATK_ROLE_FRAME,name);data(p.frame).parent=p.app;data(p.app).children.push_back(p.frame);global_root=p.app;auto*c=ATK_UTIL_CLASS(g_type_class_ref(ATK_TYPE_UTIL));c->get_root=[]()->AtkObject*{return global_root;};c->get_toolkit_name=[]()->const gchar*{return "ZunoOS";};c->get_toolkit_version=[]()->const gchar*{return "M10";};g_type_class_unref(c);int result=atk_bridge_adaptor_init(nullptr,nullptr);p.started=true;if(result!=0){shutdown();throw std::runtime_error("Accessibility bridge unavailable");}atk_bridge_set_event_context(p.context);std::printf("ZUNO_M110 ACCESSIBILITY_READY bridge=%d\n",result);std::fflush(stdout);}
void Accessibility::active(bool active){auto&p=*impl_;if(p.started&&p.active==active&&data(p.frame).active==active)return;p.active=active;if(!p.started)return;data(p.frame).active=active;atk_object_notify_state_change(p.frame,ATK_STATE_ACTIVE,active);if(!active)for(auto*c:data(p.frame).children)if(data(c).focus){data(c).focus=false;atk_object_notify_state_change(c,ATK_STATE_FOCUSED,FALSE);}}
void Accessibility::conceal(){auto&p=*impl_;if(!p.started)return;p.next.clear();auto&v=data(p.frame).children;while(!v.empty()){auto*c=v.back();size_t index=v.size()-1;retire(c);v.pop_back();g_signal_emit_by_name(p.frame,"children-changed::remove",guint(index),c,nullptr);g_object_unref(c);}p.scope=-2;if(data(p.frame).name!="ZunoOS locked"){data(p.frame).name="ZunoOS locked";g_object_notify(G_OBJECT(p.frame),"accessible-name");}}
void Accessibility::dispatcher(std::function<void(double,double)>f){impl_->dispatch=std::move(f);}
void Accessibility::begin(const std::string&title,int scope,int w,int h){auto&p=*impl_;p.next.clear();p.next_scope=scope;p.w=w;p.h=h;p.protected_rect={};auto name=valid(title,160);if(data(p.frame).name!=name){data(p.frame).name=name;g_object_notify(G_OBJECT(p.frame),"accessible-name");}data(p.frame).rect={0,0,double(w),double(h)};}
void Accessibility::label(double x,double y,int size,const std::string&t){auto&p=*impl_;if(t.empty())return;Rect r{x,y-size,double(std::min<size_t>(t.size(),256)*size)*.65,double(size+4)};auto&s=p.protected_rect;if(s.w>0&&r.x<s.x+s.w&&r.x+r.w>s.x&&r.y<s.y+s.h&&r.y+r.h>s.y)return;Data d;d.name=valid(t,1024);d.rect=r;p.append(std::move(d));}
void Accessibility::action(double x,double y,double w,double h,const std::string&name,std::function<void()>f,bool checked,bool enabled,bool toggle){Data d;d.name=valid(name,160);d.role=toggle?ATK_ROLE_TOGGLE_BUTTON:ATK_ROLE_PUSH_BUTTON;d.rect={x,y,w,h};d.action=std::move(f);d.checked=checked;d.enabled=enabled;impl_->append(std::move(d));}
void Accessibility::button(double x,double y,double w,double h,const std::string&name){auto f=impl_->dispatch;action(x,y,w,h,name,[f,x,y,w,h]{if(f)f(x+w/2,y+h/2);});}
void Accessibility::choice(double x,double y,double w,double h,const std::string&name,bool focused){Data d;d.name=valid(name,160);d.role=ATK_ROLE_LIST_ITEM;d.focus=focused;d.rect={x,y,w,h};auto f=impl_->dispatch;d.action=[f,x,y,w,h]{if(f)f(x+w/2,y+h/2);};impl_->append(std::move(d));}
void Accessibility::entry(double x,double y,double w,double h,const std::string&name,const std::string&value,bool focused,bool password){Data d;d.name=valid(name,160);d.value=password?"":valid(value);d.role=password?ATK_ROLE_PASSWORD_TEXT:ATK_ROLE_ENTRY;d.password=password;d.focus=focused;d.rect={x,y,w,h};auto f=impl_->dispatch;d.action=[f,x,y,w,h]{if(f)f(x+w/2,y+h/2);};impl_->append(std::move(d));}
void Accessibility::protect(double x,double y,double w,double h){impl_->protected_rect={x,y,w,h};}
void Accessibility::focus(double x,double y,double w,double h){for(auto&d:impl_->next)if(d.action&&std::abs(d.rect.x-x)<1&&std::abs(d.rect.y-y)<1&&std::abs(d.rect.w-w)<1&&std::abs(d.rect.h-h)<1)d.focus=true;}
void Accessibility::end(){auto&p=*impl_;if(!p.active)for(auto&n:p.next)n.focus=false;auto&children=data(p.frame).children;bool reset=p.scope!=p.next_scope||children.size()!=p.next.size();if(reset){while(!children.empty()){auto*c=children.back();size_t index=children.size()-1;retire(c);children.pop_back();g_signal_emit_by_name(p.frame,"children-changed::remove",guint(index),c,nullptr);g_object_unref(c);}p.scope=p.next_scope;for(auto&n:p.next){auto*c=make(n.role,n.name);data(c)=std::move(n);data(c).parent=p.frame;children.push_back(c);g_signal_emit_by_name(p.frame,"children-changed::add",guint(children.size()-1),c,nullptr);if(data(c).focus)atk_object_notify_state_change(c,ATK_STATE_FOCUSED,TRUE);}}else{for(size_t i=0;i<children.size();++i){auto*c=children[i];auto&old=data(c);auto n=std::move(p.next[i]);bool renamed=old.name!=n.name,refocus=old.focus!=n.focus,recheck=old.checked!=n.checked,text=old.value!=n.value;old=std::move(n);old.parent=p.frame;if(renamed)g_object_notify(G_OBJECT(c),"accessible-name");if(refocus)atk_object_notify_state_change(c,ATK_STATE_FOCUSED,old.focus);if(recheck)atk_object_notify_state_change(c,ATK_STATE_CHECKED,old.checked);if(text&&!old.password)g_signal_emit_by_name(c,"visible-data-changed");}}p.next.clear();}
void Accessibility::pump(){if(!impl_->started)return;for(int n=0;n<32&&g_main_context_pending(impl_->context);++n)g_main_context_iteration(impl_->context,FALSE);}
int Accessibility::prepare(std::vector<pollfd>&out){auto&p=*impl_;if(!p.started)return -1;p.acquired=g_main_context_acquire(p.context);if(!p.acquired)return 0;gboolean ready=g_main_context_prepare(p.context,&p.priority);gint timeout=-1;p.fds.resize(64);int n=g_main_context_query(p.context,p.priority,&timeout,p.fds.data(),gint(p.fds.size()));if(n>64){g_main_context_release(p.context);p.acquired=false;throw std::runtime_error("accessibility poll bound exceeded");}p.fds.resize(size_t(n));for(const auto&f:p.fds)out.push_back({f.fd,short(f.events),0});return ready?0:timeout;}
void Accessibility::dispatch(const std::vector<pollfd>&in,size_t start){auto&p=*impl_;if(!p.acquired)return;for(size_t n=0;n<p.fds.size();++n)p.fds[n].revents=in.at(start+n).revents;if(g_main_context_check(p.context,p.priority,p.fds.data(),gint(p.fds.size())))g_main_context_dispatch(p.context);g_main_context_release(p.context);p.acquired=false;}
