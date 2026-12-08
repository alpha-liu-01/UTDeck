#!/usr/bin/env python3
"""UTDeck: look at an X11 screen without X tools (the phone has libX11 but no xwininfo or xwd).

    xwin.py [DISPLAY]                 list top-level windows: id, mapped or not, size, position, title
    xwin.py [DISPLAY] --shot OUT.ppm  also save the whole screen as a PPM picture
    xwin.py [DISPLAY] --close         ask every mapped top-level window at least 1000x500 (Steam's main
                                      window, never a dialog) to close, as its close
                                      button would (WM_DELETE_WINDOW); Steam then hides it
    xwin.py [DISPLAY] --minimize      minimize the same windows as a window manager does (stage 8.8, Steam on
                                      the GPU screen, where Steam ignores the close request): WM_STATE
                                      Iconic and _NET_WM_STATE_HIDDEN, then unmap. Never a bare unmap: a
                                      window Steam maps again after one stays white
    xwin.py [DISPLAY] --restore       the reverse for every window minimized that way: WM_STATE Normal, no
                                      hidden state, map and raise, focus
    xwin.py [DISPLAY] --dpi N         Xft.dpi in the screen's resource database, as xrdb would (Chromium's
                                      zoom on the GPU screen: 96 per 1x)
    xwin.py [DISPLAY] --shown 1|0     show or hide the GPU screen's own window on Lomiri (the port's Xwayland,
                                      P18: the root window's _XWAYLAND_SHOWN, CARDINAL); the value after the
                                      change is printed (0 after a close from Lomiri)
    xwin.py [DISPLAY] --fit           move and resize every mapped top-level window to the screen
                                      (Steam opens its window at the phone's size, larger than :50)
    xwin.py [DISPLAY] --click X Y     a left mouse click at X,Y, through X11's test extension (XTest)
    xwin.py [DISPLAY] --key NAME ...  key presses through XTest, one after the other (X key names: Tab,
                                      Return, Escape, Left, Right, Up, Down, space); with no window
                                      manager the keyboard follows the pointer, so --click or --point
                                      first puts the pointer on the window meant (stage 4.8)
    xwin.py [DISPLAY] --point X Y     only move the pointer to X,Y
Options combine; the screenshot is taken last.

Used for hidden Steam's Xvfb screen (:50), where Steam's windows are drawn but nobody sees them.
Screenshots can show account data (Steam's interface): they are copied only into build/, which git
ignores.
"""
import ctypes
import ctypes.util
import sys

args = [a for a in sys.argv[1:]]
shot = None
close = "--close" in args
if close:
    args.remove("--close")
minimize = "--minimize" in args
if minimize:
    args.remove("--minimize")
restore = "--restore" in args
if restore:
    args.remove("--restore")
dpi = None
if "--dpi" in args:
    i = args.index("--dpi")
    dpi = int(args[i + 1])
    del args[i:i + 2]
shown = None
if "--shown" in args:
    i = args.index("--shown")
    shown = int(args[i + 1])
    del args[i:i + 2]
fit = "--fit" in args
if fit:
    args.remove("--fit")
click = None
if "--click" in args:
    i = args.index("--click")
    click = (int(args[i + 1]), int(args[i + 2]))
    del args[i:i + 3]
point = None
if "--point" in args:
    i = args.index("--point")
    point = (int(args[i + 1]), int(args[i + 2]))
    del args[i:i + 3]
keys = []
while "--key" in args:
    i = args.index("--key")
    keys.append(args[i + 1])
    del args[i:i + 2]
if "--shot" in args:
    i = args.index("--shot")
    shot = args[i + 1]
    del args[i:i + 2]
display_name = (args[0] if args else ":50").encode()

X = ctypes.CDLL("libX11.so.6")
X.XOpenDisplay.restype = ctypes.c_void_p
X.XOpenDisplay.argtypes = [ctypes.c_char_p]
X.XDefaultRootWindow.restype = ctypes.c_ulong
X.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
X.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                         ctypes.POINTER(ctypes.c_uint)]
X.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
X.XGetImage.restype = ctypes.c_void_p
X.XGetImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                        ctypes.c_uint, ctypes.c_ulong, ctypes.c_int]
X.XGetPixel.restype = ctypes.c_ulong
X.XGetPixel.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]


class Attrs(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int), ("depth", ctypes.c_int), ("visual", ctypes.c_void_p),
                ("root", ctypes.c_ulong), ("class_", ctypes.c_int), ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int),
                ("backing_planes", ctypes.c_ulong), ("backing_pixel", ctypes.c_ulong),
                ("save_under", ctypes.c_int), ("colormap", ctypes.c_ulong),
                ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int),
                ("all_event_masks", ctypes.c_long), ("your_event_mask", ctypes.c_long),
                ("do_not_propagate_mask", ctypes.c_long), ("override_redirect", ctypes.c_int),
                ("screen", ctypes.c_void_p)]


