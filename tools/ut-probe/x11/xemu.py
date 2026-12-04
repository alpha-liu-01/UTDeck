#!/usr/bin/env python3
"""UTDeck stage 7.5 (L12): read only, which X11 windows use an emulated (smaller) RandR mode. For each mapped
top-level window of the X screen: its id, size and position, its title, _NET_WM_STATE, and
_XWAYLAND_RANDR_EMU_MONITOR_RECTS, which Xwayland puts on a client's top-level windows while that client uses an
emulated mode (x, y, width, height per output: the mode the game set). Through libX11 (the phone has no X tools).

    DISPLAY=:0 python3 xemu.py
"""
import ctypes
import ctypes.util
import os
import sys

x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XDefaultRootWindow.restype = ctypes.c_ulong
x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x11.XInternAtom.restype = ctypes.c_ulong
x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x11.XGetAtomName.restype = ctypes.c_void_p
x11.XGetAtomName.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x11.XFree.argtypes = [ctypes.c_void_p]
x11.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                           ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)),
                           ctypes.POINTER(ctypes.c_uint)]
x11.XGetWindowProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long, ctypes.c_long,
                                   ctypes.c_int, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                   ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_ulong),
                                   ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p)]


class XWindowAttributes(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int), ("depth", ctypes.c_int), ("visual", ctypes.c_void_p),
                ("root", ctypes.c_ulong), ("c_class", ctypes.c_int), ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int), ("colormap", ctypes.c_ulong),
                ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int), ("all_event_masks", ctypes.c_long),
                ("your_event_mask", ctypes.c_long), ("do_not_propagate_mask", ctypes.c_long),
                ("override_redirect", ctypes.c_int), ("screen", ctypes.c_void_p)]


x11.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(XWindowAttributes)]


def prop(dpy, win, name, kind):
    """A property's values: "longs" (CARDINAL/ATOM, 32-bit items as longs) or "text"."""
    atom = x11.XInternAtom(dpy, name.encode(), 1)
    if not atom:
        return None
    rtype, fmt, n, after, data = ctypes.c_ulong(), ctypes.c_int(), ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p()
    if x11.XGetWindowProperty(dpy, win, atom, 0, 1024, 0, 0, ctypes.byref(rtype), ctypes.byref(fmt), ctypes.byref(n),
                              ctypes.byref(after), ctypes.byref(data)) != 0 or not data.value:
        return None
    try:
        if kind == "text":
            return ctypes.string_at(data.value, n.value).decode(errors="replace")
        if fmt.value == 32:
            return list(ctypes.cast(data.value, ctypes.POINTER(ctypes.c_long))[:n.value])
        return None
    finally:
        x11.XFree(data.value)


def atom_name(dpy, atom):
    p = x11.XGetAtomName(dpy, atom)
    if not p:
        return str(atom)
    try:
        return ctypes.string_at(p).decode()
    finally:
        x11.XFree(p)


def main():
    dpy = x11.XOpenDisplay((os.environ.get("DISPLAY") or ":0").encode())
    if not dpy:
        print("cannot open the display", file=sys.stderr)
        return 1
    root = x11.XDefaultRootWindow(dpy)
    rattr = XWindowAttributes()
    x11.XGetWindowAttributes(dpy, root, ctypes.byref(rattr))
    print("screen %dx%d" % (rattr.width, rattr.height))
    r, p, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
    x11.XQueryTree(dpy, root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n))
    for i in range(n.value):
        w = kids[i]
        a = XWindowAttributes()
        if not x11.XGetWindowAttributes(dpy, w, ctypes.byref(a)) or a.map_state != 2:   # IsViewable
            continue
        title = prop(dpy, w, "_NET_WM_NAME", "text") or prop(dpy, w, "WM_NAME", "text") or ""
        state = prop(dpy, w, "_NET_WM_STATE", "longs") or []
        emu = prop(dpy, w, "_XWAYLAND_RANDR_EMU_MONITOR_RECTS", "longs")
        print("0x%x %dx%d+%d+%d depth %d%s %r state %s emu %s" % (
            w, a.width, a.height, a.x, a.y, a.depth, " override-redirect" if a.override_redirect else "",
            title[:40], [atom_name(dpy, s).replace("_NET_WM_STATE_", "") for s in state], emu))
    if kids:
        x11.XFree(kids)
    return 0


if __name__ == "__main__":
    sys.exit(main())
