// Per-slot boot records. One program writes them during an update and checks
// them before root is mounted, so both sides share a single parser.
//
//   boot DEVICE FSTYPE         initramfs: authenticate the selected slot
//   verify-slot A|B            running system: check a slot against its record
//   write-record A|B BUNDLE    running system: save the bundle signature
//   repair-record A|B BUNDLE BOOT DEVICE   rescue media: rebuild a lost record
//
// A record holds the CMS block that already ends every signed update bundle.
// Certificate dates and revocation are checked by zuno-trust at installation.
// They are deliberately not checked here: a flat clock battery or an expired
// certificate must not stop an installed, unchanged system from starting.
#include <openssl/cms.h>
#include <openssl/evp.h>
#include <openssl/pem.h>
#include <openssl/x509.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cerrno>
#include <climits>
#include <dirent.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <unistd.h>
#ifndef TARGET_ARCH
#error TARGET_ARCH required
#endif
#ifndef ZUNO_COMPATIBLE
#define ZUNO_COMPATIBLE "zunoos-" TARGET_ARCH
#endif

namespace {
constexpr char magic[16] = {'Z','U','N','O','S','L','O','T','R','E','C','O','R','D','1','\n'};
constexpr size_t record_size = 65536, header_size = 64, cms_cap = record_size - header_size;
constexpr uint64_t root_cap = 3ULL << 30;   // a system slot is 3 GiB
bool booting = false;
char boot_dir[256] = "/boot-state";
bool mounted_boot = false;

[[noreturn]] void refuse(const char* reason) {
    // The initramfs console is the only log that survives a refused boot.
    FILE* out = booting ? fopen("/dev/console", "w") : nullptr;
    if (!out) out = stderr;
    fprintf(out, "ZUNO_ROOT REFUSED reason=%s\n", reason);
    fflush(out);
    if (mounted_boot) umount(boot_dir);
    _exit(2);
}
void need(bool ok, const char* reason) { if (!ok) refuse(reason); }
void say(const char* text) {
    FILE* out = booting ? fopen("/dev/console", "w") : stdout;
    if (!out) return;
    fputs(text, out);
    fflush(out);
    if (booting) fclose(out);
}

struct Fd {
    int fd;
    explicit Fd(int f) : fd(f) {}
    ~Fd() { if (fd >= 0) close(fd); }
    Fd(const Fd&) = delete;
};
bool read_at(int fd, void* buffer, size_t count, off_t offset) {
    auto* p = static_cast<unsigned char*>(buffer);
    while (count) {
        ssize_t n = pread(fd, p, count, offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return false;
        p += n; count -= size_t(n); offset += n;
    }
    return true;
}
bool write_at(int fd, const void* buffer, size_t count, off_t offset) {
    auto* p = static_cast<const unsigned char*>(buffer);
    while (count) {
        ssize_t n = pwrite(fd, p, count, offset);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) return false;
        p += n; count -= size_t(n); offset += n;
    }
    return true;
}
size_t small_file(const char* path, char* out, size_t cap) {
    Fd f(open(path, O_RDONLY | O_CLOEXEC));
    if (f.fd < 0) return 0;
    size_t used = 0;
    while (used + 1 < cap) {
        ssize_t n = read(f.fd, out + used, cap - 1 - used);
        if (n < 0 && errno == EINTR) continue;
        if (n <= 0) break;
        used += size_t(n);
    }
    out[used] = 0;
    return used;
}
// The checksum covers everything except its own 32 bytes at offset 32.
void record_digest(const unsigned char* r, unsigned char out[32]) {
    EVP_MD_CTX* c = EVP_MD_CTX_new();
    unsigned n = 0;
    need(c && EVP_DigestInit_ex(c, EVP_sha256(), nullptr) == 1 && EVP_DigestUpdate(c, r, 32) == 1 &&
         EVP_DigestUpdate(c, r + header_size, cms_cap) == 1 && EVP_DigestFinal_ex(c, out, &n) == 1 && n == 32,
         "digest");
    EVP_MD_CTX_free(c);
}

struct Manifest { char sha256[65]; uint64_t size; char version[24]; };

bool decimal(const char* s, uint64_t& out) {
    size_t n = strlen(s);
    if (!n || n > 12 || (n > 1 && s[0] == '0')) return false;
    out = 0;
    for (; *s; s++) { if (*s < '0' || *s > '9') return false; out = out * 10 + uint64_t(*s - '0'); }
    return true;
}
bool hex64(const char* s) {
    if (strlen(s) != 64) return false;
    for (; *s; s++) if (!((*s >= '0' && *s <= '9') || (*s >= 'a' && *s <= 'f'))) return false;
    return true;
}
// 1.4.0 or 1.4.0-dev.3: a digit first, then digits, lowercase letters, dots and hyphens.
bool version_text(const char* s) {
    size_t n = strlen(s);
    if (!n || n > 20 || *s < '0' || *s > '9') return false;
    for (; *s; s++)
        if (!(*s == '.' || *s == '-' || (*s >= '0' && *s <= '9') || (*s >= 'a' && *s <= 'z'))) return false;
    return true;
}
// Exactly the fields of a zuno update: anything missing, repeated or extra refuses.
Manifest parse(char* text, size_t size) {
    need(size && size < 4096 && !memchr(text, 0, size), "manifest-size");
    static const char* const names[] = {
        "update.compatible", "update.version", "bundle.format", "bundle.verity-hash", "bundle.verity-salt",
        "bundle.verity-size", "image.rootfs.sha256", "image.rootfs.size", "image.rootfs.filename"};
    constexpr size_t count = sizeof names / sizeof *names;
    const char* values[count] = {};
    char section[24] = "";
    char* next = text;
    while (next) {
        char* line = next;
        next = strchr(line, '\n');
        if (next) *next++ = 0;
        size_t length = strlen(line);
        if (!length) continue;
        for (size_t i = 0; i < length; i++) need(line[i] >= 32 && line[i] <= 126, "manifest-characters");
        if (line[0] == '[') {
            need(line[length - 1] == ']' && length - 2 < sizeof section, "manifest-section");
            memcpy(section, line + 1, length - 2);
            section[length - 2] = 0;
            continue;
        }
        char* equals = strchr(line, '=');
        need(equals && equals > line && *section, "manifest-entry");
        *equals = 0;
        char name[64];
        need(size_t(snprintf(name, sizeof name, "%s.%s", section, line)) < sizeof name, "manifest-entry");
        size_t i = 0;
        while (i < count && strcmp(names[i], name)) i++;
        need(i < count && !values[i], "manifest-field-set");
        values[i] = equals + 1;
    }
    for (auto* v : values) need(v, "manifest-field-set");
    need(!strcmp(values[0], ZUNO_COMPATIBLE), "architecture-or-channel");
    need(!strcmp(values[2], "verity") && !strcmp(values[8], "rootfs.squashfs"), "manifest-kind");
    Manifest m{};
    need(hex64(values[6]) && decimal(values[7], m.size) && m.size && m.size <= root_cap && m.size % 4096 == 0,
         "manifest-image");
    need(version_text(values[1]), "manifest-version");
    strcpy(m.sha256, values[6]);
    strcpy(m.version, values[1]);
    return m;
}

const char* leaf_path() {
#ifdef ZUNO_BOOTCHECK_TEST
    if (const char* p = getenv("ZUNO_TEST_LEAF")) return p;
#endif
    return "/usr/lib/zunoos/trust/update/leaf.pem";
}
// Only the enrolled leaf may have signed. Certificates inside the message are ignored.
Manifest authenticate(const unsigned char* data, size_t size) {
    FILE* f = fopen(leaf_path(), "re");
    need(f, "leaf-missing");
    X509* leaf = PEM_read_X509(f, nullptr, nullptr, nullptr);
    fclose(f);
    need(leaf, "leaf-parse");
    EVP_PKEY* key = X509_get0_pubkey(leaf);
    need(key && EVP_PKEY_is_a(key, "RSA") && EVP_PKEY_get_bits(key) >= 4096, "leaf-key");
    const unsigned char* p = data;
    CMS_ContentInfo* cms = d2i_CMS_ContentInfo(nullptr, &p, long(size));
    need(cms && p == data + size && OBJ_obj2nid(CMS_get0_type(cms)) == NID_pkcs7_signed && CMS_is_detached(cms) == 0,
         "record-signature-format");
    auto* infos = CMS_get0_SignerInfos(cms);
    need(infos && sk_CMS_SignerInfo_num(infos) == 1, "record-signer-count");
    X509_ALGOR* algorithm = nullptr;
    CMS_SignerInfo_get0_algs(sk_CMS_SignerInfo_value(infos, 0), nullptr, nullptr, &algorithm, nullptr);
    const ASN1_OBJECT* oid = nullptr;
    X509_ALGOR_get0(&oid, nullptr, nullptr, algorithm);
    need(oid && OBJ_obj2nid(oid) == NID_sha256, "record-digest-algorithm");
    STACK_OF(X509)* allowed = sk_X509_new_null();
    BIO* out = BIO_new(BIO_s_mem());
    need(allowed && out && sk_X509_push(allowed, leaf) == 1, "memory");
    need(CMS_verify(cms, allowed, nullptr, nullptr, out,
                    CMS_BINARY | CMS_NOINTERN | CMS_NO_SIGNER_CERT_VERIFY) == 1, "record-signature");
    static char text[4096];
    int n = BIO_read(out, text, sizeof text - 1);
    need(n > 0 && BIO_ctrl_pending(out) == 0, "manifest-size");
    text[n] = 0;
    BIO_free(out);
    sk_X509_free(allowed);
    CMS_ContentInfo_free(cms);
    X509_free(leaf);
    return parse(text, size_t(n));
}

unsigned char record[record_size];
Manifest check_record() {
    need(!memcmp(record, magic, sizeof magic), "record-empty-or-unknown");
    uint32_t n = uint32_t(record[16]) | uint32_t(record[17]) << 8 | uint32_t(record[18]) << 16 | uint32_t(record[19]) << 24;
    need(n && n <= cms_cap, "record-length");
    for (size_t i = 20; i < 32; i++) need(!record[i], "record-reserved");
    unsigned char sum[32];
    record_digest(record, sum);
    need(!memcmp(sum, record + 32, 32), "record-checksum");
    return authenticate(record + header_size, n);
}
void record_path(char slot, char out[320]) { snprintf(out, 320, "%s/slots/%c.rec", boot_dir, slot); }
int open_record(char slot, int flags) {
    char path[320];
    record_path(slot, path);
    int fd = open(path, flags | O_CLOEXEC | O_NOFOLLOW);
    need(fd >= 0, "record-missing");
    struct stat st{};
    need(!fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1 && st.st_size == off_t(record_size), "record-file");
    return fd;
}
Manifest load(char slot) {
    Fd f(open_record(slot, O_RDONLY));
    need(read_at(f.fd, record, record_size, 0), "record-read");
    return check_record();
}

void check_payload(const char* device, const Manifest& m) {
    Fd f(open(device, O_RDONLY | O_CLOEXEC));
    need(f.fd >= 0, "device-open");
    uint64_t capacity = 0;
    struct stat st{};
    need(!fstat(f.fd, &st), "device-stat");
    if (S_ISBLK(st.st_mode)) need(!ioctl(f.fd, BLKGETSIZE64, &capacity), "device-size");
    else { need(S_ISREG(st.st_mode), "device-type"); capacity = uint64_t(st.st_size); }
    need(m.size <= capacity, "device-too-small");
    EVP_MD_CTX* c = EVP_MD_CTX_new();
    need(c && EVP_DigestInit_ex(c, EVP_sha256(), nullptr) == 1, "digest");
    static unsigned char buffer[1 << 20];
    // Drop pages while updating: the installer service has a 64 MiB limit. At
    // boot keep them, because the same data is about to be mounted.
    for (uint64_t at = 0; at < m.size;) {
        size_t n = m.size - at < sizeof buffer ? size_t(m.size - at) : sizeof buffer;
        need(read_at(f.fd, buffer, n, off_t(at)), "device-read");
        need(EVP_DigestUpdate(c, buffer, n) == 1, "digest");
        if (!booting) posix_fadvise(f.fd, off_t(at), off_t(n), POSIX_FADV_DONTNEED);
        at += n;
    }
    unsigned char sum[32];
    unsigned length = 0;
    need(EVP_DigestFinal_ex(c, sum, &length) == 1 && length == 32, "digest");
    EVP_MD_CTX_free(c);
    char text[65];
    for (int i = 0; i < 32; i++) snprintf(text + 2 * i, 3, "%02x", sum[i]);
    need(!strcmp(text, m.sha256), "payload-digest");
}

// Partition names come from the kernel, so no disk name is assumed.
bool part_name(const char* directory, char out[64]) {
    char path[512], text[1024];
    snprintf(path, sizeof path, "%s/uevent", directory);
    if (!small_file(path, text, sizeof text)) return false;
    for (char* line = strtok(text, "\n"); line; line = strtok(nullptr, "\n"))
        if (!strncmp(line, "PARTNAME=", 9) && strlen(line + 9) < 64) { strcpy(out, line + 9); return true; }
    return false;
}
void mount_boot(const char* device) {
    char real[PATH_MAX], sys[PATH_MAX + 32], disk[PATH_MAX], name[64];
    need(realpath(device, real) && !strncmp(real, "/dev/", 5), "device-path");
    snprintf(sys, sizeof sys, "/sys/class/block/%s", real + 5);
    need(realpath(sys, disk), "device-sysfs");
    char* tail = strrchr(disk, '/');
    need(tail, "device-sysfs");
    *tail = 0;
    DIR* d = opendir(disk);
    need(d, "device-parent");
    char found[300] = "";
    while (dirent* e = readdir(d)) {
        char child[PATH_MAX + 300];
        snprintf(child, sizeof child, "%s/%s", disk, e->d_name);
        if (e->d_name[0] != '.' && part_name(child, name) && !strcmp(name, "ZUNOBOOT")) {
            need(!*found, "duplicate-boot-partition");
            snprintf(found, sizeof found, "/dev/%s", e->d_name);
        }
    }
    closedir(d);
    need(*found, "boot-partition-missing");
    strcpy(boot_dir, "/run/zuno-bootcheck");
    need(!mkdir(boot_dir, 0700) || errno == EEXIST, "boot-directory");
    need(!mount(found, boot_dir, "ext2", MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC, nullptr), "boot-mount");
    mounted_boot = true;
}
char selected_slot() {
    static char line[8192];
    need(small_file("/proc/cmdline", line, sizeof line), "cmdline");
    char slot = 0;
    for (char* word = strtok(line, " \n\t"); word; word = strtok(nullptr, " \n\t")) {
        if (strncmp(word, "rauc.slot=", 10)) continue;
        need(!slot, "duplicate-slot");
        need(!strcmp(word + 10, "A") || !strcmp(word + 10, "B"), "invalid-slot");
        slot = word[10];
    }
    need(slot, "slot-missing");
    return slot;
}
void require_partition(const char* device, char slot) {
    char real[PATH_MAX], sys[PATH_MAX + 32], name[64], want[16];
    need(realpath(device, real) && !strncmp(real, "/dev/", 5), "device-path");
    snprintf(sys, sizeof sys, "/sys/class/block/%s", real + 5);
    snprintf(want, sizeof want, "ZUNO_ROOT_%c", slot);
    need(part_name(sys, name) && !strcmp(name, want), "slot-device-mismatch");
}
int boot(const char* device, const char* type) {
    booting = true;
    need(!strcmp(type, "squashfs"), "root-filesystem");
    char slot = selected_slot(), text[256];
    require_partition(device, slot);
    mount_boot(device);
    Manifest m = load(slot);
    need(!umount(boot_dir), "boot-unmount");
    mounted_boot = false;
    snprintf(text, sizeof text, "ZUNO_ROOT BEGIN slot=%c version=%s bytes=%llu\n", slot, m.version, (unsigned long long)m.size);
    say(text);
    check_payload(device, m);
    snprintf(text, sizeof text, "ZUNO_ROOT VERIFIED slot=%c version=%s sha256=%s\n", slot, m.version, m.sha256);
    say(text);
    return 0;
}
char slot_arg(const char* s) {
    need(!strcmp(s, "A") || !strcmp(s, "B"), "slot-argument");
    return *s;
}
void slot_device(char slot, char out[320]) {
    snprintf(out, 320, "/dev/disk/by-partlabel/ZUNO_ROOT_%c", slot);
#ifdef ZUNO_BOOTCHECK_TEST
    if (const char* p = getenv("ZUNO_TEST_DEVICES")) snprintf(out, 320, "%s/%c", p, slot);
#endif
}
int verify_slot(char slot) {
    char device[320];
    slot_device(slot, device);
    Manifest m = load(slot);
    check_payload(device, m);
    printf("ZUNO_ROOT SLOT_VERIFIED slot=%c version=%s sha256=%s\n", slot, m.version, m.sha256);
    return 0;
}
// Fill and authenticate a record from a bundle. Leaves it in fresh and in record.
Manifest record_from(const char* bundle, unsigned char* fresh) {
    Fd f(open(bundle, O_RDONLY | O_CLOEXEC | O_NOFOLLOW));
    need(f.fd >= 0, "bundle-open");
    struct stat st{};
    unsigned char tail[8];
    need(!fstat(f.fd, &st) && S_ISREG(st.st_mode) && st.st_size > 8 && read_at(f.fd, tail, 8, st.st_size - 8), "bundle-read");
    uint64_t n = 0;
    for (unsigned char b : tail) n = n << 8 | b;
    need(n && n <= cms_cap && n <= uint64_t(st.st_size) - 8, "bundle-signature");
    memset(fresh, 0, record_size);
    memcpy(fresh, magic, sizeof magic);
    for (int i = 0; i < 4; i++) fresh[16 + i] = (unsigned char)(n >> (8 * i));
    need(read_at(f.fd, fresh + header_size, size_t(n), st.st_size - 8 - off_t(n)), "bundle-read");
    record_digest(fresh, fresh + 32);
    memcpy(record, fresh, record_size);
    return check_record();
}
void store(int fd, const unsigned char* fresh) {
    need(write_at(fd, fresh, record_size, 0) && !fsync(fd), "record-write");
    posix_fadvise(fd, 0, 0, POSIX_FADV_DONTNEED);
    need(read_at(fd, record, record_size, 0) && !memcmp(record, fresh, record_size), "record-readback");
}
unsigned char fresh[record_size];
int write_record(char slot, const char* bundle) {
#ifndef ZUNO_BOOTCHECK_TEST
    // The running slot's own record must never be opened for writing.
    need(selected_slot() != slot, "active-slot");
#endif
    Manifest m = record_from(bundle, fresh);
    // Rewrite in place. The file already has its blocks, so ext2 metadata stays put.
    Fd f(open_record(slot, O_RDWR));
    store(f.fd, fresh);
    printf("ZUNO_ROOT RECORD_WRITTEN slot=%c version=%s sha256=%s\n", slot, m.version, m.sha256);
    return 0;
}
// Rescue only. The bundle proves what the slot should hold, and the slot must
// already hold exactly that. This restores a record; it never approves new contents.
int repair_record(char slot, const char* bundle, const char* boot_path, const char* device) {
#ifndef ZUNO_BOOTCHECK_TEST
    static char line[8192];
    need(small_file("/proc/cmdline", line, sizeof line) && !strstr(line, "rauc.slot="), "rescue-media-required");
#endif
    need(strlen(boot_path) < sizeof boot_dir, "boot-directory");
    strcpy(boot_dir, boot_path);
    Manifest m = record_from(bundle, fresh);
    check_payload(device, m);
    char path[320];
    record_path(slot, path);
    // A lost or resized file is recreated at its full size.
    Fd f(open(path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600));
    struct stat st{};
    need(f.fd >= 0 && !fstat(f.fd, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1, "record-file");
    need(!ftruncate(f.fd, off_t(record_size)), "record-size");
    store(f.fd, fresh);
    printf("ZUNO_ROOT RECORD_REPAIRED slot=%c version=%s sha256=%s\n", slot, m.version, m.sha256);
    return 0;
}
}  // namespace

int main(int argc, char** argv) {
#ifdef ZUNO_BOOTCHECK_TEST
    if (const char* p = getenv("ZUNO_TEST_BOOT")) snprintf(boot_dir, sizeof boot_dir, "%s", p);
#endif
    if (argc == 4 && !strcmp(argv[1], "boot")) return boot(argv[2], argv[3]);
    if (argc == 3 && !strcmp(argv[1], "verify-slot")) return verify_slot(slot_arg(argv[2]));
    if (argc == 4 && !strcmp(argv[1], "write-record")) return write_record(slot_arg(argv[2]), argv[3]);
    if (argc == 6 && !strcmp(argv[1], "repair-record")) return repair_record(slot_arg(argv[2]), argv[3], argv[4], argv[5]);
    fputs("usage: zuno-bootcheck boot DEVICE FSTYPE | verify-slot A|B | write-record A|B BUNDLE | repair-record A|B BUNDLE BOOT DEVICE\n", stderr);
    return 64;
}