X.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Attrs)]
X.XInternAtom.restype = ctypes.c_ulong
X.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]


class ClientMessage(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("serial", ctypes.c_ulong), ("send_event", ctypes.c_int),
                ("display", ctypes.c_void_p), ("window", ctypes.c_ulong), ("message_type", ctypes.c_ulong),
                ("format", ctypes.c_int), ("l", ctypes.c_long * 5)]


class XEvent(ctypes.Union):
    _fields_ = [("xclient", ClientMessage), ("pad", ctypes.c_long * 24)]


X.XSendEvent.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.POINTER(XEvent)]
X.XFlush.argtypes = [ctypes.c_void_p]


def close_window(d, w):
    ev = XEvent()
    ev.xclient.type = 33  # ClientMessage
    ev.xclient.window = w
    ev.xclient.message_type = X.XInternAtom(d, b"WM_PROTOCOLS", 0)
    ev.xclient.format = 32
    ev.xclient.l[0] = X.XInternAtom(d, b"WM_DELETE_WINDOW", 0)
    ev.xclient.l[1] = 0  # CurrentTime
    X.XSendEvent(d, w, 0, 0, ctypes.byref(ev))

X.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int,
                              ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
X.XGetWindowProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
                                 ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                 ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
                                 ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]
X.XFree.argtypes = [ctypes.c_void_p]
X.XUnmapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XMapRaised.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
X.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]


def wm_state(d, w):
    """The window's WM_STATE (1 Normal, 3 Iconic), or None."""
    atom = X.XInternAtom(d, b"WM_STATE", 0)
    t, f, n, left, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
    if X.XGetWindowProperty(d, w, atom, 0, 2, 0, atom, ctypes.byref(t), ctypes.byref(f), ctypes.byref(n),
                            ctypes.byref(left), ctypes.byref(data)) != 0 or not data.value:
        return None
    v = ctypes.cast(data, ctypes.POINTER(ctypes.c_long))[0] if n.value else None
    X.XFree(data)
    return v


def set_wm_state(d, w, iconic):
    """What a window manager does on minimize (iconic) or restore, before it unmaps or maps the window."""
    ws = (ctypes.c_long * 2)(3 if iconic else 1, 0)
    X.XChangeProperty(d, w, X.XInternAtom(d, b"WM_STATE", 0), X.XInternAtom(d, b"WM_STATE", 0), 32, 0, ws, 2)
    hidden = (ctypes.c_long * 1)(X.XInternAtom(d, b"_NET_WM_STATE_HIDDEN", 0))
    X.XChangeProperty(d, w, X.XInternAtom(d, b"_NET_WM_STATE", 0), 4, 32, 0, hidden, 1 if iconic else 0)  # 4: ATOM


d = X.XOpenDisplay(display_name)
if not d:
    sys.exit(f"cannot open display {display_name.decode()}")
root = X.XDefaultRootWindow(d)
# Steam's main window (and Big Picture), as against its dialogs: at least 1000x500 on Xvfb (1x); on the GPU
# screen (stage 8.8, it has _XWAYLAND_SHOWN), where Steam draws at 2x and an Install dialog is 1080x960, at least
# 90 % of the screen's width and 70 % of its height (the app's SteamMainWindowSize).
main_w, main_h = 1000, 500
_t, _f, _n, _l, _data = (ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p())
_shown_atom = X.XInternAtom(d, b"_XWAYLAND_SHOWN", 1)   # 0 when no client ever named it: no property then
if _shown_atom and X.XGetWindowProperty(d, root, _shown_atom, 0, 1, 0, 0, ctypes.byref(_t), ctypes.byref(_f),
                                        ctypes.byref(_n), ctypes.byref(_l), ctypes.byref(_data)) == 0 and _data.value:
    X.XFree(_data)
    _ra = Attrs()
    X.XGetWindowAttributes(d, root, ctypes.byref(_ra))
    main_w, main_h = _ra.width * 9 // 10, _ra.height * 7 // 10
if dpi:
    rdb = ("Xft.dpi:\t%d\n" % dpi).encode()
    X.XChangeProperty(d, root, X.XInternAtom(d, b"RESOURCE_MANAGER", 0), X.XInternAtom(d, b"STRING", 0), 8, 0,
                      rdb, len(rdb))
    X.XFlush(d)
    print(f"Xft.dpi {dpi}")
if shown is not None:
    atom = X.XInternAtom(d, b"_XWAYLAND_SHOWN", 0)
    value = (ctypes.c_long * 1)(1 if shown else 0)
    X.XChangeProperty(d, root, atom, 6, 32, 0, value, 1)  # 6: CARDINAL, 0: PropModeReplace
    X.XSync(d, 0)
    t, f, n, left, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
    X.XGetWindowProperty(d, root, atom, 0, 1, 0, 6, ctypes.byref(t), ctypes.byref(f), ctypes.byref(n),
                         ctypes.byref(left), ctypes.byref(data))
    now = ctypes.cast(data, ctypes.POINTER(ctypes.c_long))[0] if data.value and n.value else None
    if data.value:
        X.XFree(data)
    print(f"_XWAYLAND_SHOWN {now}")
