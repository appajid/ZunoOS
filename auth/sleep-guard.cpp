#include <charconv>
#include <cstdio>
#include <cstring>
#include <poll.h>
#include <string_view>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

namespace {
bool lock_desktop(pid_t compositor) {
    const int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
    if (fd < 0)
        return false;
    sockaddr_un address{};
    address.sun_family = AF_UNIX;
    std::strcpy(address.sun_path, "/run/zuno-lock/sleep.sock");
    ucred peer{};
    socklen_t size = sizeof peer;
    pollfd ready{fd, POLLIN, 0};
    char ack{};
    const bool locked = connect(fd, reinterpret_cast<sockaddr*>(&address), sizeof address) == 0 &&
        getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &size) == 0 &&
        size == sizeof peer && peer.pid == compositor &&
        poll(&ready, 1, 8000) == 1 &&
        recv(fd, &ack, sizeof ack, 0) == sizeof ack && ack == 'L';
    close(fd);
    return locked;
}
}

int main(int argc, char** argv) {
    if (argc == 2) {
        const std::string_view value(argv[1]);
        pid_t compositor{};
        const auto [end, error] = std::from_chars(value.begin(), value.end(), compositor);
        if (error == std::errc{} && end == value.end() && compositor > 0 && lock_desktop(compositor)) {
            std::puts("ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED");
            return 0;
        }
    }
    std::fputs("ZUNO_ALPHA_SLEEP_LOCK_REFUSED\n", stderr);
    return 1;
}
