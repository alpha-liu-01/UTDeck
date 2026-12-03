/* UTDeck stage 7.5: X11 touch, mouse and keyboard test. Shows what a Linux game receives through X11
 * (Xwayland) from the touchscreen, a mouse and a keyboard, and writes every event to standard output:
 *   - XInput 2.2 touch events (begin, update, end: id, position), as SDL2 selects them;
 *   - XInput 2 pointer events (buttons, motion; "emulated" when X made them from a touch);
 *   - keys (XInput 2 key press and release, with the key's name);
 *   - the window's size and position each time it changes, and the input devices X offers.
 * A borderless window of the X screen's size that asks for fullscreen right after it is mapped, as
 * SDL2 games do. Nine targets (the corners, the middle of each edge, the centre) turn green when a
 * touch or a click lands in them; each touch leaves a dot where X says the finger is, so a dot that is
 * not under the finger shows a wrong touch mapping.
 *
 *   inputtest-x11 [SECONDS] [pointer]
 *
 * SECONDS: how long it runs (default 120). "pointer": no touch events selected, so X turns the first
 * finger into pointer events instead (what a program that ignores touch gets). Quit earlier with
 * Escape, or by holding the red square in the top middle for one second.
 * Built by build.sh (ARM64, for the phone's own X libraries). Read only: it changes nothing. */
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/XKBlib.h>
#include <X11/keysym.h>
#include <X11/extensions/XInput2.h>
#include <math.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <unistd.h>

#define TARGETS 9
#define DOTS 256

static Display *dpy;
static Window win;
static GC gc;
static int width, height;
static int hit[TARGETS];
static struct { int x, y, id; unsigned long color; } dots[DOTS];
static int ndots;
static double t0;
static XFontStruct *font;

static double now(void)
{
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return tv.tv_sec + tv.tv_usec / 1e6;
}

static void target_rect(int i, int *x, int *y, int *s)
{
    *s = (width < height ? width : height) / 8;
    int col = i % 3, row = i / 3;
    *x = col == 0 ? 0 : col == 1 ? (width - *s) / 2 : width - *s;
    *y = row == 0 ? 0 : row == 1 ? (height - *s) / 2 : height - *s;
}

static void quit_rect(int *x, int *y, int *s)
{
    *s = (width < height ? width : height) / 8;
    *x = width / 2 - *s / 2 + *s * 2;
    *y = 0;
}

static void draw(void)
{
    XSetForeground(dpy, gc, 0x101018);
    XFillRectangle(dpy, win, gc, 0, 0, width, height);
    for (int i = 0; i < TARGETS; i++) {
        int x, y, s;
        target_rect(i, &x, &y, &s);
        XSetForeground(dpy, gc, hit[i] ? 0x20c040 : 0x404060);
        XFillRectangle(dpy, win, gc, x, y, s, s);
    }
    int qx, qy, qs;
    quit_rect(&qx, &qy, &qs);
    XSetForeground(dpy, gc, 0xc02020);
    XFillRectangle(dpy, win, gc, qx, qy, qs, qs);
    for (int i = 0; i < ndots; i++) {
        XSetForeground(dpy, gc, dots[i].color);
        XFillArc(dpy, win, gc, dots[i].x - 18, dots[i].y - 18, 36, 36, 0, 360 * 64);
    }
    if (font) {
        char line[160];
        snprintf(line, sizeof line, "window %dx%d  -  touch or click the squares; dots show where X puts each touch",
                 width, height);
        XSetForeground(dpy, gc, 0xe0e0e0);
        XDrawString(dpy, win, gc, width / 2 - XTextWidth(font, line, strlen(line)) / 2, height / 2 + height / 6,
                    line, strlen(line));
    }
    XFlush(dpy);
}

static void land(double fx, double fy, int id, unsigned long color)
{
    int x = (int)lround(fx), y = (int)lround(fy);
    for (int i = 0; i < TARGETS; i++) {
        int tx, ty, s;
        target_rect(i, &tx, &ty, &s);
        if (x >= tx && x < tx + s && y >= ty && y < ty + s && !hit[i]) {
            hit[i] = 1;
            printf("%8.3f target %d hit (%s %s)\n", now() - t0, i, i / 3 == 0 ? "top" : i / 3 == 1 ? "middle" : "bottom",
                   i % 3 == 0 ? "left" : i % 3 == 1 ? "centre" : "right");
        }
    }
    if (ndots == DOTS)
        memmove(dots, dots + 1, sizeof dots[0] * --ndots);
    dots[ndots].x = x;
    dots[ndots].y = y;
    dots[ndots].id = id;
    dots[ndots].color = color;
    ndots++;
}

static int in_quit(double fx, double fy)
{
    int x, y, s;
    quit_rect(&x, &y, &s);
    return fx >= x && fx < x + s && fy >= y && fy < y + s;
}

