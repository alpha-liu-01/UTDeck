#!/usr/bin/env python3
"""UTDeck stage 6.1: tell hidden Steam which game is in front, so Steam Input serves that game.

    utdeck-steamfocus.py APPID PID DISPLAY [LOG]

Steam sends a controller's input to the game it believes is in front, and only on that game's
layout; for every other window it uses its desktop layout (mouse and keyboard emulation). On a
Linux desktop it learns which game is in front from the focused X11 window. Hidden Steam runs on its
own Xvfb display (DISPLAY, ":50"), while the game's window is on Lomiri (Wine's Wayland driver), so
Steam never saw a game come to the front: its controller log said "Queueing activation for
controller: 0 app: 413080" (its desktop layout) for the whole game. Games built on Steam Input's API
(Tales of Arise: its controls are Steam Input action sets, XInput only its fallback) were told "a
PS4 controller is connected" and then got no input at all; Steam's virtual controller for the other
games stayed silent (stage 4.4, the Nothing Phone (1)).

So, until PID (game-run.sh) ends, on Steam's display: a 1x1 window, focused, whose _NET_WM_PID is
PID and whose STEAM_GAME is APPID (the tag Steam's overlay puts on a game's windows). Steam takes a
window as a game's when its pid belongs to that game's processes, measured on the OnePlus Ace 5:
game-run.sh, Proton's steam.exe and the game's .exe all made Steam activate the controller for the
game ("app: 740130"), pid 1 did not, and closing the window brought the desktop layout back at once.
Every 2 s the focus is taken back if one of Steam's own windows took it. game-run.sh stops this
helper with SIGTERM once the game's processes are gone; its X connection closes, the window goes
and Steam returns to its desktop layout. Logged to LOG.
"""
import ctypes
import os
import signal
import sys
import time

APPID, OWNER, DISPLAY = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
LOG = sys.argv[4] if len(sys.argv) > 4 else None
STEP = 2.0


def log(msg):
    line = f"steam focus: {time.strftime('%H:%M:%S')} {msg}"
    if LOG:
        with open(LOG, "a") as f:
            print(line, file=f)
    else:
        print(line, flush=True)


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


x = ctypes.CDLL("libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XCreateSimpleWindow.restype = ctypes.c_ulong
x.XCreateSimpleWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                                  ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong]
x.XInternAtom.restype = ctypes.c_ulong
x.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
x.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int,
                              ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
x.XStoreName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p]
x.XMapRaised.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
x.XGetInputFocus.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int)]
x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
# Xlib's default error handler ends the program (a focus request for a window not yet viewable, for
# example): errors are ignored instead, the next round tries again.
ERROR_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
ignore_errors = ERROR_HANDLER(lambda display, event: 0)
x.XSetErrorHandler(ignore_errors)

d = x.XOpenDisplay(DISPLAY.encode())
if not d:
    log(f"Steam's display {DISPLAY} cannot be opened, Steam Input keeps its desktop layout")
    sys.exit(0)
root = x.XDefaultRootWindow(d)
CARDINAL, WINDOW, REPLACE, REVERT_TO_POINTER_ROOT = 6, 33, 0, 1


def prop(win, name, value, typ=CARDINAL):
    v = (ctypes.c_ulong * 1)(value)      # format 32 properties are passed as longs
    x.XChangeProperty(d, win, x.XInternAtom(d, name, 0), typ, 32, REPLACE, v, 1)


def focus(win):
    x.XSetInputFocus(d, win, REVERT_TO_POINTER_ROOT, 0)
    prop(root, b"_NET_ACTIVE_WINDOW", win, WINDOW)
    x.XSync(d, 0)


win = x.XCreateSimpleWindow(d, root, 0, 0, 1, 1, 0, 0, 0)
x.XStoreName(d, win, b"UTDeck game in front")
prop(win, b"STEAM_GAME", APPID)
prop(win, b"_NET_WM_PID", OWNER)
x.XMapRaised(d, win)
x.XSync(d, 0)
time.sleep(0.2)                          # mapped (no window manager on Xvfb), so it can take the focus
focus(win)
log(f"Steam told that app {APPID} is in front (window on {DISPLAY} for pid {OWNER})")

running = True


def stop(signum, frame):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
retaken = 0
while running and alive(OWNER):
    time.sleep(STEP)
    current, revert = ctypes.c_ulong(0), ctypes.c_int(0)
    x.XGetInputFocus(d, ctypes.byref(current), ctypes.byref(revert))
    if current.value != win:
        focus(win)
        retaken += 1
log(f"the game ended, Steam back to its desktop layout (focus taken back {retaken} times)")
