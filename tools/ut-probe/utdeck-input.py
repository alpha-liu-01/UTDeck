#!/usr/bin/env python3
"""UTDeck stages 8.1 and 8.2: the input helper. It makes UTDeck's virtual pad through the kernel's uinput,
so a game sees it like a plugged-in Xbox 360 controller, and passes the pad's rumble to the phone's
vibration motor (hfd-service) (8.1). It also keeps the in-game menu (8.2): a controller's Home button opens
it, the helper takes the controllers while it is open, and writes what the menu shows into a file that
UTDeck's MangoHud draws. Later steps feed the pad from the touch controls (8.3).

    utdeck-input.py run [--parent PID] [--log FILE] [--pad] [--menu]
                                         serve until stopped (SIGTERM, SIGINT, the "quit" command) or
                                         until process PID ends; FILE: lines appended to a game's run
                                         log, "input: " first (game-run.sh gives both); --pad: make the
                                         virtual pad; --menu: the in-game menu; neither: the pad only
    utdeck-input.py send WORDS...        send a command to a running helper, for tests:
                                           btn south|east|north|west|tl|tr|select|start|mode|thumbl|thumbr 0|1
                                           abs x|y|rx|ry -32768..32767, abs z|rz 0..255, hat x|y -1..1
                                           tap BUTTON (press, 100 ms, release), quit
                                           menu open|close|up|down|left|right|a|b (the menu without a pad)
    utdeck-input.py rumble-test [MS]     play a rumble on the pad as a game would (default 500 ms)
    utdeck-input.py menu-watch           print the menu file each time it changes (a test without drawing)

The pad: Microsoft's Xbox 360 identity (USB, 045e:028e, version 0x0114) with the buttons, axes and
ranges the kernel's own Xbox driver (xpad) reports, so SDL, Wine and games map it as they map a real one.
The name says it is UTDeck's. It needs a writable /dev/uinput: on the OnePlus Ace 5 and the Nothing
Phone (1) phablet may write it; on stone it belongs to an Android system user, and the helper says so and
ends.

Rumble: a game's rumble effects (FF_RUMBLE, uploaded and played through the pad) become hfd-service's
vibrate() calls on /com/lomiri/hfd, the path that follows the user's vibration setting. The motor has no
strength control there (on or off), and a vibrate() it runs cannot be shortened, so the motor is driven in
short pieces (120 ms, renewed while needed) while an effect plays above a threshold (UTDECK_RUMBLE_MIN, of
65535), and cut with a 1 ms vibrate() as soon as none does; an effect the game has not played or changed
for UTDECK_RUMBLE_CAP_S seconds (5) stops too. Each start and stop is logged. UTDECK_RUMBLE=0: no rumble.
(The first version handed hfd-service the effect's own length, up to a minute, and the phone kept
vibrating: lessons-learned.md, stage 8.1.)

Commands come through a pipe, $XDG_RUNTIME_DIR/utdeck-input/cmd; the pad's state is kept here, so a
command changes one control and the rest stay as they were. Only the Python standard library is used
(uinput through ioctl), plus GLib's D-Bus binding (gi), which Ubuntu Touch has, for hfd-service.

The menu (8.2, docs/ut-deck/stage8-roadmap.md): the helper reads every game controller's event node
(phablet is in android_input) without taking it, and a Home press (BTN_MODE) opens the menu. While it is
open:
- $XDG_RUNTIME_DIR/utdeck-input/menu holds what it shows (replaced whole on each change, removed when it
  closes): "title=", "sel=" (the selected line, from 0), one "item=LABEL|VALUE" per line ("item=LABEL|VALUE|
  pending" for a value picked but not applied yet), "hint=".
  game-run.sh gives its path to MangoHud and Wine as UTDECK_MENU_FILE.
- "<menu file>.hold" exists, and UTDeck's Wine keeps the controllers' reports while it does (its winebus
  patch, Wine patch 0034), so a Windows game gets nothing; for a native program the helper takes the event
  nodes for itself instead (EVIOCGRAB), so it gets nothing either. When the menu closes, the file goes at
  once, but the hold and the grabs stay until every button is up and every stick is back (at most 5 s), so
  the game never sees a button stuck down.
Moves: up and down (D-pad or left stick) choose a line, left and right pick a value, A applies it (or does
the line), B or Home closes. A picked value is only shown (marked as pending) until A applies it; moving to
another line or closing the menu drops it, so stepping through the values (a frame limit switches the
panel's mode) changes nothing. The lines: Resume; Frame limit, Overlay and Performance level; Quit the game
(a second A confirms; if the game is still there 10 s later the line becomes Force quit). With touch controls
or touch as mouse, a "Touch settings >" line opens a page of their lines (8.5), ending with Back; on that page
B (or Back) returns to the main page, and Home closes the whole menu. With touch, a "Keyboard" line shows the
on-screen keyboard (8.6).

Keys on screen (8.6, docs/ut-deck/stage8-roadmap.md): key buttons in the touch layout ("key:NAME" controls, added
in the edit mode with Add key and kept in the game's utdeck-touch.conf as "key=NAME") and the on-screen keyboard
type through "UTDeck virtual keyboard", a uinput keyboard Lomiri sends to the window in front. While any keyboard
exists Lomiri hides its own on-screen keyboard in every app, so this one exists only while the game is in front
(UTDECK_FOCUS_FILE) and something can type.
Values and choices come from the environment game-run.sh sets: UTDECK_MENU_TITLE, UTDECK_FPS_LIMIT and
UTDECK_MENU_FPS_CHOICES ("30 45 60 ..."), UTDECK_OVERLAY, UTDECK_THERMAL_LEVEL and UTDECK_MENU_LEVELS
("1:name,2:name,..."; no list, no line). A change runs UTDECK_MENU_HOOK with two words (fps 30, overlay
full, level 4, quit ask, quit force), which applies it and keeps it for the game; with no hook the change
is only logged.
"""
import errno
import fcntl
import os
import math
import select
import signal
import socket
import struct
import sys
import time

# ioctl numbers (asm-generic, as on aarch64): dir << 30 | size << 16 | type << 8 | nr
def _ioc(d, t, nr, size):
    return (d << 30) | (size << 16) | (ord(t) << 8) | nr

UINPUT_SETUP = struct.Struct("<HHHH80sI")          # struct uinput_setup: input_id, name, ff_effects_max
ABS_SETUP = struct.Struct("<Hxxiiiiii")           # struct uinput_abs_setup: code, input_absinfo
FF_UPLOAD = struct.Struct("<Ii48s48s")             # struct uinput_ff_upload (request_id, retval, effect, old)
FF_ERASE = struct.Struct("<IiI")                   # struct uinput_ff_erase
EVENT = struct.Struct("<qqHHi")                    # struct input_event on 64-bit: timeval, type, code, value
UI_DEV_CREATE = _ioc(0, "U", 1, 0)
UI_DEV_DESTROY = _ioc(0, "U", 2, 0)
UI_DEV_SETUP = _ioc(1, "U", 3, UINPUT_SETUP.size)
UI_ABS_SETUP = _ioc(1, "U", 4, ABS_SETUP.size)
UI_SET_EVBIT = _ioc(1, "U", 100, 4)
UI_SET_KEYBIT = _ioc(1, "U", 101, 4)
UI_SET_RELBIT = _ioc(1, "U", 102, 4)
UI_SET_ABSBIT = _ioc(1, "U", 103, 4)
UI_SET_FFBIT = _ioc(1, "U", 107, 4)
UI_GET_SYSNAME = lambda n: _ioc(2, "U", 44, n)
UI_BEGIN_FF_UPLOAD = _ioc(3, "U", 200, FF_UPLOAD.size)
UI_END_FF_UPLOAD = _ioc(1, "U", 201, FF_UPLOAD.size)
UI_BEGIN_FF_ERASE = _ioc(3, "U", 202, FF_ERASE.size)
UI_END_FF_ERASE = _ioc(1, "U", 203, FF_ERASE.size)
EVIOCSFF = _ioc(1, "E", 0x80, 48)
EVIOCGRAB = _ioc(1, "E", 0x90, 4)
EVIOCGNAME = lambda n: _ioc(2, "E", 0x06, n)
EVIOCGID = _ioc(2, "E", 0x02, 8)          # struct input_id: bus, vendor, product, version (u16 each)
# Steam's virtual controller for Steam Input (vendor 28de, product 11ff): a copy of a real one, which
# is read already; reading it too made every direction repeat in UTDeck's app (2026-12-02).
STEAM_VIRTUAL = (0x28DE, 0x11FF)
EVIOCGKEY = lambda n: _ioc(2, "E", 0x18, n)        # the keys held now
EVIOCGBIT = lambda ev, n: _ioc(2, "E", 0x20 + ev, n)
ABSINFO = struct.Struct("<iiiiii")                 # struct input_absinfo: value, min, max, fuzz, flat, res
EVIOCGABS = lambda code: _ioc(2, "E", 0x40 + code, ABSINFO.size)

EV_SYN, EV_KEY, EV_REL, EV_ABS, EV_FF, EV_UINPUT = 0x00, 0x01, 0x02, 0x03, 0x15, 0x0101
UI_FF_UPLOAD, UI_FF_ERASE = 1, 2
FF_RUMBLE, FF_GAIN = 0x50, 0x60
BUTTONS = {"south": 0x130, "east": 0x131, "north": 0x133, "west": 0x134, "tl": 0x136, "tr": 0x137,
           "select": 0x13a, "start": 0x13b, "mode": 0x13c, "thumbl": 0x13d, "thumbr": 0x13e}
# axis: (code, min, max, fuzz, flat), as xpad reports an Xbox 360 pad
AXES = {"x": (0x00, -32768, 32767, 16, 128), "y": (0x01, -32768, 32767, 16, 128),
        "rx": (0x03, -32768, 32767, 16, 128), "ry": (0x04, -32768, 32767, 16, 128),
        "z": (0x02, 0, 255, 0, 0), "rz": (0x05, 0, 255, 0, 0)}
HATS = {"x": 0x10, "y": 0x11}
NAME = b"UTDeck virtual pad"
DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()), "utdeck-input")
CMD = os.path.join(DIR, "cmd")


LOG_PREFIX = ""


def log(msg):
    print(LOG_PREFIX + time.strftime("%H:%M:%S ") + msg, flush=True)


class Vibrator:
    """hfd-service's vibrate(), on the object path that follows the user's vibration setting."""

    def __init__(self):
        self.bus = None
        if os.environ.get("UTDECK_RUMBLE", "1") == "0":
            log("rumble: off (UTDECK_RUMBLE=0)")
            return
        try:
            from gi.repository import Gio, GLib
            self.Gio, self.GLib = Gio, GLib
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            log("rumble: to hfd-service (com.lomiri.hfd)")
        except Exception as e:                       # no GLib binding or no system bus: no rumble
            log("rumble: unavailable (%s)" % e)

    def vibrate(self, ms):
        if not self.bus:
            return
        try:
            self.bus.call_sync("com.lomiri.hfd", "/com/lomiri/hfd", "com.lomiri.hfd.Vibrator", "vibrate",
                               self.GLib.Variant("(i)", (max(1, min(int(ms), 60000)),)), None,
                               self.Gio.DBusCallFlags.NONE, 500, None)
        except Exception as e:
            log("rumble: hfd-service call failed (%s)" % e)