static void list_devices(void)
{
    int n;
    XIDeviceInfo *info = XIQueryDevice(dpy, XIAllDevices, &n);
    for (int i = 0; i < n; i++) {
        const char *use = info[i].use == XIMasterPointer ? "master pointer" : info[i].use == XIMasterKeyboard ? "master keyboard"
                        : info[i].use == XISlavePointer ? "pointer" : info[i].use == XISlaveKeyboard ? "keyboard" : "floating";
        printf("device %d \"%s\" (%s)", info[i].deviceid, info[i].name, use);
        for (int c = 0; c < info[i].num_classes; c++) {
            XIAnyClassInfo *any = info[i].classes[c];
            if (any->type == XITouchClass) {
                XITouchClassInfo *t = (XITouchClassInfo *)any;
                printf(" touch(%s, up to %d)", t->mode == XIDirectTouch ? "direct" : "dependent", t->num_touches);
            } else if (any->type == XIValuatorClass) {
                XIValuatorClassInfo *v = (XIValuatorClassInfo *)any;
                printf(" axis%d[%g..%g]", v->number, v->min, v->max);
            }
        }
        printf("\n");
    }
    XIFreeDeviceInfo(info);
}

static void ask_fullscreen(void)
{
    XEvent e;
    memset(&e, 0, sizeof e);
    e.xclient.type = ClientMessage;
    e.xclient.window = win;
    e.xclient.message_type = XInternAtom(dpy, "_NET_WM_STATE", False);
    e.xclient.format = 32;
    e.xclient.data.l[0] = 1; /* add */
    e.xclient.data.l[1] = XInternAtom(dpy, "_NET_WM_STATE_FULLSCREEN", False);
    e.xclient.data.l[3] = 1; /* from an application */
    XSendEvent(dpy, DefaultRootWindow(dpy), False, SubstructureRedirectMask | SubstructureNotifyMask, &e);
    XFlush(dpy);
}

