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
#include <termios.h>
#include <unistd.h>

static volatile sig_atomic_t stop, resize, suspend_editor;

static void note_signal(int sig) {
    if (sig == SIGWINCH || sig == SIGCONT) resize = 1;
    else if (sig == SIGTSTP) suspend_editor = 1;
    /* A closing terminal and its shell can both signal us. Report the
     * first request after saving the draft and restoring the terminal. */
    else if (!stop) stop = sig;
}

void rk_signals(void) {
    struct sigaction a = {0};
    sigemptyset(&a.sa_mask);
    sigaddset(&a.sa_mask, SIGHUP);
    sigaddset(&a.sa_mask, SIGTERM);
    sigaddset(&a.sa_mask, SIGINT);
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
int rk_stopping(void) { return stop != 0; }

/* A terminal write can be interrupted by a stop request. Unlike a
 * regular file write it must not blindly resume the unfinished frame.
 * During cleanup, try the terminal reset sequences only if the terminal
 * still takes output. Leave the shell's descriptor flags untouched. */
int64_t rk_terminal_write(const void *data, size_t bytes, int restoring) {
    for (;;) {
        if (stop) {
            /* A signal can arrive while preparing a large redraw, even
             * before the first write. Readiness does not promise room
             * for an entire frame, or even a complete reset sequence. */
            if (!restoring) return -1;
            bytes = 1;
            struct pollfd out = {.fd = STDOUT_FILENO, .events = POLLOUT};
            if (poll(&out, 1, 0) <= 0 || !(out.revents & POLLOUT)) return -1;
        }
        ssize_t n = write(STDOUT_FILENO, data, bytes);
        if (n < 0 && errno == EINTR && !stop) continue;
        return n;
    }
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

/* The editor keeps the saved attributes with its terminal handle. */
_Static_assert(sizeof(struct termios) <= 128 && _Alignof(struct termios) <= 8,
               "tty/attributes storage");

void rk_tty_size(int fd, int *cols, int *rows) {
    struct winsize size;
    if (ioctl(fd, TIOCGWINSZ, &size) == 0) {
        *cols = size.ws_col;
        *rows = size.ws_row;
    }
}

/* A session owner can inherit a controlling terminal even when its
 * standard streams are redirected. Query only the geometry. */
void rk_owner_size(int *cols, int *rows) {
#ifdef __APPLE__
    /* An event-only descriptor supports the size ioctl without I/O access. */
    int access = O_EVTONLY;
#else
    int access = O_WRONLY;
#endif
    int fd = open("/dev/tty", access | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    rk_tty_size(fd < 0 ? STDOUT_FILENO : fd, cols, rows);
    if (fd >= 0) close(fd);
}

/* Waiting for pending output can block both startup and shutdown.
 * TCSANOW keeps queued keystrokes and does not require a reader. */
static int tty_mode(int fd, const struct termios *mode) {
    int rc;
    do rc = tcsetattr(fd, TCSANOW, mode); while (rc && errno == EINTR);
    return rc;
}

int rk_tty_enter(int fd, struct termios *saved) {
    int rc;
    do rc = tcgetattr(fd, saved); while (rc && errno == EINTR);
    if (rc) return rc;
    struct termios raw = *saved;
    cfmakeraw(&raw);
    return tty_mode(fd, &raw);
}

void rk_tty_leave(int fd, const struct termios *saved) {
    tty_mode(fd, saved);
}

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