class Pad:
    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_RDWR | os.O_NONBLOCK)
        for ev in (EV_KEY, EV_ABS, EV_FF):
            fcntl.ioctl(self.fd, UI_SET_EVBIT, ev)
        for code in BUTTONS.values():
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
        for code, lo, hi, fuzz, flat in list(AXES.values()) + [(c, -1, 1, 0, 0) for c in HATS.values()]:
            fcntl.ioctl(self.fd, UI_SET_ABSBIT, code)
            fcntl.ioctl(self.fd, UI_ABS_SETUP, ABS_SETUP.pack(code, 0, lo, hi, fuzz, flat, 0))
        fcntl.ioctl(self.fd, UI_SET_FFBIT, FF_RUMBLE)
        fcntl.ioctl(self.fd, UI_SET_FFBIT, FF_GAIN)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, UINPUT_SETUP.pack(0x03, 0x045e, 0x028e, 0x0114, NAME, 16))
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        buf = bytearray(64)
        try:
            fcntl.ioctl(self.fd, UI_GET_SYSNAME(len(buf)), buf)
            self.sysname = buf.split(b"\0")[0].decode()
        except OSError:
            self.sysname = "?"
        self.effects = {}           # id -> (strong, weak, length ms)
        self.playing = {}           # id -> end time (0: until stopped)
        self.gain = 0xffff
        self.last_piece = 0.0
        self.motor_on = False

    def node(self):
        """The pad's event node, /dev/input/eventN (for logs and the rumble test)."""
        base = "/sys/devices/virtual/input/%s" % self.sysname
        try:
            for n in os.listdir(base):
                if n.startswith("event"):
                    return "/dev/input/" + n
        except OSError:
            pass
        return "?"

    def emit(self, etype, code, value):
        os.write(self.fd, EVENT.pack(0, 0, etype, code, value))

    def sync(self):
        self.emit(EV_SYN, 0, 0)

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)

    def handle_kernel_events(self, vib):
        """Uploads, erasures and plays of force feedback effects, from the games using the pad."""
        while True:
            try:
                data = os.read(self.fd, EVENT.size * 16)
            except OSError as e:
                if e.errno == errno.EAGAIN:
                    return
                raise
            for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, i)
                if etype == EV_UINPUT and code == UI_FF_UPLOAD:
                    buf = bytearray(FF_UPLOAD.pack(value, 0, bytes(48), bytes(48)))
                    fcntl.ioctl(self.fd, UI_BEGIN_FF_UPLOAD, buf)
                    req, _, effect, _ = FF_UPLOAD.unpack(buf)
                    ftype, fid = struct.unpack_from("<Hh", effect, 0)
                    length = struct.unpack_from("<H", effect, 10)[0]
                    strong, weak = struct.unpack_from("<HH", effect, 16)
                    retval = 0
                    if ftype == FF_RUMBLE:
                        # A new strength for an effect that plays (how SDL changes and stops a rumble)
                        # applies at once; its end stays.
                        self.effects[fid] = (strong, weak, length)
                        if fid in self.playing:
                            self.playing[fid] = (self.playing[fid][0], max(strong, weak), time.monotonic())
                    else:
                        retval = -errno.EINVAL
                    fcntl.ioctl(self.fd, UI_END_FF_UPLOAD, bytearray(FF_UPLOAD.pack(req, retval, effect, bytes(48))))
                elif etype == EV_UINPUT and code == UI_FF_ERASE:
                    buf = bytearray(FF_ERASE.pack(value, 0, 0))
                    fcntl.ioctl(self.fd, UI_BEGIN_FF_ERASE, buf)
                    req, _, fid = FF_ERASE.unpack(buf)
                    self.effects.pop(fid, None)
                    self.playing.pop(fid, None)
                    fcntl.ioctl(self.fd, UI_END_FF_ERASE, bytearray(FF_ERASE.pack(req, 0, fid)))
                elif etype == EV_FF and code == FF_GAIN:
                    self.gain = value
                elif etype == EV_FF and code in self.effects:
                    strong, weak, length = self.effects[code]
                    now = time.monotonic()
                    if value > 0:
                        self.playing[code] = (now + length / 1000.0 if length else None, max(strong, weak), now)
                    else:
                        self.playing.pop(code, None)
        self.drive_motor(vib)

    def drive_motor(self, vib):
        """hfd-service is only ever asked for short pieces (PIECE_MS), renewed while an effect plays above
        the threshold: a vibrate() it runs cannot be shortened, and games stop a rumble by changing its
        strength rather than with a stop (SDL), so one long vibrate() would outlive the game's rumble.
        An effect with no news (a play or a new strength) for RUMBLE_CAP_S stops too: SDL sends its
        rumble again every 2 s while it lasts, so only a stuck one stays silent that long."""
        now = time.monotonic()
        for fid, (end, mag, news) in list(self.playing.items()):
            if (end is not None and now >= end) or now - news >= RUMBLE_CAP_S:
                if (now - news >= RUMBLE_CAP_S and (end is None or now < end)
                        and mag * self.gain // 0xffff >= RUMBLE_MIN):
                    log("rumble: effect %d stopped after %.0f s without news from the game" % (fid, RUMBLE_CAP_S))
                del self.playing[fid]
        strength = max([mag for _, mag, _ in self.playing.values()] or [0]) * self.gain // 0xffff
        on = strength >= RUMBLE_MIN
        if on and now - self.last_piece >= PIECE_MS / 1000.0 * 0.7:
            self.last_piece = now
            vib.vibrate(PIECE_MS)
        if on != self.motor_on:
            self.motor_on = on
            if on:
                log("rumble: on (strength %d of 65535)" % strength)
            else:
                vib.vibrate(1)                   # cut the piece still running
                log("rumble: off")


RUMBLE_MIN = int(os.environ.get("UTDECK_RUMBLE_MIN", "4096"))
RUMBLE_CAP_S = float(os.environ.get("UTDECK_RUMBLE_CAP_S", "5"))
PIECE_MS = 120

BTN_SOUTH, BTN_EAST, BTN_MODE = 0x130, 0x131, 0x13c
# A pad the kernel maps with its generic HID driver has no BTN_MODE: its guide button comes as one of these
# (the BETOP T6, an Xbox One pad's identity over Bluetooth, sends KEY_MENU; Steam's SDL mapping calls it "guide")
KEY_MENU, KEY_HOMEPAGE = 139, 172
BTN_DPAD = {0x220: (0, -1), 0x221: (0, 1), 0x222: (-1, 0), 0x223: (1, 0)}     # up, down, left, right
ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y = 0x00, 0x01, 0x10, 0x11
STICK_AXES = (0x00, 0x01, 0x03, 0x04)              # left and right sticks
TRIGGER_AXES = (0x02, 0x05)


def _bits(fd, ev, count):
    buf = bytearray((count + 7) // 8)
    try:
        fcntl.ioctl(fd, EVIOCGBIT(ev, len(buf)), buf)
    except OSError:
        return set()
    return {i for i in range(count) if buf[i // 8] >> (i % 8) & 1}


class Controllers:
    """Every game controller's event node: read without taking it while the menu is closed (Home opens
    it), taken (EVIOCGRAB) while it is open, for a native program (UTDECK_NATIVE=1, which game-run.sh
    sets) or without game-run.sh. A Windows game's controllers are held by UTDeck's Wine instead (its
    winebus patch, while the hold file exists), and are not taken: taken, the node would hide the Home
    button's release from Wine's SDL reader (the press comes before the menu opens), and the game would
    see Home held after the menu. A controller: a node with the gamepad's south button. UTDeck's own pad
    is left out (the helper writes it). Looked for again every 2 s, for pads that come and go."""

    def __init__(self):
        self.devs = {}              # fd -> {"path", "name", "abs": {code: (min, max, flat)}, "grabbed"}
        self.next_scan = 0.0
        self.take = os.environ.get("UTDECK_NATIVE", "1") != "0"

    def scan(self):
        now = time.monotonic()
        if now < self.next_scan:
            return
        self.next_scan = now + 2.0
        known = {d["path"] for d in self.devs.values()}
        try:
            names = sorted(n for n in os.listdir("/dev/input") if n.startswith("event"))
        except OSError:
            return
        for n in names:
            path = "/dev/input/" + n
            if path in known:
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                continue
            name = bytearray(256)
            try:
                fcntl.ioctl(fd, EVIOCGNAME(len(name)), name)
            except OSError:
                pass
            name = name.split(b"\0")[0].decode(errors="replace")
            keys = _bits(fd, EV_KEY, 0x300)
            ids = bytearray(8)
            try:
                fcntl.ioctl(fd, EVIOCGID, ids)
            except OSError:
                pass
            _, vendor, product, _ = struct.unpack("<HHHH", ids)
            if BTN_SOUTH not in keys or name == NAME.decode() or (vendor, product) == STEAM_VIRTUAL:
                os.close(fd)
                continue
            absinfo = {}
            for code in _bits(fd, EV_ABS, 0x40):
                buf = bytearray(ABSINFO.size)
                try:
                    fcntl.ioctl(fd, EVIOCGABS(code), buf)
                except OSError:
                    continue
                _, lo, hi, _, flat, _ = ABSINFO.unpack(buf)
                absinfo[code] = (lo, hi, flat)
            home = next((k for k in (BTN_MODE, KEY_HOMEPAGE, KEY_MENU) if k in keys), None)
            self.devs[fd] = {"path": path, "name": name, "abs": absinfo, "grabbed": False, "home": home}
            log("menu: controller %s (%s)%s" % (name, path, "" if home == BTN_MODE else
                                                 ", no Home button" if home is None else
                                                 ", Home as %s" % ("KEY_MENU" if home == KEY_MENU else "KEY_HOMEPAGE")))

    def drop(self, fd):
        d = self.devs.pop(fd, None)
        if d:
            log("menu: controller gone: %s" % d["name"])
        try:
            os.close(fd)
        except OSError:
            pass

    def read(self, fd):
        """The node's new events as (type, code, value); a node that went away is dropped."""
        try:
            data = os.read(fd, EVENT.size * 64)
        except OSError as e:
            if e.errno == errno.EAGAIN:
                return []
            self.drop(fd)
            return []
        return [EVENT.unpack_from(data, i)[2:] for i in range(0, len(data) - EVENT.size + 1, EVENT.size)]

    def grab(self, on):
        if not self.take:
            return
        for fd, d in list(self.devs.items()):
            if d["grabbed"] == on:
                continue
            try:
                fcntl.ioctl(fd, EVIOCGRAB, 1 if on else 0)
                d["grabbed"] = on
            except OSError as e:
                log("menu: could not %s %s (%s)" % ("take" if on else "let go of", d["name"], e))

    def at_rest(self):
        """True when no controller has a button down, a stick off its centre or a trigger pressed."""
        for fd, d in list(self.devs.items()):
            buf = bytearray(0x300 // 8)
            try:
                fcntl.ioctl(fd, EVIOCGKEY(len(buf)), buf)
            except OSError:
                continue
            if any(buf[0x100 // 8:]):                # BTN_MISC and up: every button a pad has
                return False
            h = d.get("home")
            if h is not None and h < 0x100 and buf[h // 8] >> (h % 8) & 1:   # a Home sent as a key (KEY_MENU)
                return False
            for code, (lo, hi, flat) in d["abs"].items():
                v = bytearray(ABSINFO.size)
                try:
                    fcntl.ioctl(fd, EVIOCGABS(code), v)
                except OSError:
                    continue
                value = ABSINFO.unpack(v)[0]
                span = max(1, hi - lo)
                if code in (ABS_HAT0X, ABS_HAT0Y) and value != 0:
                    return False
                if code in STICK_AXES and abs(value - (lo + hi) / 2) > max(flat, span * 0.25):
                    return False
                if code in TRIGGER_AXES and value - lo > span * 0.25:
                    return False
        return True


class Menu:
    """The in-game menu's lines and choices, its file and its hold (see the module's text)."""
    OVERLAYS = [("off", "Off"), ("fps", "Frame rate"), ("frametime", "Frame time"), ("full", "Full")]

    def __init__(self, path):
        self.path = path
        self.hold = path + ".hold"
        self.title = os.environ.get("UTDECK_MENU_TITLE", "") or "Game"
        fps = os.environ.get("UTDECK_MENU_FPS_CHOICES", "") or "28 30 40 45 48 60"
        fps_choices = [("off", "Off")] + [(v, v + " fps") for v in fps.split() if v.isdigit()]
        levels = [w.split(":", 1) for w in os.environ.get("UTDECK_MENU_LEVELS", "").split(",") if ":" in w]
        main = [{"key": "resume", "label": "Resume"},
                {"key": "fps", "label": "Frame limit", "choices": fps_choices,
                 "now": os.environ.get("UTDECK_FPS_LIMIT", "") or "off"},
                {"key": "overlay", "label": "Overlay", "choices": self.OVERLAYS,
                 "now": os.environ.get("UTDECK_OVERLAY", "") or "off"}]
        if levels:
            main.append({"key": "level", "label": "Performance level",
                         "choices": [("0", "Default")] + [(k, v) for k, v in levels],
                         "now": os.environ.get("UTDECK_THERMAL_LEVEL", "") or "0"})
        # stage 8.5: the touch lines have their own page ("Touch settings >"; B or Back returns), so that the
        # menu fits on the screen
        touch = []
        if os.environ.get("UTDECK_MENU_TOUCH", "") == "1":   # stage 8.3: the touch controls, on or off
            touch.append({"key": "touch", "label": "On-screen controls",
                          "choices": [("on", "On"), ("off", "Off")], "now": "on"})
            # stage 8.4: the edit mode, and the size and opacity of every control (kept for the game by the helper)
            touch.append({"key": "tedit", "label": "Edit the controls"})
            touch.append({"key": "tsize", "label": "Controls size",
                          "choices": [(str(p), "%d %%" % p) for p in range(50, 151, 10)], "now": "100"})
            touch.append({"key": "topacity", "label": "Controls opacity",
                          "choices": [(str(p), "%d %%" % p) for p in (25, 50, 75, 100)], "now": "100"})
        # stage 8.5: a mouse finger moves to it, or as a trackpad (Wine's: not for a Linux game, L16)
        if os.environ.get("UTDECK_TOUCH_LAYOUT", "") and os.environ.get("UTDECK_NATIVE", "0") != "1":
            mouse = os.environ.get("UTDECK_TOUCH_MOUSE", "")
            touch.append({"key": "mouse", "label": "Touch as mouse",
                          "choices": [("direct", "Direct"), ("trackpad", "Trackpad")],
                          "now": mouse if mouse in ("direct", "trackpad") else "direct"})
            touch.append({"key": "tpspeed", "label": "Trackpad speed",
                          "choices": [(str(p), "%d %%" % p) for p in TRACKPAD_SPEEDS],
                          "now": trackpad_speed()})
        self.pages = {"main": main}
        self.titles = {"main": self.title}
        if os.environ.get("UTDECK_TOUCH_LAYOUT", ""):   # stage 8.6: the on-screen keyboard, over the bottom half
            main.append({"key": "kbd", "label": "Keyboard"})
        if touch:
            main.append({"key": "page", "label": "Touch settings >", "page": "touch"})
            self.pages["touch"] = touch + [{"key": "back", "label": "Back"}]
            self.titles["touch"] = "Touch settings"
        main.append({"key": "quit", "label": "Quit the game"})
        self.page = "main"
        self.local = {}                              # key -> what the helper itself does for a change (True:
                                                     # all of it, no hook)
        self.actions = {}                            # key -> what a line without values does (A, a tap)
        self.keep_hold = lambda: False               # the input stays held after closing (the edit mode)
        for line in self.all_lines():                # a value outside the list is shown as it is
            if "choices" in line and line["now"] not in [c for c, _ in line["choices"]]:
                line["choices"].append((line["now"], line["now"]))
        self.sel = 0
        self.shown = False
        self.holding = False
        self.release_by = 0.0
        self.quit_state = None                       # None, "confirm", ("asked", time), "force"
        self.hook = os.environ.get("UTDECK_MENU_HOOK", "")
        for p in (self.path, self.hold):
            try:
                os.unlink(p)
            except FileNotFoundError:
                pass

    @property
    def lines(self):
        """The shown page's lines."""
        return self.pages[self.page]

    def all_lines(self):
        return [line for page in self.pages.values() for line in page]

    def write(self):
        out = ["title=" + self.titles[self.page], "sel=%d" % self.sel]
        pending = False
        for line in self.lines:
            value = ""
            if "choices" in line:
                shown = line.get("pick", line["now"])
                value = dict(line["choices"]).get(shown, shown)
            label = line["label"]
            if line["key"] == "quit":
                if self.quit_state == "confirm":
                    label = "Quit the game: A or tap again"
                elif isinstance(self.quit_state, tuple):
                    label = "Quitting..."
                elif self.quit_state == "force":
                    label = "Force quit (the game did not close)"
            if "pick" in line:
                out.append("item=%s|%s|pending" % (label, value))
                pending = True
            else:
                out.append("item=%s|%s" % (label, value))
        out.append("hint=A: apply   B: back   Left/Right: change" if pending else
                   "hint=A: choose   B: back   Left/Right: change")
        tmp = self.path + ".new"
        with open(tmp, "w") as f:
            f.write("\n".join(out) + "\n")
        os.replace(tmp, self.path)

    def open(self, ctl):
        if self.shown:
            return
        open(self.hold, "w").close()
        self.holding = True
        ctl.grab(True)
        self.shown = True
        self.page = "main"
        self.sel = 0
        if self.quit_state == "confirm":
            self.quit_state = None
        self.write()
        log("menu: open")

    def close(self, why=""):
        if not self.shown:
            return
        self.shown = False
        if self.quit_state == "confirm":
            self.quit_state = None
        self.drop_picks()
        try:
            os.unlink(self.path)
        except FileNotFoundError:
            pass
        self.release_by = time.monotonic() + 5.0
        log("menu: closed%s" % (" (%s)" % why if why else ""))

    def release_if_rest(self, ctl):
        """After the menu closed: let the controllers go once they are at rest (at most 5 s later)."""
        if not self.holding or self.shown or self.keep_hold():
            return
        rest = ctl.at_rest()
        if rest or time.monotonic() >= self.release_by:
            ctl.grab(False)
            try:
                os.unlink(self.hold)
            except FileNotFoundError:
                pass
            self.holding = False
            if not rest:
                log("menu: controllers let go after 5 s with something still held")

    def set_now(self, key, value):
        for line in self.all_lines():
            if line["key"] == key and "choices" in line:
                if value not in [c for c, _ in line["choices"]]:
                    line["choices"].append((value, value))
                line["now"] = value

    def apply(self, key, value):
        if key in self.local and self.local[key](value) is True:
            log("menu: %s %s" % (key, value))
            return
        if not self.hook:
            log("menu: %s %s (no hook: not applied)" % (key, value))
            return
        log("menu: %s %s" % (key, value))
        try:
            import subprocess
            subprocess.Popen([self.hook, key, value], stdin=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            log("menu: hook failed (%s)" % e)

    def drop_picks(self):
        """Values picked but not applied are dropped (moving away, closing)."""
        for line in self.all_lines():
            line.pop("pick", None)

    def move(self, dy):
        self.sel = (self.sel + dy) % len(self.lines)
        if self.quit_state == "confirm":
            self.quit_state = None
        self.drop_picks()
        self.write()

    def change(self, dx):
        """Left and right pick a value; nothing is applied until A."""
        line = self.lines[self.sel]
        if "choices" not in line:
            return
        keys = [c for c, _ in line["choices"]]
        cur = line.get("pick", line["now"])
        i = keys.index(cur) if cur in keys else 0
        i = max(0, min(len(keys) - 1, i + dx))
        if keys[i] == line["now"]:
            line.pop("pick", None)
        else:
            line["pick"] = keys[i]
        self.write()

    def activate(self):
        line = self.lines[self.sel]
        key = line["key"]
        if "pick" in line:
            line["now"] = line.pop("pick")
            self.apply(key, line["now"])
            self.write()
        elif "page" in line:
            self.turn(line["page"], 0)
        elif key == "back":
            self.back()
        elif key in self.actions:
            self.actions[key]()
        elif key == "resume":
            self.close("Resume")
        elif key == "quit":
            if self.quit_state is None:
                self.quit_state = "confirm"
            elif self.quit_state == "confirm":
                self.quit_state = ("asked", time.monotonic())
                self.apply("quit", "ask")
            elif self.quit_state == "force":
                self.apply("quit", "force")
            self.write()

    def turn(self, page, sel):
        """Show another page of the menu, with this line selected."""
        self.drop_picks()
        if self.quit_state == "confirm":
            self.quit_state = None
        self.page = page
        self.sel = sel
        self.write()

    def back(self):
        """From a page to the main one, its line selected; on the main page, B closes the menu."""
        if self.page == "main":
            self.close("B")
            return
        main = self.pages["main"]
        self.turn("main", next((i for i, l in enumerate(main) if l.get("page") == self.page), 0))

    def tap(self, fx, fy):
        """A tap on the menu (stage 8.3; where it landed, in fractions of the picture), looked up in the places
        MangoHud wrote ("<menu file>.geom"): outside the panel closes; a line not selected is selected (and a line
        without values, Resume or Quit, is done at once, as A); on the selected line, the values' left or right
        half picks the previous or next value, and the label does it (A: applies a picked value)."""
        if not self.shown:
            return
        panel, value, rows = None, None, []
        try:
            for line in open(self.path + ".geom"):
                k, _, v = line.strip().partition("=")
                if k == "panel":
                    panel = float(v)
                elif k == "value":
                    value = float(v)
                elif k == "row":
                    top, bottom = v.split()
                    rows.append((float(top), float(bottom)))
        except (OSError, ValueError):
            return
        if panel is None or value is None or len(rows) != len(self.lines):
            return
        if fx > panel:
            self.close("a tap outside it, at %.2f, %.2f" % (fx, fy))
            return
        hit = [i for i, (top, bottom) in enumerate(rows) if top <= fy < bottom]
        if not hit:
            return
        i = hit[0]
        line = self.lines[i]
        if i != self.sel:
            self.sel = i
            if self.quit_state == "confirm":
                self.quit_state = None
            self.drop_picks()
            self.write()
            if "choices" not in line:
                self.activate()
        elif "choices" in line and fx >= value:
            self.change(-1 if fx < (value + panel) / 2 else 1)
        else:
            self.activate()

    def tick(self):
        """Quit asked 10 s ago and the game still runs (the helper still runs: it ends with the game):
        offer Force quit."""
        if isinstance(self.quit_state, tuple) and time.monotonic() - self.quit_state[1] >= 10:
            self.quit_state = "force"
            log("menu: the game is still there 10 s after quit was asked: Force quit offered")
            if self.shown:
                self.write()


class MenuInput:
    """Turns the controllers' events into the menu's moves: Home opens and closes, the D-pad (buttons
    or hat) and the left stick move, with a repeat while held (first after 0.4 s, then every 0.15 s),
    A does, B closes."""

    def __init__(self):
        self.held = {}              # source -> (dx, dy)
        self.next_repeat = 0.0
        self.dir = (0, 0)

    def direction(self, source, d):
        if d == (0, 0):
            self.held.pop(source, None)
        else:
            self.held[source] = d
        new = next(iter(self.held.values()), (0, 0))
        fire = new != (0, 0) and new != self.dir
        self.dir = new
        if fire:
            self.next_repeat = time.monotonic() + 0.4
        return new if fire else None

    def repeat(self):
        if self.dir != (0, 0) and time.monotonic() >= self.next_repeat:
            self.next_repeat = time.monotonic() + 0.15
            return self.dir
        return None

    def event(self, d, etype, code, value):
        """One event from controller d: returns "home", "close", "a", (dx, dy) or None."""
        if etype == EV_KEY and value == 1:
            if code == d.get("home", BTN_MODE):
                return "home"
            if code == BTN_SOUTH:
                return "a"
            if code == BTN_EAST:
                return "close"
        if etype == EV_KEY and code in BTN_DPAD:
            return self.direction((d["path"], "dpad", code), BTN_DPAD[code] if value else (0, 0))
        if etype == EV_ABS and code in (ABS_HAT0X, ABS_HAT0Y):
            v = (1 if value > 0 else -1 if value < 0 else 0)
            return self.direction((d["path"], "hat", code), (v, 0) if code == ABS_HAT0X else (0, v))
        if etype == EV_ABS and code in (ABS_X, ABS_Y) and code in d["abs"]:
            lo, hi, _ = d["abs"][code]
            pos = (value - (lo + hi) / 2) / max(1, (hi - lo) / 2)
            # a push counts from halfway and lasts until the stick is back under 30 %, so a stick
            # resting near the line does not move the menu twice
            src = (d["path"], "stick", code)
            held = self.held.get(src, (0, 0)) != (0, 0)
            limit = 0.3 if held else 0.5
            v = 1 if pos > limit else -1 if pos < -limit else 0
            return self.direction((d["path"], "stick", code), (v, 0) if code == ABS_X else (0, v))
        return None


def menu_step(menu, ctl, action):
    """One move in the menu (from a controller or the "menu" command)."""
    if action == "home":                     # Home opens and closes the whole menu, on any page
        action = "shut" if menu.shown else "open"
    if action == "open":
        menu.open(ctl)
    elif not menu.shown:
        return
    elif action == "shut":
        menu.close("Home")
    elif action == "close":                  # B: back to the main page, or closed from there
        menu.back()
    elif action == "a":
        menu.activate()
    elif isinstance(action, tuple):
        dx, dy = action
        if dy:
            menu.move(dy)
        elif dx:
            menu.change(dx)


TRACKPAD_SPEEDS = (50, 75, 100, 125, 150, 200, 250, 300)

# --- stage 8.6: keys on screen ---

# The keys UTDeck types, by their Linux names (linux/input-event-codes.h without "KEY_") and codes.
KEYCODES = {"ESC": 1, "MINUS": 12, "EQUAL": 13, "BACKSPACE": 14, "TAB": 15, "LEFTBRACE": 26, "RIGHTBRACE": 27,
            "ENTER": 28, "LEFTCTRL": 29, "SEMICOLON": 39, "APOSTROPHE": 40, "GRAVE": 41, "LEFTSHIFT": 42,
            "BACKSLASH": 43, "COMMA": 51, "DOT": 52, "SLASH": 53, "RIGHTSHIFT": 54, "LEFTALT": 56, "SPACE": 57,
            "F11": 87, "F12": 88, "HOME": 102, "UP": 103, "PAGEUP": 104, "LEFT": 105, "RIGHT": 106, "END": 107,
            "DOWN": 108, "PAGEDOWN": 109, "INSERT": 110, "DELETE": 111}
KEYCODES.update({str((i + 1) % 10): 2 + i for i in range(10)})                     # 1-9, 0
KEYCODES.update({c: 16 + i for i, c in enumerate("QWERTYUIOP")})
KEYCODES.update({c: 30 + i for i, c in enumerate("ASDFGHJKL")})
KEYCODES.update({c: 44 + i for i, c in enumerate("ZXCVBNM")})
KEYCODES.update({"F%d" % (i + 1): 59 + i for i in range(10)})                      # F1-F10
MODIFIERS = ("LEFTSHIFT", "LEFTCTRL", "LEFTALT")
MOUSECODES = {"LEFTCLICK": 0x110, "RIGHTCLICK": 0x111}  # BTN_LEFT/BTN_RIGHT at the current cursor position

# The on-screen keyboard (the maintainer's choice, 2026-12-06: laptop-like, over the bottom half): rows of
# (NAME, label, label with Shift, width in key units); every row is 15 units. "HIDE" closes it.
_SHIFTED = dict(zip("1234567890-=`[]\\;',./", "!@#$%^&*()_+~{}|:\"<>?"))


def _keys(names, labels):
    return [(n, l, _SHIFTED.get(l, l.upper()), 1) for n, l in zip(names, labels)]


KEYBOARD_ROWS = [
    [("ESC", "Esc", "Esc", 1.5)] + [("F%d" % i, "F%d" % i, "F%d" % i, 1) for i in range(1, 13)] +
    [("DELETE", "Del", "Del", 1.5)],
    _keys(["GRAVE"] + [str((i + 1) % 10) for i in range(10)] + ["MINUS", "EQUAL"], "`1234567890-=") +
    [("BACKSPACE", "Bksp", "Bksp", 2)],
    [("TAB", "Tab", "Tab", 1.5)] + _keys(list("QWERTYUIOP") + ["LEFTBRACE", "RIGHTBRACE"], "qwertyuiop[]") +
    [("BACKSLASH", "\\", "|", 1.5)],
    [("LEFTCTRL", "Ctrl", "Ctrl", 1.75)] + _keys(list("ASDFGHJKL") + ["SEMICOLON", "APOSTROPHE"], "asdfghjkl;'") +
    [("ENTER", "Enter", "Enter", 2.25)],
    [("LEFTSHIFT", "Shift", "Shift", 2.25)] + _keys(list("ZXCVBNM") + ["COMMA", "DOT", "SLASH"], "zxcvbnm,./") +
    [("RIGHTSHIFT", "Shift", "Shift", 1.75), ("UP", "^", "^", 1)],
    [("LEFTALT", "Alt", "Alt", 1.5), ("SPACE", "Space", "Space", 8.5), ("HIDE", "Hide", "Hide", 2),
     ("LEFT", "<", "<", 1), ("DOWN", "v", "v", 1), ("RIGHT", ">", ">", 1)],
]
# where it is drawn, in picture fractions: 4 % from the sides (Lomiri's edge swipes), the bottom half above the
# bottom edge's swipe
KEYBOARD_BOX = (0.04, 0.50, 0.96, 0.955)
# a key button's label in the layout (the keyboard's own label otherwise, a letter in capitals)
BUTTON_LABELS = {"UP": "Up", "DOWN": "Down", "LEFT": "Left", "RIGHT": "Right", "SPACE": "Space",
                 "LEFTSHIFT": "Shift", "RIGHTSHIFT": "Shift", "LEFTCTRL": "Ctrl", "LEFTALT": "Alt"}
BUTTON_LABELS["LEFTCLICK"] = "Left"
BUTTON_LABELS["RIGHTCLICK"] = "Right"
MAX_KEY_BUTTONS = 16                # Wine's layout holds 48 controls; the default layout has 14


def keyboard_keys():
    """The on-screen keyboard's keys: [(NAME, label, shifted label, x0, y0, x1, y1)] in picture fractions."""
    x0, y0, x1, y1 = KEYBOARD_BOX
    rh = (y1 - y0) / len(KEYBOARD_ROWS)
    out = []
    for r, row in enumerate(KEYBOARD_ROWS):
        unit = (x1 - x0) / sum(k[3] for k in row)
        x = x0
        for name, label, shifted, width in row:
            out.append((name, label, shifted, x, y0 + r * rh, x + width * unit, y0 + (r + 1) * rh))
            x += width * unit
    return out


def button_label(name):
    if name in BUTTON_LABELS:
        return BUTTON_LABELS[name]
    for row in KEYBOARD_ROWS:
        for n, label, _, _ in row:
            if n == name:
                return label.upper() if len(label) == 1 else label
    return name


class Keyboard:
    """UTDeck's virtual keyboard (stage 8.6): a uinput keyboard whose keys Lomiri sends to the window in front,
    as from a real keyboard. While any keyboard exists Lomiri hides its own on-screen keyboard in every app, so
    the helper makes this one only while the game is in front and a key can be typed (Touch.sync_keyboard)."""
    NAME = b"UTDeck virtual keyboard"

    def __init__(self, mouse=False):
        self.fd = os.open("/dev/uinput", os.O_RDWR | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        for code in sorted(set(KEYCODES.values())):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, code)
        # bus virtual; 1209 is pid.codes, the open-source vendor ID, as the probe used
        fcntl.ioctl(self.fd, UI_DEV_SETUP, UINPUT_SETUP.pack(0x06, 0x1209, 0x5544, 1, self.NAME, 0))
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        self.mouse_fd = None
        if mouse:
            try:
                self.mouse_fd = os.open("/dev/uinput", os.O_RDWR | os.O_NONBLOCK)
                fcntl.ioctl(self.mouse_fd, UI_SET_EVBIT, EV_KEY)
                for code in MOUSECODES.values():
                    fcntl.ioctl(self.mouse_fd, UI_SET_KEYBIT, code)
                fcntl.ioctl(self.mouse_fd, UI_SET_EVBIT, EV_REL)
                fcntl.ioctl(self.mouse_fd, UI_SET_RELBIT, 0)
                fcntl.ioctl(self.mouse_fd, UI_SET_RELBIT, 1)
                name = b"UTDeck virtual mouse"
                fcntl.ioctl(self.mouse_fd, UI_DEV_SETUP, UINPUT_SETUP.pack(0x06, 0x1209, 0x5545, 1, name, 0))
                fcntl.ioctl(self.mouse_fd, UI_DEV_CREATE)
            except OSError:
                try:
                    fcntl.ioctl(self.fd, UI_DEV_DESTROY)
                except OSError:
                    pass
                try:
                    os.close(self.mouse_fd)
                except OSError:
                    pass
                self.mouse_fd = None
                os.close(self.fd)
                self.fd = None
                raise
        self.down = set()

    def key(self, name, value):
        if name in MOUSECODES:
            fd, code = self.mouse_fd, MOUSECODES[name]
        else:
            fd, code = self.fd, KEYCODES.get(name)
        if fd is None or code is None or (value and name in self.down) or (not value and name not in self.down):
            return
        os.write(fd, EVENT.pack(0, 0, EV_KEY, code, value))
        os.write(fd, EVENT.pack(0, 0, EV_SYN, 0, 0))
        (self.down.add if value else self.down.discard)(name)

    def close(self):
        for name in list(self.down):
            self.key(name, 0)
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        except OSError:
            pass
        if self.fd is not None:
            os.close(self.fd)
        if self.mouse_fd is not None:
            try:
                fcntl.ioctl(self.mouse_fd, UI_DEV_DESTROY)
            except OSError:
                pass
            os.close(self.mouse_fd)


def trackpad_speed():
    """UTDECK_TRACKPAD_SPEED: the trackpad's speed in percent (stage 8.5), 100 when unset or not understood."""
    v = os.environ.get("UTDECK_TRACKPAD_SPEED", "")
    return v if v.isdigit() and 10 <= int(v) <= 1000 else "100"


def load_layout(path):
    """The touch layout (stage 8.3, tools/ut-probe/touch-default.layout): {name: {shape, cx, cy, size,
    label}} in the file's order; lines it does not understand are left out and logged."""
    controls = {}
    try:
        lines = open(path).read().splitlines()
    except OSError as e:
        log("touch: no layout %s (%s)" % (path, e))
        return controls
    for n, line in enumerate(lines, 1):
        words = line.split("#", 1)[0].split()
        if not words or words[0].startswith("@"):     # "@opacity X": for the drawing
            continue
        try:
            name, shape, cx, cy, size = words[0], words[1], float(words[2]), float(words[3]), float(words[4])
        except (IndexError, ValueError):
            log("touch: layout line %d not understood: %s" % (n, line.strip()))
            continue
        if shape not in ("round", "pill", "dpad", "stick") or name in controls:
            log("touch: layout line %d not understood: %s" % (n, line.strip()))
            continue
        controls[name] = {"shape": shape, "cx": cx, "cy": cy, "size": size,
                          "label": " ".join(words[5:]) or name.upper()}
    return controls


class Touch:
    """The touch controls (stage 8.3). UTDeck's Wine (its Wayland driver) looks each finger's landing point up
    in the layout; a finger on a control is sent here, one datagram per event, on $XDG_RUNTIME_DIR/
    utdeck-input/touch:
        d ID NAME X Y W H    finger ID down on control NAME, at pixel X,Y of a W x H window
        m ID X Y             it moved
        u ID                 it lifted
        c                    every finger cancelled (Lomiri took the touch)
        s                    a tap with the controls off: show the menu button for 3 s (drawn from the state
                             file's "button=1"; a finger on it then comes as a "d" on "menu" and opens the menu)
    and nowhere else (it is not the mouse while it is down). The fingers become the virtual pad: a button is
    down while a finger is on it; a trigger is pressed fully; a stick is floating (its centre where the finger
    landed, full tilt at half its size away); the D-pad takes the finger's direction from its centre (8 ways).
    The menu button opens the in-game menu. What is pressed, with each stick's knob and centre, goes into
    $XDG_RUNTIME_DIR/utdeck-input/touch-state (at most 60 times a second) for UTDeck's MangoHud to draw;
    "touch.on" next to it says the controls are on (Wine and MangoHud look for it).
    A real controller steps them aside (the maintainer's choice, 2026-12-03): while one is connected, the
    controls are off and the virtual pad is gone (run() removes it), so a game that reads one pad gets the real
    one; they come back when the last controller goes. set_aside() turns them off and on."""
    BUTTONS = {"a": "south", "b": "east", "x": "west", "y": "north", "lb": "tl", "rb": "tr",
               "back": "select", "start": "start"}
    TRIGGERS = {"lt": "z", "rt": "rz"}
    STICKS = {"ls": ("x", "y"), "rs": ("rx", "ry")}

    # 8.4's edit mode: Reset, Add key (8.6) and Done, drawn by MangoHud at the same places (pills, picture fractions)
    EDIT_BUTTONS = {"reset": (0.38, 0.5, 0.09), "addkey": (0.5, 0.5, 0.09), "done": (0.62, 0.5, 0.09)}

    def __init__(self, pad, path, on_menu, controls=True, conf=None):
        self.pad, self.on_menu = pad, on_menu
        self.button_until = 0.0     # the menu button shows until then, with the controls off
        self.default = load_layout(path)
        self.conf_path = conf       # the game's edits (stage 8.4): utdeck-touch.conf next to its utdeck-env
        self.conf = self.read_conf()
        self.editing = False
        self.edit_finger = None     # [id, target, fx0, fy0, dx, dy, moved]: the finger working the edit mode
        self.drag = None            # (name, cx, cy) while a control is dragged
        self.on_edit_done = None    # () -> None: edit mode ended (the helper lets the input go)
        self.controls = {}
        self.fingers = {}           # id -> {"ctl", "x0", "y0", "x", "y", "w", "h", "t"}
        self.menu_fingers = {}      # id -> [x0, y0, x, y, w, h]: fingers on the menu (Wine's "*")
        self.on_menu_tap = None     # (fx, fy) -> None: a tap on the menu
        self.menu_shown = lambda: False
        self.sent = {}              # (type, code) -> the value the pad has now
        self.state = None
        self.dirty = False
        self.next_write = 0.0
        self.sock_path = os.path.join(DIR, "touch")
        self.state_path = os.path.join(DIR, "touch-state")
        self.on_path = os.path.join(DIR, "touch.on")
        # stage 8.5: the trackpad's marker (its text the speed; Wine reads it when a gesture begins) and the cursor
        # Wine reports in trackpad mode ("p FX FY V", "v V"), drawn by MangoHud while the game shows a cursor; "r"
        # (a real pointer moved, the compositor draws the cursor) clears it until the next "p"
        self.trackpad_path = os.path.join(DIR, "touch.trackpad")
        self.trackpad = os.environ.get("UTDECK_TOUCH_MOUSE", "") == "trackpad"
        self.speed = trackpad_speed()
        self.cursor = None
        self.cursor_shown = True
        # stage 8.6: keys on screen. Key buttons are controls named "key:NAME" (the game's edits add them); the
        # on-screen keyboard is drawn from the state file ("kbkey=" lines) and its taps come as the menu's do
        # (every finger, while the input is held); the virtual keyboard exists only while it can type (above)
        self.kb_keys = keyboard_keys()
        self.kb_shown = False
        self.kb_pick = False        # the edit mode's "Add key": the key tapped becomes a button
        self.kb_latched = set()     # Shift, Ctrl and Alt tapped: held with the next key
        self.kb_fingers = {}        # finger id -> the keyboard key it is on (None: off the keys)
        self.keyboard = None        # the Keyboard while it exists
        self.kb_failed = False
        self.held_keys = set()      # the keys the key buttons hold down
        self.focus_path = os.environ.get("UTDECK_FOCUS_FILE", "")   # Wine's "in front" (patch 0015)
        self.in_front = not self.focus_path
        self.next_focus_look = 0.0
        self.on_keyboard_done = None    # () -> None: the keyboard was hidden (the helper lets the input go)
        # the game's working layout (the default with the game's edits), under a fixed name: Wine and MangoHud read
        # it (game-run.sh's UTDECK_TOUCH_LAYOUT), and so would the port's Xwayland, which serves every X11 game of
        # the session (port item P16, asked 2026-12-03)
        self.layout_copy = os.path.join(DIR, "touch.layout")
        self.rebuild()
        for f in (self.sock_path, self.state_path):
            try:
                os.unlink(f)
            except FileNotFoundError:
                pass
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.sock.bind(self.sock_path)
        self.sock.setblocking(False)
        self.aside = pad is None
        if not self.aside:
            open(self.on_path, "w").close()
        self.write_trackpad()
        self.update()
        if not controls:
            log("touch: no touch controls for this game; a tap shows the menu button (%s)" % path)
        else:
            log("touch: controls %s, %d from %s%s" % (
                "aside (a controller is connected)" if self.aside else "on", len(self.controls), path,
                "" if not self.conf["pos"] and not self.conf["hide"] and not self.conf["keys"] and
                self.conf["scale"] == 1.0 else
                ", with this game's edits (%d moved, %d hidden, %d keys, size %d %%)" % (
                    len(self.conf["pos"]), len(self.conf["hide"]), len(self.conf["keys"]),
                    round(self.conf["scale"] * 100))))
        log("touch: as mouse: %s" % ("trackpad (speed %s %%)" % self.speed if self.trackpad else "direct"))

    # --- stage 8.4: the game's edits and the working layout ---

    def read_conf(self):
        """The game's edits: "scale=1.0", "opacity=1.0", "pos=NAME CX CY", "hide=NAME" and "key=NAME" (8.6: a key
        button, the Linux key's name) lines."""
        conf = {"scale": 1.0, "opacity": 1.0, "pos": {}, "hide": set(), "keys": []}
        if not self.conf_path:
            return conf
        try:
            lines = open(self.conf_path).read().splitlines()
        except OSError:
            return conf
        for line in lines:
            key, _, value = line.strip().partition("=")
            try:
                if key in ("scale", "opacity"):
                    conf[key] = max(0.25, min(2.0, float(value)))
                elif key == "pos":
                    name, cx, cy = value.split()
                    conf["pos"][name] = (float(cx), float(cy))
                elif key == "hide":
                    conf["hide"].add(value.strip())
                elif key == "key" and (value.strip() in KEYCODES or value.strip() in MOUSECODES) and \
                        value.strip() not in conf["keys"] and \
                        len(conf["keys"]) < MAX_KEY_BUTTONS:
                    conf["keys"].append(value.strip())
            except ValueError:
                continue
        return conf

    def write_conf(self):
        if not self.conf_path:
            return
        c = self.conf
        lines = ["# UTDeck: this game's touch controls (stage 8.4), written by utdeck-input.py from the in-game menu",
                 "scale=%.2f" % c["scale"], "opacity=%.2f" % c["opacity"]]
        lines += ["pos=%s %.4f %.4f" % (n, x, y) for n, (x, y) in sorted(c["pos"].items())]
        lines += ["hide=%s" % n for n in sorted(c["hide"])]
        lines += ["key=%s" % n for n in c["keys"]]
        try:
            with open(self.conf_path + ".new", "w") as f:
                f.write("\n".join(lines) + "\n")
            os.replace(self.conf_path + ".new", self.conf_path)
        except OSError as e:
            log("touch: the game's edits not saved (%s)" % e)

    def rebuild(self):
        """The working layout: the default, each control where the game's edits put it, at the overall size,
        the hidden ones left out (kept in edit mode, where they are drawn faint), and written for Wine and
        MangoHud with the opacity ("@opacity X")."""
        c = self.conf
        controls = {}
        for name, d in self.default.items():
            if name in c["hide"] and not self.editing:
                continue
            e = dict(d)
            if name in c["pos"]:
                e["cx"], e["cy"] = c["pos"][name]
            e["size"] = d["size"] * c["scale"]
            controls[name] = e
        for key in c["keys"]:                        # 8.6: the game's key buttons
            name = "key:" + key
            cx, cy = c["pos"].get(name, (0.5, 0.3))
            controls[name] = {"shape": "pill", "cx": cx, "cy": cy, "size": 0.075 * c["scale"],
                              "label": button_label(key)}
        self.controls = controls
        out = ["# UTDeck: this game's touch layout (the default and its edits), written by utdeck-input.py",
               "@opacity %.2f" % c["opacity"]]
        out += ["%-5s %-6s %.4f %.4f %.4f %s" % (n, e["shape"], e["cx"], e["cy"], e["size"], e["label"])
                for n, e in controls.items()]
        try:
            with open(self.layout_copy + ".new", "w") as f:
                f.write("\n".join(out) + "\n")
            os.replace(self.layout_copy + ".new", self.layout_copy)
        except OSError as e:
            log("touch: working layout not written (%s)" % e)
        # fingers on controls that are gone or moved stay with their control until they lift
        self.fingers = {k: f for k, f in self.fingers.items() if f["ctl"] in self.controls}
        self.dirty = True

    def set_scale(self, percent):
        self.conf["scale"] = int(percent) / 100.0
        self.write_conf()
        self.rebuild()
        log("touch: controls size %s %%" % percent)

    def set_opacity(self, percent):
        self.conf["opacity"] = int(percent) / 100.0
        self.write_conf()
        self.rebuild()
        log("touch: controls opacity %s %%" % percent)

    def start_edit(self):
        self.editing = True
        self.fingers.clear()
        self.rebuild()
        self.update()
        log("touch: edit mode (drag to move, tap to hide or show, a key button: tap to remove; Reset, Add key, Done)")

    def end_edit(self):
        self.editing = False
        self.drag = self.edit_finger = None
        self.rebuild()
        self.update()
        log("touch: edit mode done (%d moved, %d hidden, %d key buttons)" % (
            len([n for n in self.conf["pos"] if not n.startswith("key:")]), len(self.conf["hide"]),
            len(self.conf["keys"])))
        if self.on_edit_done:
            self.on_edit_done()

    def hit(self, fx, fy, aspect, items):
        """Which of items {name: (shape, cx, cy, size)} a point (picture fractions) is on: the layout's rule."""
        for name, (shape, cx, cy, size) in items.items():
            dx, dy = (fx - cx) * aspect, fy - cy
            if shape == "round" and math.hypot(dx, dy) <= 0.6 * size or \
               shape == "pill" and abs(dx) <= 1.1 * size and abs(dy) <= 0.6 * size or \
               shape == "dpad" and abs(dx) <= 0.55 * size and abs(dy) <= 0.55 * size or \
               shape == "stick" and math.hypot(dx, dy) <= 0.75 * size:
                return name
        return None

    def edit_event(self, kind, fid, x, y, w, h):
        """A finger in edit mode: on Reset or Done, a tap does it; on a control, a drag moves it (its centre kept
        inside the picture, 3 % from the sides, 5 % from the top and bottom) and a tap hides or shows it (the menu
        button only moves)."""
        fx, fy, aspect = x / w, y / h, w / h
        if kind == "d":
            if self.edit_finger:
                return
            target = self.hit(fx, fy, aspect, {k: ("pill",) + v for k, v in self.EDIT_BUTTONS.items()}) or \
                self.hit(fx, fy, aspect, {n: (e["shape"], e["cx"], e["cy"], e["size"]) for n, e in self.controls.items()})
            dx = dy = 0.0
            if target in self.controls:
                dx, dy = self.controls[target]["cx"] - fx, self.controls[target]["cy"] - fy
            self.edit_finger = [fid, target, fx, fy, dx, dy, False]
            return
        f = self.edit_finger
        if not f or f[0] != fid:
            return
        _, target, fx0, fy0, dx, dy, moved = f
        if kind == "m":
            if not moved and math.hypot((fx - fx0) * aspect, fy - fy0) > 0.02:
                f[6] = moved = True
            if moved and target in self.controls:
                self.drag = (target, max(0.03, min(0.97, fx + dx)), max(0.05, min(0.95, fy + dy)))
                self.update()
            return
        # up
        self.edit_finger = None
        if target in self.controls:
            if moved and self.drag:
                self.conf["pos"][target] = self.drag[1:]
                log("touch: %s moved to %.3f %.3f" % (target, self.drag[1], self.drag[2]))
            elif not moved and target.startswith("key:"):   # 8.6: a key button goes (Add key brings it back)
                self.conf["keys"] = [k for k in self.conf["keys"] if k != target[4:]]
                self.conf["pos"].pop(target, None)
                log("touch: key button %s removed" % target[4:])
            elif not moved and target != "menu":
                if target in self.conf["hide"]:
                    self.conf["hide"].discard(target)
                else:
                    self.conf["hide"].add(target)
                log("touch: %s %s" % (target, "hidden" if target in self.conf["hide"] else "shown"))
            self.drag = None
            self.write_conf()
            self.rebuild()
            self.update()
        elif target == "reset" and not moved:
            self.conf["pos"].clear()
            self.conf["hide"].clear()
            self.conf["keys"] = []
            self.write_conf()
            self.rebuild()
            self.update()
            log("touch: layout reset (default positions, every control shown, no key buttons)")
        elif target == "addkey" and not moved:
            self.show_keyboard(pick=True)
        elif target == "done" and not moved:
            self.end_edit()

    # --- stage 8.6: keys on screen ---

    def show_keyboard(self, pick=False):
        self.kb_shown, self.kb_pick = True, pick
        self.kb_latched.clear()
        self.kb_fingers.clear()
        self.sync_keyboard()
        self.update()
        log("keyboard: shown%s" % (" (Add key: the key tapped becomes a button)" if pick else ""))

    def hide_keyboard(self):
        if self.keyboard:                            # what the keyboard holds goes up (not the key buttons' keys)
            for name in [n for n in self.kb_fingers.values() if n] + list(self.kb_latched):
                if name not in self.held_keys:
                    self.keyboard.key(name, 0)
        self.kb_shown = self.kb_pick = False
        self.kb_fingers.clear()
        self.kb_latched.clear()
        self.sync_keyboard()
        self.update()
        log("keyboard: hidden")
        if not self.editing and self.on_keyboard_done:
            self.on_keyboard_done()

    def sync_keyboard(self):
        """Makes or removes the virtual keyboard (Lomiri hides its own on-screen keyboard in every app while one
        exists): it is there only while the game is in front (Wine's focus file, looked at 4 times a second) and
        a key can be typed: the keyboard is shown to type, or a key button is on screen (not in edit mode)."""
        now = time.monotonic()
        if self.focus_path and now >= self.next_focus_look:
            self.next_focus_look = now + 0.25
            try:
                with open(self.focus_path) as f:
                    self.in_front = f.read().strip() == "1"
            except OSError:
                self.in_front = False
        typing = (self.kb_shown and not self.kb_pick) or \
            (not self.aside and not self.editing and any(n.startswith("key:") for n in self.controls))
        want = self.in_front and typing
        if want and not self.keyboard and not self.kb_failed:
            try:
                self.keyboard = Keyboard(mouse=True)
                log("keyboard: virtual keyboard up")
            except OSError as e:
                self.kb_failed = True
                log("keyboard: no virtual keyboard (%s)" % e)
            self.held_keys = set()
            self.update()
        elif not want and self.keyboard:
            self.keyboard.close()
            self.keyboard = None
            self.held_keys = set()
            log("keyboard: virtual keyboard down (%s)" % ("the game left the front" if not self.in_front else
                                                         "nothing to type"))

    def kb_event(self, kind, fid, x, y, w, h):
        """A finger while the keyboard shows: a key goes down when the finger lands on it and up when it lifts;
        Shift, Ctrl and Alt are tapped first and held with the next key; Hide closes the keyboard. With Add key
        the key tapped becomes a button instead."""
        fx, fy = x / w, y / h
        if kind == "d":
            key = next((k for k in self.kb_keys if k[3] <= fx < k[5] and k[4] <= fy < k[6]), None)
            name = key[0] if key else None
            self.kb_fingers[fid] = name
            if name in KEYCODES and name not in MODIFIERS + ("RIGHTSHIFT",) and not self.kb_pick and self.keyboard:
                for m in sorted(self.kb_latched):
                    self.keyboard.key(m, 1)
                self.keyboard.key(name, 1)
            self.update()
            return
        if kind != "u" or fid not in self.kb_fingers:
            return
        name = self.kb_fingers.pop(fid)
        if name == "HIDE":
            self.hide_keyboard()
        elif name and self.kb_pick:
            self.add_key(name)
        elif name:
            mod = "LEFTSHIFT" if name == "RIGHTSHIFT" else name
            if mod in MODIFIERS:
                self.kb_latched ^= {mod}
            else:
                if self.keyboard:
                    self.keyboard.key(name, 0)
                    for m in sorted(self.kb_latched):
                        self.keyboard.key(m, 0)
                self.kb_latched.clear()
        self.update()

    def add_key(self, name):
        """Add key's pick: the key becomes a button of the game's layout, placed in a free row above the middle."""
        self.kb_shown = self.kb_pick = False
        self.kb_fingers.clear()
        keys = self.conf["keys"]
        if name in keys:
            log("touch: key button %s is already there" % name)
        elif len(keys) >= MAX_KEY_BUTTONS:
            log("touch: key button %s not added (at most %d)" % (name, MAX_KEY_BUTTONS))
        else:
            n = len(keys)
            keys.append(name)
            self.conf["pos"]["key:" + name] = (0.30 + 0.10 * (n % 5), 0.33 + 0.09 * (n // 5 % 3))
            self.write_conf()
            self.rebuild()
            log("touch: key button %s added" % name)
        self.update()

    # --- stage 8.5: the trackpad ---

    def write_trackpad(self):
        """The marker Wine looks for: there with the speed in percent in trackpad mode, gone in direct mode."""
        if self.trackpad:
            tmp = self.trackpad_path + ".new"
            with open(tmp, "w") as f:
                f.write(self.speed + "\n")
            os.replace(tmp, self.trackpad_path)
        else:
            try:
                os.unlink(self.trackpad_path)
            except FileNotFoundError:
                pass

    def set_trackpad(self, on):
        self.trackpad = on
        self.write_trackpad()
        self.update()
        log("touch: as mouse: %s" % ("trackpad (speed %s %%)" % self.speed if on else "direct"))

    def set_speed(self, percent):
        if percent.isdigit() and 10 <= int(percent) <= 1000:
            self.speed = percent
            self.write_trackpad()

    def set_aside(self, aside, pad=None):
        """Off while a real controller is connected (pad None), on again with the new pad."""
        self.aside, self.pad = aside, pad
        self.fingers.clear()
        self.sent = {}
        if aside:
            try:
                os.unlink(self.on_path)
            except FileNotFoundError:
                pass
        else:
            open(self.on_path, "w").close()
        self.update()

    def fileno(self):
        return self.sock.fileno()

    def receive(self):
        while True:
            try:
                data = self.sock.recv(256)
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                return
            self.handle(data.decode(errors="replace"))

    def handle(self, msg):
        w = msg.split()
        try:
            if w[:1] == ["p"] and len(w) == 4:       # 8.5: the cursor's place in the picture, and whether it shows
                self.cursor = (float(w[1]), float(w[2]))
                self.cursor_shown = w[3] == "1"
                self.update()
                return
            if w[:1] == ["v"] and len(w) == 2:       # 8.5: the game showed or hid its cursor
                self.cursor_shown = w[1] == "1"
                self.update()
                return
            if w == ["r"]:                           # 8.5: a real pointer moved, the compositor draws the cursor
                self.cursor = None
                self.update()
                return
            # the menu holds the input: every finger is a touch on it; a tap (down and up without moving more
            # than 4 % of the picture's height) goes to the menu
            if w[:1] == ["d"] and len(w) == 7 and w[2] == "*":
                x, y, width, height = float(w[3]), float(w[4]), float(w[5]), float(w[6])
                if width > 0 and height > 0:
                    self.menu_fingers[int(w[1])] = [x, y, x, y, width, height]
                    if self.kb_shown and not self.menu_shown():
                        self.kb_event("d", int(w[1]), x, y, width, height)
                    elif self.editing and not self.menu_shown():
                        self.edit_event("d", int(w[1]), x, y, width, height)
                return
            if w[:1] in (["m"], ["u"]) and len(w) >= 2 and int(w[1]) in self.menu_fingers:
                f = self.menu_fingers[int(w[1])]
                if w[0] == "m" and len(w) == 4:
                    f[2], f[3] = float(w[2]), float(w[3])
                    if self.kb_shown and not self.menu_shown():
                        pass                         # a key stays down until its finger lifts
                    elif self.editing and not self.menu_shown():
                        self.edit_event("m", int(w[1]), f[2], f[3], f[4], f[5])
                elif w[0] == "u":
                    del self.menu_fingers[int(w[1])]
                    if self.kb_shown and not self.menu_shown():
                        self.kb_event("u", int(w[1]), f[2], f[3], f[4], f[5])
                    elif self.editing and not self.menu_shown():
                        self.edit_event("u", int(w[1]), f[2], f[3], f[4], f[5])
                    elif math.hypot(f[2] - f[0], f[3] - f[1]) / f[5] <= 0.04 and self.on_menu_tap:
                        self.on_menu_tap(f[0] / f[4], f[1] / f[5])
                return
            if w == ["c"]:
                self.menu_fingers.clear()
                if self.kb_fingers:                  # Lomiri took the touch: the keys go up, nothing is tapped
                    for name in self.kb_fingers.values():
                        if self.keyboard and name and name not in self.held_keys:
                            self.keyboard.key(name, 0)
                    self.kb_fingers.clear()
            if w[:1] == ["d"] and len(w) == 7 and w[2] in self.controls:
                fid, x, y, width, height = int(w[1]), float(w[3]), float(w[4]), float(w[5]), float(w[6])
                if width <= 0 or height <= 0:
                    return
                self.fingers[fid] = {"ctl": w[2], "x0": x, "y0": y, "x": x, "y": y, "w": width, "h": height,
                                     "t": time.monotonic()}
                if w[2] == "menu":
                    self.button_until = 0.0
                    self.on_menu()
            elif w[:1] == ["m"] and len(w) == 4 and int(w[1]) in self.fingers:
                f = self.fingers[int(w[1])]
                f["x"], f["y"] = float(w[2]), float(w[3])
            elif w[:1] == ["u"] and len(w) == 2:
                self.fingers.pop(int(w[1]), None)
            elif w == ["c"]:
                self.fingers.clear()
            elif w == ["s"]:
                self.button_until = time.monotonic() + 3.0
            else:
                return
        except ValueError:
            return
        if self.aside:                                # a finger sent just before the controls stepped aside
            self.fingers.clear()
        self.update()

    def update(self):
        want = {(EV_KEY, BUTTONS[b]): 0 for b in self.BUTTONS.values()}
        for axis in list(self.TRIGGERS.values()) + [a for pair in self.STICKS.values() for a in pair]:
            want[(EV_ABS, AXES[axis][0])] = 0
        for h in HATS.values():
            want[(EV_ABS, h)] = 0
        pressed, knobs, keys_want = [], {}, set()
        for f in sorted(self.fingers.values(), key=lambda f: f["t"]):
            name = f["ctl"]
            c = self.controls[name]
            if name in self.BUTTONS:
                want[(EV_KEY, BUTTONS[self.BUTTONS[name]])] = 1
                pressed.append(name)
            elif name in self.TRIGGERS:
                want[(EV_ABS, AXES[self.TRIGGERS[name]][0])] = 255
                pressed.append(name)
            elif name in self.STICKS and name not in knobs:
                r = c["size"] / 2
                nx, ny = (f["x"] - f["x0"]) / f["h"] / r, (f["y"] - f["y0"]) / f["h"] / r
                length = math.hypot(nx, ny)
                if length > 1:
                    nx, ny = nx / length, ny / length
                ax, ay = self.STICKS[name]
                want[(EV_ABS, AXES[ax][0])] = max(-32768, min(32767, int(round(nx * 32767))))
                want[(EV_ABS, AXES[ay][0])] = max(-32768, min(32767, int(round(ny * 32767))))
                knobs[name] = "%s=%.3f %.3f %.4f %.4f" % (name, nx, ny, f["x0"] / f["w"], f["y0"] / f["h"])
            elif name == "dpad" and name not in knobs:
                dx, dy = (f["x"] / f["w"] - c["cx"]) * f["w"] / f["h"], f["y"] / f["h"] - c["cy"]
                length = math.hypot(dx, dy)
                hx = hy = 0
                if length >= c["size"] * 0.1:        # sin(22.5 degrees): 8 equal sectors
                    hx = 1 if dx > 0.383 * length else -1 if dx < -0.383 * length else 0
                    hy = 1 if dy > 0.383 * length else -1 if dy < -0.383 * length else 0
                want[(EV_ABS, HATS["x"])], want[(EV_ABS, HATS["y"])] = hx, hy
                knobs[name] = "dpad=%d %d" % (hx, hy)
            elif name == "menu":
                pressed.append(name)
            elif name.startswith("key:"):            # 8.6: a key button holds its key
                pressed.append(name)
                keys_want.add(name[4:])
        if self.keyboard:
            for k in sorted(self.held_keys - keys_want):
                self.keyboard.key(k, 0)
            for k in sorted(keys_want - self.held_keys):
                self.keyboard.key(k, 1)
            self.held_keys = keys_want
        changed = False
        for key, value in want.items():
            if self.pad and self.sent.get(key) != value:
                self.pad.emit(key[0], key[1], value)
                self.sent[key] = value
                changed = True
        if changed:
            self.pad.sync()
        button = ["button=1"] if self.aside and time.monotonic() < self.button_until else []
        edit = []
        if self.editing:                             # 8.4: MangoHud draws every control, the hidden ones faint
            edit = ["edit=1", "hidden=" + " ".join(sorted(self.conf["hide"]))]
            if self.drag:
                edit.append("drag=%s %.4f %.4f" % self.drag)
        if self.trackpad and self.cursor_shown and self.cursor:   # 8.5: the cursor, in trackpad mode
            edit.append("cursor=%.4f %.4f" % self.cursor)
        kb = []
        if self.kb_shown:                            # 8.6: the keyboard, each key's place and label for MangoHud
            shift = "LEFTSHIFT" in self.kb_latched
            lit = {n for n in self.kb_fingers.values() if n} | self.kb_latched
            if shift:
                lit.add("RIGHTSHIFT")
            kb = ["kb=1", "kbtitle=" + ("Add key: tap the key for the new button" if self.kb_pick else "Keyboard"),
                  "kblit=" + " ".join(sorted(lit))]
            kb += ["kbkey=%s %.4f %.4f %.4f %.4f %s" % (n, x0, y0, x1, y1, sl if shift else l)
                   for n, l, sl, x0, y0, x1, y1 in self.kb_keys]
        state = "\n".join(["on=%d" % (not self.aside), "pressed=" + " ".join(pressed)] + button + edit + kb +
                          [knobs[k] for k in sorted(knobs)]) + "\n"
        if state != self.state:
            self.state, self.dirty = state, True

    def tick(self):
        """The menu button's 3 s: hidden again when they are over; returns how soon to look again."""
        if not self.button_until:
            return None
        left = self.button_until - time.monotonic()
        if left <= 0:
            self.button_until = 0.0
            self.update()
            return None
        return left

    def write_state(self):
        """The drawing's file, at most every 16 ms; returns how soon to look again (None: nothing waits)."""
        if not self.dirty:
            return None
        now = time.monotonic()
        if now < self.next_write:
            return self.next_write - now
        tmp = self.state_path + ".new"
        with open(tmp, "w") as f:
            f.write(self.state)
        os.replace(tmp, self.state_path)
        self.dirty, self.next_write = False, now + 0.016
        return None

    def close(self):
        self.fingers.clear()
        self.editing = False
        self.update()
        if self.keyboard:
            self.keyboard.close()
            self.keyboard = None
            log("keyboard: virtual keyboard down (the game ended)")
        self.sock.close()
        for f in (self.sock_path, self.state_path, self.on_path, self.layout_copy, self.trackpad_path):
            try:
                os.unlink(f)
            except OSError:
                pass


def command(pad, words):
    if words[:1] == ["btn"] and len(words) == 3 and words[1] in BUTTONS:
        pad.emit(EV_KEY, BUTTONS[words[1]], 1 if words[2] == "1" else 0)
    elif words[:1] == ["tap"] and len(words) == 2 and words[1] in BUTTONS:
        pad.emit(EV_KEY, BUTTONS[words[1]], 1); pad.sync(); time.sleep(0.1)
        pad.emit(EV_KEY, BUTTONS[words[1]], 0)
    elif words[:1] == ["abs"] and len(words) == 3 and words[1] in AXES:
        code, lo, hi = AXES[words[1]][:3]
        pad.emit(EV_ABS, code, max(lo, min(hi, int(words[2]))))
    elif words[:1] == ["hat"] and len(words) == 3 and words[1] in HATS:
        pad.emit(EV_ABS, HATS[words[1]], max(-1, min(1, int(words[2]))))
    else:
        log("unknown command: %s" % " ".join(words))
        return
    pad.sync()


MENU_FILE = os.path.join(DIR, "menu")
MENU_DEBUG = os.environ.get("UTDECK_MENU_DEBUG", "") == "1"    # log each move event while the menu is open
MENU_WORDS = {"open": "open", "close": "shut", "a": "a", "b": "close",
              "up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


def run(parent=None, want_pad=True, want_menu=False):
    pad = vib = None
    if want_pad and not os.access("/dev/uinput", os.W_OK):
        log("no virtual pad: /dev/uinput is not writable for this user (this phone's port keeps it closed)")
        want_pad = False
    if not want_pad and not want_menu:
        return 1
    os.makedirs(DIR, exist_ok=True)
    try:
        os.unlink(CMD)
    except FileNotFoundError:
        pass
    os.mkfifo(CMD, 0o600)
    cmd = os.open(CMD, os.O_RDONLY | os.O_NONBLOCK)
    keep = os.open(CMD, os.O_WRONLY)                 # so the pipe never reads end-of-file between writers
    layout = os.environ.get("UTDECK_TOUCH_LAYOUT", "")   # the touch controls (with the pad) or the menu button
    aside_marker = os.path.join(DIR, "pad.aside")
    menu = ctl = mi = touch = None
    if want_menu or layout:
        ctl = Controllers()             # the menu's Home button; the touch controls step aside for a real pad
        ctl.scan()
    if want_pad:
        vib = Vibrator()
        if layout and ctl.devs:
            open(aside_marker, "w").close()           # game-run.sh: no pad to wait for
            log("virtual pad not made: a controller is connected (%s), the touch controls step aside" %
                ", ".join(d["name"] for d in ctl.devs.values()))
        else:
            pad = Pad()
            log("virtual pad up: %s, %s (045e:028e)" % (NAME.decode(), pad.node()))
    if want_menu:
        menu, mi = Menu(MENU_FILE), MenuInput()
        log("menu: ready (%s); the controllers %s while it is open" % (
            ", ".join(l["label"] for l in menu.all_lines()),
            "taken" if ctl.take else "held by Wine, not taken"))
    back_at = None                      # when the touch controls come back after the last controller went
    aside_at = None                     # when they step aside for a controller just seen (a test delay)
    try:                                # UTDECK_TOUCH_ASIDE_DELAY (s, a test): wait that long before stepping
        aside_delay = float(os.environ.get("UTDECK_TOUCH_ASIDE_DELAY", "0"))   # aside, so that Wine sees the
    except ValueError:                  # real pad while the virtual one still has player 1
        aside_delay = 0.0
    user_off = [False]                  # the menu's "On-screen controls: Off" (Touch settings page)
    if layout:
        def open_menu():
            if menu and not menu.shown:
                menu_step(menu, ctl, "open")
        try:
            touch = Touch(pad, os.environ.get("UTDECK_TOUCH_DEFAULT", "") or layout, open_menu, controls=want_pad,
                          conf=os.environ.get("UTDECK_TOUCH_CONF", "") or None)
            if menu:
                touch.on_menu_tap = menu.tap
                touch.menu_shown = lambda: menu.shown
                menu.local["touch"] = lambda v: user_off.__setitem__(0, v == "off")
                # stage 8.4
                menu.set_now("tsize", str(round(touch.conf["scale"] * 100)))
                menu.set_now("topacity", str(round(touch.conf["opacity"] * 100)))
                menu.local["tsize"] = lambda v: touch.set_scale(v) or True
                # stage 8.5: the helper switches the trackpad itself; the hook keeps the choice for the game
                menu.local["mouse"] = lambda v: touch.set_trackpad(v == "trackpad")
                menu.local["tpspeed"] = lambda v: touch.set_speed(v)
                menu.local["topacity"] = lambda v: touch.set_opacity(v) or True

                def edit():
                    menu.close("Edit the controls")
                    touch.start_edit()
                menu.actions["tedit"] = edit

                def keyboard():                      # stage 8.6
                    menu.close("Keyboard")
                    touch.show_keyboard()
                menu.actions["kbd"] = keyboard
                # the edit mode and the keyboard keep the input held after the menu closed: every finger comes
                # to the helper (Wine's "*"), and the controllers stay with it
                menu.keep_hold = lambda: touch.editing or touch.kb_shown
                touch.on_edit_done = lambda: setattr(menu, "release_by", time.monotonic() + 5.0)
                touch.on_keyboard_done = lambda: setattr(menu, "release_by", time.monotonic() + 5.0)
        except OSError as e:
            log("touch: controls not started (%s)" % e)
    stop = []
    signal.signal(signal.SIGTERM, lambda *a: stop.append(1))
    signal.signal(signal.SIGINT, lambda *a: stop.append(1))
    pending = b""
    try:
        while not stop:
            if parent and not os.path.exists("/proc/%d" % parent):
                break
            if ctl:
                ctl.scan()
            if touch:
                touch.sync_keyboard()               # 8.6: the virtual keyboard only while it can type
            if touch and want_pad:
                if ctl.devs and pad and not user_off[0] and aside_delay > 0:
                    if aside_at is None:
                        aside_at = time.monotonic() + aside_delay
                        log("touch: a controller is connected; stepping aside in %.1f s (UTDECK_TOUCH_ASIDE_DELAY)"
                            % aside_delay)
                    ready_aside = time.monotonic() >= aside_at
                else:
                    ready_aside = True
                if (ctl.devs or user_off[0]) and pad and ready_aside:
                    aside_at = None
                    why = "turned off in the menu" if user_off[0] else \
                        "%s connected" % ", ".join(d["name"] for d in ctl.devs.values())
                    touch.set_aside(True)
                    if pad.motor_on and vib:
                        vib.vibrate(1)
                    pad.close()
                    pad = None
                    open(aside_marker, "w").close()
                    log("touch: %s: the touch controls step aside, virtual pad down" % why)
                elif not ctl.devs and not user_off[0] and not pad:
                    if back_at is None:
                        back_at = time.monotonic() + 1.0
                    elif time.monotonic() >= back_at:
                        back_at = None
                        try:
                            pad = Pad()
                            touch.set_aside(False, pad)
                            log("touch: no controller: the touch controls are back, virtual pad up (%s)" % pad.node())
                        except OSError as e:
                            log("touch: the virtual pad could not be made again (%s)" % e)
                        try:
                            os.unlink(aside_marker)
                        except FileNotFoundError:
                            pass
                else:
                    back_at = None
                    if not ctl.devs:
                        aside_at = None
            fds = [cmd] + ([pad.fd] if pad else []) + ([touch.fileno()] if touch else [])
            if ctl:
                fds += list(ctl.devs)
            waits = [w for w in ((touch.tick(), touch.write_state()) if touch else ()) if w is not None]
            wait = min(waits) if waits else None
            try:
                ready, _, _ = select.select(fds, [], [], 0.05 if wait is None else min(0.05, wait))
            except InterruptedError:
                continue
            if pad and pad.fd in ready:
                pad.handle_kernel_events(vib)
            if touch and touch.fileno() in ready:
                touch.receive()
            if ctl and not menu:                      # only watched for the touch controls: drained
                for fd in ready:
                    if fd in ctl.devs:
                        ctl.read(fd)
            if menu:
                for fd in ready:
                    if fd in ctl.devs:
                        d = ctl.devs[fd]
                        for etype, code, value in ctl.read(fd):
                            action = mi.event(d, etype, code, value)
                            if MENU_DEBUG and menu.shown and etype in (EV_KEY, EV_ABS) and \
                                    (etype == EV_KEY or code in (ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y)):
                                log("menu debug: %s %s %d -> %s" % ("key" if etype == EV_KEY else "abs",
                                                                   hex(code), value, action))
                            if action:
                                menu_step(menu, ctl, action)
                action = mi.repeat()
                if action and menu.shown:
                    menu_step(menu, ctl, action)
                menu.release_if_rest(ctl)
                menu.tick()
            if cmd in ready:
                pending += os.read(cmd, 4096)
                *lines, pending = pending.split(b"\n")
                for line in lines:
                    words = line.decode(errors="replace").split()
                    if words == ["quit"]:
                        stop.append(1)
                    elif words[:1] == ["menu"] and len(words) == 2 and words[1] in MENU_WORDS and menu:
                        menu_step(menu, ctl, MENU_WORDS[words[1]])
                    elif words[:1] == ["touch"] and touch:   # a test: the datagram Wine would send
                        touch.handle(" ".join(words[1:]))
                    elif words and pad:
                        command(pad, words)
                    elif words:
                        log("unknown command: %s" % " ".join(words))
            if pad:
                pad.drive_motor(vib)
    finally:
        if touch:
            touch.close()
        if pad:
            pad.close()
            log("virtual pad down")
        if menu:
            ctl.grab(False)
            for p in (menu.path, menu.hold):
                try:
                    os.unlink(p)
                except OSError:
                    pass
        if ctl:
            for fd in list(ctl.devs):
                ctl.drop(fd)
        try:
            os.unlink(aside_marker)
        except OSError:
            pass
        os.close(cmd); os.close(keep)
        try:
            os.unlink(CMD)
        except OSError:
            pass
    return 0


def send(words):
    try:
        fd = os.open(CMD, os.O_WRONLY | os.O_NONBLOCK)
    except OSError:
        print("no helper running (%s)" % CMD, file=sys.stderr)
        return 1
    os.write(fd, (" ".join(words) + "\n").encode())
    os.close(fd)
    return 0


def rumble_test(ms):
    """Plays a rumble on the pad as a game does: upload an FF_RUMBLE effect, play it, erase it."""
    node = None
    for block in open("/proc/bus/input/devices").read().split("\n\n"):
        if 'N: Name="%s"' % NAME.decode() in block:
            for line in block.splitlines():
                if line.startswith("H: Handlers="):
                    node = "/dev/input/" + [w for w in line.split("=", 1)[1].split() if w.startswith("event")][0]
    if not node:
        print("the virtual pad is not there", file=sys.stderr)
        return 1
    fd = os.open(node, os.O_RDWR)
    effect = bytearray(48)
    struct.pack_into("<Hh", effect, 0, FF_RUMBLE, -1)
    struct.pack_into("<H", effect, 10, ms)
    struct.pack_into("<HH", effect, 16, 0xc000, 0x8000)
    fcntl.ioctl(fd, EVIOCSFF, effect)
    fid = struct.unpack_from("<h", effect, 2)[0]
    os.write(fd, EVENT.pack(0, 0, EV_FF, fid, 1))
    time.sleep(ms / 1000.0 + 0.2)
    fcntl.ioctl(fd, _ioc(1, "E", 0x81, 4), fid)      # EVIOCRMFF
    os.close(fd)
    print("played effect %d for %d ms on %s" % (fid, ms, node))
    return 0


def menu_watch():
    """Prints the menu file each time it changes, and when it goes: a test of the menu without MangoHud."""
    last = None
    while True:
        try:
            st = os.stat(MENU_FILE)
            key = (st.st_ino, st.st_mtime_ns)
        except FileNotFoundError:
            key = None
        if key != last:
            last = key
            print(time.strftime("%H:%M:%S"), "menu closed" if key is None else "menu:", flush=True)
            if key is not None:
                try:
                    lines = open(MENU_FILE).read().splitlines()
                except FileNotFoundError:
                    continue
                sel = next((int(l[4:]) for l in lines if l.startswith("sel=")), -1)
                items = [l[5:] for l in lines if l.startswith("item=")]
                print("  " + next((l[6:] for l in lines if l.startswith("title=")), ""))
                for i, it in enumerate(items):
                    label, _, value = it.partition("|")
                    print("  %s %-40s %s" % (">" if i == sel else " ", label, value))
                print("  hold: %s" % ("yes" if os.path.exists(MENU_FILE + ".hold") else "no"), flush=True)
        time.sleep(0.1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"]:
        flags = {w for w in a[1:] if w in ("--pad", "--menu")}
        rest = [w for w in a[1:] if w not in flags]
        opts = dict(zip(rest[0::2], rest[1::2]))
        if "--log" in opts:
            sys.stdout = open(opts["--log"], "a", buffering=1)
            LOG_PREFIX = "input: "
        sys.exit(run(int(opts["--parent"]) if "--parent" in opts else None,
                     want_pad="--pad" in flags or not flags, want_menu="--menu" in flags))
    if a[:1] == ["menu-watch"]:
        try:
            menu_watch()
        except KeyboardInterrupt:
            pass
        sys.exit(0)
    if a[:1] == ["send"] and len(a) > 1:
        sys.exit(send(a[1:]))
    if a[:1] == ["rumble-test"]:
        sys.exit(rumble_test(int(a[1]) if len(a) > 1 else 500))
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    sys.exit(2)