int main(int argc, char **argv)
{
    double seconds = argc > 1 ? atof(argv[1]) : 120;
    int pointer_only = argc > 2 && strcmp(argv[2], "pointer") == 0;
    setvbuf(stdout, NULL, _IOLBF, 0);
    dpy = XOpenDisplay(NULL);
    if (!dpy) {
        fprintf(stderr, "cannot open the X display (DISPLAY=%s)\n", getenv("DISPLAY") ? getenv("DISPLAY") : "");
        return 1;
    }
    int xi_opcode, ev, err, major = 2, minor = 2;
    if (!XQueryExtension(dpy, "XInputExtension", &xi_opcode, &ev, &err) || XIQueryVersion(dpy, &major, &minor) != Success) {
        fprintf(stderr, "no XInput 2.2 on this X server\n");
        return 1;
    }
    t0 = now();
    int scr = DefaultScreen(dpy);
    width = DisplayWidth(dpy, scr);
    height = DisplayHeight(dpy, scr);
    printf("X screen %dx%d, XInput %d.%d, %s\n", width, height, major, minor,
           pointer_only ? "pointer mode (no touch events selected)" : "touch events selected");
    list_devices();

    XSetWindowAttributes a;
    a.background_pixel = 0x101018;
    a.event_mask = ExposureMask | StructureNotifyMask | FocusChangeMask;
    win = XCreateWindow(dpy, DefaultRootWindow(dpy), 0, 0, width, height, 0, CopyFromParent, InputOutput,
                        CopyFromParent, CWBackPixel | CWEventMask, &a);
    XStoreName(dpy, win, "UTDeck X11 input test");
    long motif[5] = {2, 0, 0, 0, 0}; /* decorations: none */
    Atom motif_atom = XInternAtom(dpy, "_MOTIF_WM_HINTS", False);
    XChangeProperty(dpy, win, motif_atom, motif_atom, 32, PropModeReplace, (unsigned char *)motif, 5);
    Atom wm_delete = XInternAtom(dpy, "WM_DELETE_WINDOW", False);
    XSetWMProtocols(dpy, win, &wm_delete, 1);
    long pid = getpid();
    XChangeProperty(dpy, win, XInternAtom(dpy, "_NET_WM_PID", False), XA_CARDINAL, 32, PropModeReplace,
                    (unsigned char *)&pid, 1);

    unsigned char bits[XIMaskLen(XI_LASTEVENT)] = {0};
    XISetMask(bits, XI_ButtonPress);
    XISetMask(bits, XI_ButtonRelease);
    XISetMask(bits, XI_Motion);
    XISetMask(bits, XI_KeyPress);
    XISetMask(bits, XI_KeyRelease);
    if (!pointer_only) {
        XISetMask(bits, XI_TouchBegin);
        XISetMask(bits, XI_TouchUpdate);
        XISetMask(bits, XI_TouchEnd);
    }
    XIEventMask mask = {XIAllMasterDevices, sizeof bits, bits};
    XISelectEvents(dpy, win, &mask, 1);

    gc = XCreateGC(dpy, win, 0, NULL);
    font = XLoadQueryFont(dpy, "fixed");
    if (font)
        XSetFont(dpy, gc, font->fid);
    printf("text: %s\n", font ? "the X server's \"fixed\" font" : "none (no font on this X server; the squares and dots only)");
    XMapWindow(dpy, win);
    XFlush(dpy);

    double quit_since = 0;
    int running = 1;
    while (running && now() - t0 < seconds) {
        if (!XPending(dpy)) {
            struct pollfd p = {ConnectionNumber(dpy), POLLIN, 0};
            poll(&p, 1, 200);
            if (quit_since > 0 && now() - quit_since >= 1.0)
                running = 0;
            continue;
        }
        XEvent e;
        XNextEvent(dpy, &e);
        double t = now() - t0;
        if (e.type == MapNotify) {
            printf("%8.3f mapped; asking for fullscreen (as SDL2 does)\n", t);
            ask_fullscreen();
        } else if (e.type == ConfigureNotify) {
            width = e.xconfigure.width;
            height = e.xconfigure.height;
            printf("%8.3f window %dx%d at %d,%d\n", t, width, height, e.xconfigure.x, e.xconfigure.y);
            draw();
        } else if (e.type == Expose && e.xexpose.count == 0) {
            draw();
        } else if (e.type == FocusIn || e.type == FocusOut) {
            printf("%8.3f focus %s\n", t, e.type == FocusIn ? "in" : "out");
        } else if (e.type == ClientMessage && (Atom)e.xclient.data.l[0] == wm_delete) {
            printf("%8.3f closed by the window manager\n", t);
            running = 0;
        } else if (e.type == GenericEvent && e.xcookie.extension == xi_opcode && XGetEventData(dpy, &e.xcookie)) {
            XIDeviceEvent *d = e.xcookie.data;
            switch (e.xcookie.evtype) {
            case XI_TouchBegin:
            case XI_TouchUpdate:
            case XI_TouchEnd: {
                const char *what = e.xcookie.evtype == XI_TouchBegin ? "begin" : e.xcookie.evtype == XI_TouchUpdate ? "update" : "end";
                static int updates;
                if (e.xcookie.evtype == XI_TouchBegin)
                    updates = 0;
                else if (e.xcookie.evtype == XI_TouchUpdate)
                    updates++;
                if (e.xcookie.evtype == XI_TouchEnd)
                    printf("%8.3f touch %s id %d at %.1f,%.1f after %d updates\n", t, what, d->detail, d->event_x, d->event_y,
                           updates);
                else if (e.xcookie.evtype == XI_TouchBegin)
                    printf("%8.3f touch %s id %d at %.1f,%.1f (root %.1f,%.1f) device %d source %d\n", t, what, d->detail,
                           d->event_x, d->event_y, d->root_x, d->root_y, d->deviceid, d->sourceid);
                static const unsigned long colors[] = {0xf0c020, 0x20a0f0, 0xf060c0, 0x80f080, 0xf08040};
                land(d->event_x, d->event_y, d->detail, colors[d->detail % 5]);
                if (e.xcookie.evtype == XI_TouchEnd)
                    quit_since = 0;
                else if (in_quit(d->event_x, d->event_y)) {
                    if (quit_since == 0)
                        quit_since = now();
                } else
                    quit_since = 0;
                draw();
                break;
            }
            case XI_ButtonPress:
            case XI_ButtonRelease:
                printf("%8.3f button %d %s at %.1f,%.1f%s device %d source %d\n", t, d->detail,
                       e.xcookie.evtype == XI_ButtonPress ? "down" : "up", d->event_x, d->event_y,
                       (d->flags & XIPointerEmulated) ? " (emulated from a touch)" : "", d->deviceid, d->sourceid);
                if (e.xcookie.evtype == XI_ButtonPress) {
                    land(d->event_x, d->event_y, -1, 0xffffff);
                    quit_since = in_quit(d->event_x, d->event_y) ? now() : 0;
                } else
                    quit_since = 0;
                draw();
                break;
            case XI_Motion: {
                static double last;
                if (t - last > 0.25) {
                    printf("%8.3f motion at %.1f,%.1f%s\n", t, d->event_x, d->event_y,
                           (d->flags & XIPointerEmulated) ? " (emulated from a touch)" : "");
                    last = t;
                }
                break;
            }
            case XI_KeyPress:
            case XI_KeyRelease: {
                KeySym sym = XkbKeycodeToKeysym(dpy, d->detail, 0, 0);
                const char *name = XKeysymToString(sym);
                printf("%8.3f key %s %s (keycode %d)\n", t, name ? name : "?", e.xcookie.evtype == XI_KeyPress ? "down" : "up", d->detail);
                if (sym == XK_Escape && e.xcookie.evtype == XI_KeyPress)
                    running = 0;
                break;
            }
            }
            XFreeEventData(dpy, &e.xcookie);
        }
    }
    int hits = 0;
    for (int i = 0; i < TARGETS; i++)
        hits += hit[i];
    printf("%8.3f done: %d of %d targets hit\n", now() - t0, hits, TARGETS);
    XCloseDisplay(dpy);
    return 0;
}
