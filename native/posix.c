/* POSIX operations whose layout or constants differ across supported systems.
 * Policy and editor state live in K1. Signal handlers only set flags. */
#define _DEFAULT_SOURCE
#define _DARWIN_C_SOURCE
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

static volatile sig_atomic_t stop, resize, suspend_editor;

static void note_signal(int sig) {
    if (sig == SIGWINCH || sig == SIGCONT) resize = 1;
    else if (sig == SIGTSTP) suspend_editor = 1;
    else stop = sig;
}

void rk_signals(void) {
    struct sigaction a = {0};
    sigemptyset(&a.sa_mask);
    a.sa_handler = note_signal;
    int signals[] = {SIGWINCH, SIGTSTP, SIGCONT, SIGTERM, SIGHUP, SIGINT};
    for (size_t i = 0; i < sizeof signals / sizeof *signals; i++)
        sigaction(signals[i], &a, NULL);
    signal(SIGPIPE, SIG_IGN);
    signal(SIGXFSZ, SIG_IGN);
}
int rk_signal(void) {
    if (stop) return 1;
    if (suspend_editor) { suspend_editor = 0; return 2; }
    if (resize) { resize = 0; return 3; }
    return 0;
}
/* Run in ordinary process context after editor cleanup. The parent
   should observe the original signal even when Red caught it first. */
void rk_finish_signal(void) {
    int sig = stop;
    if (!sig) return;
    if (signal(sig, SIG_DFL) != SIG_ERR) raise(sig);
    _exit(128 + sig);
}

void rk_suspend(void) { raise(SIGSTOP); }

void rk_cell_size(uint16_t *width, uint16_t *height) {
    struct winsize size;
    if (ioctl(STDOUT_FILENO, TIOCGWINSZ, &size) || !size.ws_col || !size.ws_row) return;
    *width = size.ws_xpixel / size.ws_col;
    *height = size.ws_ypixel / size.ws_row;
}

#ifdef __APPLE__
/* A pathname alone cannot identify the terminal if it is reused. */
int rk_same_foreground_tty(int input) {
    struct stat source, output;
    return !fstat(input, &source) && !fstat(STDOUT_FILENO, &output)
        && S_ISCHR(source.st_mode) && source.st_dev == output.st_dev
        && source.st_ino == output.st_ino && source.st_rdev == output.st_rdev
        && tcgetpgrp(input) == getpgrp();
}

int rk_reopen_output_tty(void) {
    char name[PATH_MAX];
    if (tcgetpgrp(STDOUT_FILENO) != getpgrp()
        || ttyname_r(STDOUT_FILENO, name, sizeof name) != 0) return -1;
    int input = open(name, O_RDONLY | O_NOCTTY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (input < 0) return -1;
    if (input <= STDERR_FILENO || !rk_same_foreground_tty(input)) {
        close(input);
        return -1;
    }
    return input;
}
#endif

/* A timeout also lets the editor check for external file changes. */
int rk_input_from(int fd, void *data, size_t capacity, int timeout) {
    struct pollfd input = {.fd = fd, .events = POLLIN};
    int ready = poll(&input, 1, timeout);
    if (ready < 0) return errno == EINTR ? 0 : -1;
    if (!ready) return 0;
    ssize_t n = read(input.fd, data, capacity);
    if (n < 0 && (errno == EINTR || errno == EAGAIN)) return 0;
    return n <= 0 ? -1 : (int)n;
}

int rk_input(void *data, size_t capacity, int timeout) {
    return rk_input_from(STDIN_FILENO, data, capacity, timeout);
}
