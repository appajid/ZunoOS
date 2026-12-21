// A QEMU plugin for measuring per-vCPU scheduling in cross-architecture desktop VMs.
#include <pthread.h>
#include <pthread/qos.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <qemu-plugin.h>

extern "C" {
QEMU_PLUGIN_EXPORT int qemu_plugin_version = QEMU_PLUGIN_VERSION;
}

static void configure_worker(unsigned index, void *) {
    auto previous = qos_class_self();
    auto result = pthread_set_qos_class_self_np(QOS_CLASS_USER_INITIATED, 0);
    uint64_t thread = 0;
    pthread_threadid_np(nullptr, &thread);
    std::fprintf(stderr, "ZUNO_VCPU_QOS cpu=%u thread=%llu before=%u after=%u rc=%d\n",
                 index, static_cast<unsigned long long>(thread), unsigned(previous),
                 unsigned(qos_class_self()), result);
}

extern "C" QEMU_PLUGIN_EXPORT int qemu_plugin_install(qemu_plugin_id_t id,
        const qemu_info_t *info, int argc, char **) {
    if (argc || !info->system_emulation || std::strcmp(info->target_name, "x86_64") ||
        info->system.smp_vcpus != 4)
        return 1;
    qemu_plugin_register_vcpu_init_cb(id, configure_worker, nullptr);
    return 0;
}
