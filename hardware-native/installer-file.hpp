#pragma once
#include <glib.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cerrno>
#include <string>
#include <vector>

namespace zuno_installer {
struct Package { size_t size; const char* digest; const char* staged; };
constexpr Package apk{2339700,"9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0","/run/zuno-apk-inbox/installer.apk"};
constexpr Package npp{8594928,"5518ad65f576b993c48da1878bda83a62f7a101d246aefab472379ca8800390c","/run/zuno-7zip-inbox/npp.exe"};
constexpr Package exe{1659704,"9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec","/run/zuno-7zip-inbox/installer.exe"};
inline bool android(const std::string& name) {
    return name.size()>4 && g_ascii_strcasecmp(name.c_str()+name.size()-4,".apk")==0;
}
inline bool executable(const std::string& name) {
    return name.size() > 4 && g_ascii_strcasecmp(name.c_str()+name.size()-4, ".exe") == 0;
}
inline bool read_verified(int dir, const std::string& name, std::vector<char>& bytes, const Package& package) {
    const size_t size=package.size;
    int fd = openat(dir, name.c_str(), O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    if (fd < 0) return false;
    struct stat st{};
    bool ok = fstat(fd,&st)==0 && S_ISREG(st.st_mode) && st.st_size==off_t(size);
    if (ok) {
        bytes.resize(size);
        size_t offset = 0;
        while (offset < size) {
            ssize_t n = read(fd,bytes.data()+offset,size-offset);
            if (n<0 && errno==EINTR) continue;
            if (n<=0) break;
            offset+=size_t(n);
        }
        char extra;
        ok = offset==size && read(fd,&extra,1)==0;
    }
    close(fd);
    if (!ok) return false;
    char* hash=g_compute_checksum_for_data(G_CHECKSUM_SHA256,reinterpret_cast<const guchar*>(bytes.data()),bytes.size());
    ok = hash && g_str_equal(hash,package.digest);
    g_free(hash);
    return ok;
}
inline bool stage(const std::vector<char>& bytes,const Package& package) {
    std::string temp=std::string(package.staged)+".XXXXXX";
    int fd=mkstemp(temp.data());
    if (fd<0) return false;
    size_t offset=0;
    while (offset<bytes.size()) {
        ssize_t n=write(fd,bytes.data()+offset,bytes.size()-offset);
        if (n<0 && errno==EINTR) continue;
        if (n<=0) break;
        offset+=size_t(n);
    }
    bool ok=offset==bytes.size() && fchmod(fd,0644)==0;
    if (close(fd)!=0) ok=false;
    if (ok) ok=rename(temp.c_str(),package.staged)==0;
    if (!ok) unlink(temp.c_str());
    return ok;
}
}
