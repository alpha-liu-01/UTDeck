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
(a second A confirms; if the game is still there 10 s later the line becomes Force quit).
Values and choices come from the environment game-run.sh sets: UTDECK_MENU_TITLE, UTDECK_FPS_LIMIT and
UTDECK_MENU_FPS_CHOICES ("30 45 60 ..."), UTDECK_OVERLAY, UTDECK_THERMAL_LEVEL and UTDECK_MENU_LEVELS
("1:name,2:name,..."; no list, no line). A change runs UTDECK_MENU_HOOK with two words (fps 30, overlay
full, level 4, quit ask, quit force), which applies it and keeps it for the game; with no hook the change
is only logged.
"""
import errno
import fcntl
import os
import select
import signal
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

EV_SYN, EV_KEY, EV_ABS, EV_FF, EV_UINPUT = 0x00, 0x01, 0x03, 0x15, 0x0101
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
            self.devs[fd] = {"path": path, "name": name, "abs": absinfo, "grabbed": False}
            log("menu: controller %s (%s)" % (name, path))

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
        self.lines = [{"key": "resume", "label": "Resume"},
                      {"key": "fps", "label": "Frame limit", "choices": fps_choices,
                       "now": os.environ.get("UTDECK_FPS_LIMIT", "") or "off"},
                      {"key": "overlay", "label": "Overlay", "choices": self.OVERLAYS,
                       "now": os.environ.get("UTDECK_OVERLAY", "") or "off"}]
        if levels:
            self.lines.append({"key": "level", "label": "Performance level",
                               "choices": [("0", "Default")] + [(k, v) for k, v in levels],
                               "now": os.environ.get("UTDECK_THERMAL_LEVEL", "") or "0"})
        self.lines.append({"key": "quit", "label": "Quit the game"})
        for line in self.lines:                      # a value outside the list is shown as it is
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

    def write(self):
        out = ["title=" + self.title, "sel=%d" % self.sel]
        pending = False
        for line in self.lines:
            value = ""
            if "choices" in line:
                shown = line.get("pick", line["now"])
                value = dict(line["choices"]).get(shown, shown)
            label = line["label"]
            if line["key"] == "quit":
                if self.quit_state == "confirm":
                    label = "Quit the game: press A again"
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
        self.sel = 0
        if self.quit_state == "confirm":
            self.quit_state = None
        self.write()
        log("menu: open")

    def close(self):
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
        log("menu: closed")

    def release_if_rest(self, ctl):
        """After the menu closed: let the controllers go once they are at rest (at most 5 s later)."""
        if not self.holding or self.shown:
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

    def apply(self, key, value):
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
        for line in self.lines:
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
        elif key == "resume":
            self.close()
        elif key == "quit":
            if self.quit_state is None:
                self.quit_state = "confirm"
            elif self.quit_state == "confirm":
                self.quit_state = ("asked", time.monotonic())
                self.apply("quit", "ask")
            elif self.quit_state == "force":
                self.apply("quit", "force")
            self.write()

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
            if code == BTN_MODE:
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
    if action == "home":
        action = "close" if menu.shown else "open"
    if action == "open":
        menu.open(ctl)
    elif not menu.shown:
        return
    elif action == "close":
        menu.close()
    elif action == "a":
        menu.activate()
    elif isinstance(action, tuple):
        dx, dy = action
        if dy:
            menu.move(dy)
        elif dx:
            menu.change(dx)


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
MENU_WORDS = {"open": "open", "close": "close", "a": "a", "b": "close",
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
    if want_pad:
        vib = Vibrator()
        pad = Pad()
        log("virtual pad up: %s, %s (045e:028e)" % (NAME.decode(), pad.node()))
    menu = ctl = mi = None
    if want_menu:
        menu, ctl, mi = Menu(MENU_FILE), Controllers(), MenuInput()
        log("menu: ready (%s); the controllers %s while it is open" % (
            ", ".join(l["label"] for l in menu.lines),
            "taken" if ctl.take else "held by Wine, not taken"))
    stop = []
    signal.signal(signal.SIGTERM, lambda *a: stop.append(1))
    signal.signal(signal.SIGINT, lambda *a: stop.append(1))
    pending = b""
    try:
        while not stop:
            if parent and not os.path.exists("/proc/%d" % parent):
                break
            fds = [cmd] + ([pad.fd] if pad else [])
            if ctl:
                ctl.scan()
                fds += list(ctl.devs)
            try:
                ready, _, _ = select.select(fds, [], [], 0.05)
            except InterruptedError:
                continue
            if pad and pad.fd in ready:
                pad.handle_kernel_events(vib)
            if ctl:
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
                    elif words and pad:
                        command(pad, words)
                    elif words:
                        log("unknown command: %s" % " ".join(words))
            if pad:
                pad.drive_motor(vib)
    finally:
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
            for fd in list(ctl.devs):
                ctl.drop(fd)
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
