// Test subject for test_bench.py: a window with known timing and memory.
// Touches 64 MB, forks a child that shares it, maps a blank window at 300 ms,
// draws 32 colours at 800 ms, then idles. Build: cc known_app.c -lX11
#include <X11/Xlib.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "crash")) return 3;
    size_t n = 64 << 20;
    char *mem = malloc(n);
    memset(mem, 1, n);
    if (fork() == 0) for (;;) pause();
    Display *d = XOpenDisplay(NULL);
    if (!d) return 1;
    Window w = XCreateSimpleWindow(d, DefaultRootWindow(d), 0, 0, 1280, 800, 0, 0, 0xffffff);
    usleep(300000);
    XMapWindow(d, w);
    XFlush(d);
    usleep(500000);
    GC gc = XCreateGC(d, w, 0, NULL);
    for (int i = 0; i < 32; i++) {
        XSetForeground(d, gc, i * 0x070503);
        XFillRectangle(d, w, gc, 0, i * 25, 1280, 25);
    }
    XFlush(d);
    for (;;) pause();
}
