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

UTDeck's in-game menu (stage 8; L16 for Linux games, 2026-12-06): while it holds the input ("$UTDECK_MENU_FILE.hold"
exists: the menu, the touch edit mode or the on-screen keyboard), the game's window is destroyed and the focus goes
to a second 1x1 window, which names no game and pid 1, so Steam stops sending the controller to the game: a game
that reads it only through Steam Input (Desk Job) otherwise got the presses made in the menu, which UTDeck's hold
does not reach (Steam reads the pad's raw hidraw node). Moving the focus alone was not enough: Steam went to its
desktop layout only 5 s later (its controller log, 2026-12-06), while a window that goes is acted on at once (as
measured above). A new game window takes the focus when the hold goes. The hold is looked at every 0.1 s, the
focus checked every 2 s (and every 0.1 s for 2 s after a change, while a new window becomes viewable).
"""
import ctypes
import os
import signal
import sys
import time

APPID, OWNER, DISPLAY = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
LOG = sys.argv[4] if len(sys.argv) > 4 else None
STEP = 2.0
LOOK = 0.1
HOLD = os.environ.get("UTDECK_MENU_FILE", "") + ".hold" if os.environ.get("UTDECK_MENU_FILE") else None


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
x.XDestroyWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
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


def game_window():
    w = x.XCreateSimpleWindow(d, root, 0, 0, 1, 1, 0, 0, 0)
    x.XStoreName(d, w, b"UTDeck game in front")
    prop(w, b"STEAM_GAME", APPID)
    prop(w, b"_NET_WM_PID", OWNER)
    x.XMapRaised(d, w)
    x.XSync(d, 0)
    return w


win = game_window()
time.sleep(0.2)                          # mapped (no window manager on Xvfb), so it can take the focus
focus(win)
log(f"Steam told that app {APPID} is in front (window on {DISPLAY} for pid {OWNER})")
# the window that has the focus while UTDeck's menu holds the input: no game's (Steam measured pid 1 as no game's)
menu_win = x.XCreateSimpleWindow(d, root, 0, 0, 1, 1, 0, 0, 0)
x.XStoreName(d, menu_win, b"UTDeck menu")
prop(menu_win, b"_NET_WM_PID", 1)
x.XMapRaised(d, menu_win)
x.XSync(d, 0)

running = True


def stop(signum, frame):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
retaken = held = 0
target = win
next_check = time.monotonic() + STEP
settle_until = 0.0
while running and alive(OWNER):
    time.sleep(LOOK)
    holding = bool(HOLD and os.path.exists(HOLD))
    if holding and target != menu_win:
        target = menu_win
        x.XDestroyWindow(d, win)         # Steam acts on a game window that goes at once
        win = None
        focus(target)
        held += 1
        log("UTDeck's menu holds the input: the game's window on Steam's display gone (no controller input for it)")
    elif not holding and target == menu_win:
        win = game_window()
        target = win
        settle_until = time.monotonic() + 2.0
        log("the menu let the input go: a new game window, the game in front for Steam again")
    if time.monotonic() >= next_check or time.monotonic() < settle_until:
        next_check = time.monotonic() + STEP
        current, revert = ctypes.c_ulong(0), ctypes.c_int(0)
        x.XGetInputFocus(d, ctypes.byref(current), ctypes.byref(revert))
        if current.value != target:
            focus(target)
            retaken += 1
log(f"the game ended, Steam back to its desktop layout (focus taken back {retaken} times, off for the menu {held} times)")