r, p, children, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
X.XQueryTree(d, root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(children), ctypes.byref(n))
state = {0: "unmapped", 1: "unviewable", 2: "MAPPED"}
for i in range(n.value):
    w = children[i]
    a = Attrs()
    X.XGetWindowAttributes(d, w, ctypes.byref(a))
    name = ctypes.c_char_p()
    X.XFetchName(d, w, ctypes.byref(name))
    title = name.value.decode(errors="replace") if name.value else ""
    print(f"{w:#010x} {state.get(a.map_state, a.map_state):10} {a.width}x{a.height}+{a.x}+{a.y} {title!r}")
    # Only Steam's main window (as large as the screen or more), never a dialog: closing a dialog
    # dismisses it without an answer and the launch waits on with nothing shown (stage 4.3, Ys IX's
    # "Controller using Steam Input" notice on the Nothing Phone, closed by steam-service.sh play).
    if close and a.map_state == 2 and a.width >= main_w and a.height >= main_h:
        close_window(d, w)
        print(f"  close requested for {w:#010x}")
    if minimize and a.map_state == 2 and a.width >= main_w and a.height >= main_h:
        set_wm_state(d, w, True)
        X.XUnmapWindow(d, w)
        print(f"  minimized {w:#010x}")
    if restore and a.map_state == 0 and wm_state(d, w) == 3:
        set_wm_state(d, w, False)
        X.XMapRaised(d, w)
        X.XSync(d, 0)
        X.XSetInputFocus(d, w, 1, 0)  # 1: RevertToPointerRoot
        print(f"  restored {w:#010x}")
if close or minimize or restore:
    X.XSync(d, 0)

if fit:
    import time
    a = Attrs()
    X.XGetWindowAttributes(d, root, ctypes.byref(a))
    X.XMoveResizeWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
    for i in range(n.value):
        w = children[i]
        b = Attrs()
        X.XGetWindowAttributes(d, w, ctypes.byref(b))
        if b.map_state == 2:
            X.XMoveResizeWindow(d, w, 0, 0, a.width, a.height)
            print(f"  {w:#010x} resized to {a.width}x{a.height}")
    X.XFlush(d)
    time.sleep(3)  # let the program draw at its new size

if click:
    import time
    Xtst = ctypes.CDLL("libXtst.so.6")
    Xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    Xtst.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    Xtst.XTestFakeMotionEvent(d, -1, click[0], click[1], 0)
    X.XFlush(d)
    time.sleep(0.2)
    Xtst.XTestFakeButtonEvent(d, 1, 1, 0)
    X.XFlush(d)
    time.sleep(0.1)
    Xtst.XTestFakeButtonEvent(d, 1, 0, 0)
    X.XFlush(d)
    print(f"  clicked at {click[0]},{click[1]}")
    time.sleep(2)

if point or keys:
    import time
    Xtst = ctypes.CDLL("libXtst.so.6")
    Xtst.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    Xtst.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
    X.XStringToKeysym.argtypes = [ctypes.c_char_p]
    X.XStringToKeysym.restype = ctypes.c_ulong
    X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    X.XKeysymToKeycode.restype = ctypes.c_ubyte
    if point:
        Xtst.XTestFakeMotionEvent(d, -1, point[0], point[1], 0)
        X.XFlush(d)
        time.sleep(0.2)
    for name in keys:
        code = X.XKeysymToKeycode(d, X.XStringToKeysym(name.encode()))
        if not code:
            print(f"  no key {name}")
            continue
        Xtst.XTestFakeKeyEvent(d, code, 1, 0)
        X.XFlush(d)
        time.sleep(0.05)
        Xtst.XTestFakeKeyEvent(d, code, 0, 0)
        X.XFlush(d)
        print(f"  key {name}")
        time.sleep(0.4)
    time.sleep(1)

if shot:
    a = Attrs()
    X.XGetWindowAttributes(d, root, ctypes.byref(a))
    img = X.XGetImage(d, root, 0, 0, a.width, a.height, 0xFFFFFFFF, 2)  # ZPixmap
    with open(shot, "wb") as f:
        f.write(f"P6 {a.width} {a.height} 255\n".encode())
        row = bytearray(a.width * 3)
        for y in range(a.height):
            for x in range(a.width):
                v = X.XGetPixel(img, x, y)
                row[3 * x:3 * x + 3] = bytes(((v >> 16) & 255, (v >> 8) & 255, v & 255))
            f.write(row)
    print(f"screen saved: {shot} ({a.width}x{a.height})")
