// Independent native protocol verifier, present only in development fixtures.
#include "ipc.hpp"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include <unistd.h>

using Message=std::unique_ptr<DBusMessage,decltype(&dbus_message_unref)>;
static void require(bool ok,const char* text) { if (!ok) throw std::runtime_error(text); }
static void passed(const char* name) { std::printf("M4_CHECK name=%s ok=1\n",name); }
struct Bus {
    DBusConnection* c=dbus_bus_get_private(DBUS_BUS_SYSTEM,nullptr);
    Bus() { require(c,"bus connect"); dbus_connection_set_exit_on_disconnect(c,false); }
    ~Bus() { dbus_connection_close(c); dbus_connection_unref(c); }
    Message request(const char* method,const char* iface=zuno::interface,const char* path=zuno::path,const char* dest=zuno::destination) {
        Message m(dbus_message_new_method_call(dest,path,iface,method),dbus_message_unref); require(bool(m),"message allocate"); return m;
    }
    Message call(Message m) {
        DBusPendingCall* pending=nullptr;
        require(dbus_connection_send_with_reply(c,m.get(),&pending,1000) && pending,"send");
        auto end=std::chrono::steady_clock::now()+std::chrono::seconds(2);
        while (!dbus_pending_call_get_completed(pending) && std::chrono::steady_clock::now()<end) dbus_connection_read_write_dispatch(c,10);
        auto* raw=dbus_pending_call_steal_reply(pending); dbus_pending_call_cancel(pending); dbus_pending_call_unref(pending);
        require(raw,"reply timeout"); return Message(raw,dbus_message_unref);
    }
    zuno::State get() {
        auto m=call(request("GetState")); return state(m);
    }
    static zuno::State state(const Message& m) {
        require(dbus_message_get_type(m.get())==DBUS_MESSAGE_TYPE_METHOD_RETURN,"state error reply");
        require(std::strcmp(dbus_message_get_signature(m.get()),"tub")==0,"state signature");
        zuno::State s{}; dbus_bool_t flag=0;
        require(dbus_message_get_args(m.get(),nullptr,DBUS_TYPE_UINT64,&s.epoch,DBUS_TYPE_UINT32,&s.revision,DBUS_TYPE_BOOLEAN,&flag,DBUS_TYPE_INVALID),"state args");
        require(s.epoch!=0,"zero epoch"); s.reduced_motion=flag; return s;
    }
    Message set(bool value,zuno::State expected) {
        auto m=request("SetReducedMotion"); dbus_bool_t flag=value;
        require(dbus_message_append_args(m.get(),DBUS_TYPE_BOOLEAN,&flag,DBUS_TYPE_UINT64,&expected.epoch,DBUS_TYPE_UINT32,&expected.revision,DBUS_TYPE_INVALID),"set args");
        return call(std::move(m));
    }
    static void error(const Message& m,const char* expected) {
        require(dbus_message_get_type(m.get())==DBUS_MESSAGE_TYPE_ERROR,"expected typed error");
        const char* name=dbus_message_get_error_name(m.get());
        if (!name || std::strcmp(name,expected)) throw std::runtime_error(std::string("expected ")+expected+", got "+(name ? name : "null"));
    }
};
static bool same(zuno::State a,zuno::State b) { return a.epoch==b.epoch && a.revision==b.revision && a.reduced_motion==b.reduced_motion; }
static void spoof(Bus& b) {
    DBusError error=DBUS_ERROR_INIT;
    int result=dbus_bus_request_name(b.c,zuno::destination,DBUS_NAME_FLAG_DO_NOT_QUEUE,&error);
    bool denied=result==-1 && dbus_error_has_name(&error,DBUS_ERROR_ACCESS_DENIED);
    dbus_error_free(&error); require(denied,"service name ownership not denied"); passed("name-ownership-denied");
}
static void basic(Bus& b) {
    auto ping=b.call(b.request("Ping")); dbus_uint32_t version=0;
    require(std::strcmp(dbus_message_get_signature(ping.get()),"u")==0 && dbus_message_get_args(ping.get(),nullptr,DBUS_TYPE_UINT32,&version,DBUS_TYPE_INVALID) && version==1,"version"); passed("version");
    auto xml=b.call(b.request("Introspect","org.freedesktop.DBus.Introspectable")); const char* text=nullptr;
    require(dbus_message_get_args(xml.get(),nullptr,DBUS_TYPE_STRING,&text,DBUS_TYPE_INVALID) && text && std::strstr(text,"SetReducedMotion") && std::strstr(text,"expected_revision"),"introspection"); passed("introspection");
    auto original=b.get(); auto changed=Bus::state(b.set(!original.reduced_motion,original));
    require(changed.revision==original.revision+1 && changed.reduced_motion!=original.reduced_motion && same(changed,b.get()),"roundtrip"); passed("write-read");
    Bus::error(b.set(original.reduced_motion,original),"org.zunoos.Platform1.Error.Conflict"); require(same(changed,b.get()),"conflict mutated state"); passed("stale-revision");
    auto stale=changed; stale.epoch^=1;
    Bus::error(b.set(original.reduced_motion,stale),"org.zunoos.Platform1.Error.StaleInstance"); require(same(changed,b.get()),"epoch mutated state"); passed("stale-instance");
    require(same(changed,Bus::state(b.set(changed.reduced_motion,changed))),"idempotent write"); passed("idempotent");
    auto bad=b.request("SetReducedMotion"); const char* wrong="not a boolean";
    require(dbus_message_append_args(bad.get(),DBUS_TYPE_STRING,&wrong,DBUS_TYPE_INVALID),"bad request construction");
    Bus::error(b.call(std::move(bad)),DBUS_ERROR_INVALID_ARGS); passed("wrong-type");
    auto extra=b.request("GetState"); dbus_uint32_t n=7;
    require(dbus_message_append_args(extra.get(),DBUS_TYPE_UINT32,&n,DBUS_TYPE_INVALID),"extra args construction");
    Bus::error(b.call(std::move(extra)),DBUS_ERROR_INVALID_ARGS); passed("extra-argument");
    Bus::error(b.call(b.request("SetReducedMotion")),DBUS_ERROR_INVALID_ARGS); passed("missing-arguments");
    Bus::error(b.call(b.request("Missing")),DBUS_ERROR_UNKNOWN_METHOD); passed("unknown-method");
    Bus::error(b.call(b.request("GetState","org.zunoos.Platform2")),"org.freedesktop.DBus.Error.UnknownInterface"); passed("wrong-interface-version");
    Bus::error(b.call(b.request("GetState",zuno::interface,"/org/zunoos/Missing")),"org.freedesktop.DBus.Error.UnknownObject"); passed("wrong-object");
    require(same(changed,b.get()),"invalid requests changed state"); passed("negative-state-integrity");
    auto restored=Bus::state(b.set(original.reduced_motion,changed)); require(restored.reduced_motion==original.reduced_motion,"restore"); passed("restore");
    spoof(b);
    std::vector<long long> latency; latency.reserve(1000);
    for (int i=0;i<1000;++i) {
        auto begin=std::chrono::steady_clock::now(); auto result=b.get();
        latency.push_back(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-begin).count());
        require(same(result,restored),"stress state changed");
    }
    auto sorted=latency; std::sort(sorted.begin(),sorted.end()); require(sorted[949]<=50000,"IPC p95 exceeds 50 ms");
    std::printf("M4_CHECK name=roundtrips ok=1 count=1000 p50_us=%lld p95_us=%lld max_us=%lld\n",sorted[499],sorted[949],sorted.back());
    for (size_t i=0;i<latency.size();++i) std::printf("M4_LATENCY n=%zu us=%lld\n",i+1,latency[i]);
}
int main(int argc,char** argv) {
    try {
        require(argc==2,"usage: ipc-check basic|denied|spoof|get"); Bus bus;
        if (!std::strcmp(argv[1],"basic")) basic(bus);
        else if (!std::strcmp(argv[1],"spoof")) spoof(bus);
        else if (!std::strcmp(argv[1],"denied")) {
            Bus::error(bus.call(bus.request("Ping")),DBUS_ERROR_ACCESS_DENIED); passed("unauthorized-call");
            const char* name=zuno::destination; auto request=bus.request("GetNameOwner",DBUS_INTERFACE_DBUS,DBUS_PATH_DBUS,DBUS_SERVICE_DBUS);
            require(dbus_message_append_args(request.get(),DBUS_TYPE_STRING,&name,DBUS_TYPE_INVALID),"owner args");
            auto owner=bus.call(std::move(request)); const char* unique=nullptr;
            require(dbus_message_get_args(owner.get(),nullptr,DBUS_TYPE_STRING,&unique,DBUS_TYPE_INVALID),"owner reply");
            Bus::error(bus.call(bus.request("Ping",zuno::interface,zuno::path,unique)),DBUS_ERROR_ACCESS_DENIED); passed("unique-name-bypass-denied"); spoof(bus);
        } else if (!std::strcmp(argv[1],"get")) { auto s=bus.get(); std::printf("M4_STATE epoch=%llu revision=%u reduced_motion=%u\n",static_cast<unsigned long long>(s.epoch),s.revision,s.reduced_motion); }
        else throw std::runtime_error("unknown command");
        std::printf("M4_CHECKS_PASS mode=%s uid=%u\n",argv[1],getuid()); return 0;
    } catch (const std::exception& e) { std::fprintf(stderr,"M4_CHECK_ERROR %s\n",e.what()); return 1; }
}
