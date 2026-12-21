#!/usr/bin/env python3
"""Add sleep locking to the retained ZunoOS Weston shell source."""
from pathlib import Path
import sys


def patch(path, changes):
    source = path.read_text()
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError(f'Unexpected Weston source at {old!r}')
        source = source.replace(old, new)
    path.write_text(source)


shell = Path(sys.argv[1]) / 'desktop-shell'
patch(shell / 'shell.h', [
    ('struct desktop_shell {', '''struct desktop_shell {
	struct wl_event_source *sleep_listener;
	int sleep_socket;
	int sleep_client;'''),
])
patch(shell / 'shell.c', [
    ('#include <sys/types.h>', '''#include <sys/types.h>
#include <sys/socket.h>
#include <sys/un.h>'''),
    ('static void lock(struct desktop_shell *shell);', '''static void lock(struct desktop_shell *shell);
static void sleep_lock_ready(struct desktop_shell *shell)
{
	if (shell->sleep_client < 0)
		return;
	(void)send(shell->sleep_client, "L", 1, MSG_DONTWAIT | MSG_NOSIGNAL);
	close(shell->sleep_client);
	shell->sleep_client = -1;
}'''),
    ('weston_log("ZUNO_M110 LOCK_MAPPED\\n");', '''weston_log("ZUNO_M110 LOCK_MAPPED\\n");
	sleep_lock_ready(shell);'''),
    ('if (shell->locked)\n\t\tresume_desktop(shell);', '''if (shell->locked && access("/run/zuno-sleep", F_OK) != 0)
		resume_desktop(shell);'''),
    ('static void\nshell_destroy(struct wl_listener *listener, void *data)', '''static int
sleep_lock_requested(int socket_fd, uint32_t mask, void *data)
{
	struct desktop_shell *shell = data;
	struct ucred peer;
	socklen_t size = sizeof peer;
	int fd = accept4(socket_fd, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK);
	if (fd < 0)
		return 0;
	if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &size) ||
	    size != sizeof peer || peer.uid != 0 ||
	    access("/run/zuno-sleep", F_OK) != 0) {
		close(fd);
		return 0;
	}
	if (shell->sleep_client >= 0)
		close(shell->sleep_client);
	shell->sleep_client = fd;
	if (!shell->locked) {
		struct weston_seat *seat;
		wl_list_for_each(seat, &shell->compositor->seat_list, link)
			weston_seat_break_desktop_grabs(seat);
		lock(shell);
	}
	weston_compositor_wake(shell->compositor);
	if (shell->lock_view)
		sleep_lock_ready(shell);
	else
		unlock(shell);
	return 0;
}

static void
sleep_lock_listen(struct desktop_shell *shell, struct wl_event_loop *loop)
{
	const struct sockaddr_un address = {
		.sun_family = AF_UNIX, .sun_path = "/run/zuno-lock/sleep.sock"
	};
	int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC | SOCK_NONBLOCK, 0);
	if (fd < 0)
		return;
	unlink(address.sun_path);
	if (bind(fd, (const struct sockaddr *)&address, sizeof address) == 0 &&
	    listen(fd, 4) == 0)
		shell->sleep_listener = wl_event_loop_add_fd(loop, fd, WL_EVENT_READABLE,
							  sleep_lock_requested, shell);
	if (shell->sleep_listener)
		shell->sleep_socket = fd;
	else
		close(fd);
}

static void
shell_destroy(struct wl_listener *listener, void *data)'''),
    ('shell->destroying = true;', '''shell->destroying = true;
	if (shell->sleep_listener) {
		wl_event_source_remove(shell->sleep_listener);
		close(shell->sleep_socket);
		unlink("/run/zuno-lock/sleep.sock");
	}
	if (shell->sleep_client >= 0)
		close(shell->sleep_client);'''),
    ('shell->compositor = ec;', '''shell->compositor = ec;
	shell->sleep_client = -1;'''),
    ('wl_event_loop_add_idle(loop, launch_desktop_shell_process, shell);', '''wl_event_loop_add_idle(loop, launch_desktop_shell_process, shell);
	sleep_lock_listen(shell, loop);'''),
    ('if (access("/run/zuno-lock/locked", F_OK) == 0) lock(shell);', '''if (access("/run/zuno-lock/locked", F_OK) == 0 ||
	    access("/run/zuno-sleep", F_OK) == 0) lock(shell);'''),
])
