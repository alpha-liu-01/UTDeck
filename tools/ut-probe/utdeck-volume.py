#!/usr/bin/env python3
"""UTDeck stage 7.5 (L14): a game's sound follows the phone's volume buttons, whatever role its streams carry.

    utdeck-volume.py PID [LOG]   while PID (game-run.sh) runs: every sound stream of a process in PID's
                                 group (its systemd scope or unit) whose media role is not "multimedia"
                                 gets the volume and the mute of the "multimedia" role, and follows them

On Ubuntu Touch the volume buttons (ayatana-indicator-sound) do not change the speaker's volume, which
stays at 100 %: they change the volume of the "multimedia" media role, which PulseAudio's stream-restore
gives every stream with that role. env.sh gives every game's connection that role (PULSE_PROP), which is
enough for Wine. Some libraries make their streams with a role of their own and win over it: OpenAL Soft
1.19.1, in Steam's Linux runtime, blanks the role on every stream (Goat Simulator's Linux build played at
a fixed 100 % that no button changed, 2026-12-03); SDL2 names its streams "game". This helper does what
stream-restore would do for them: it reads the role's volume and mute from stream-restore (the same
store the buttons write), sets them on those streams, and follows each change of the role and each new
stream. Streams with the role are left to PulseAudio. A stream is never set above 100 % (0 dB, where it
plays without this helper) nor above the role's own volume.

The buttons only reach the multimedia role while a stream with that role plays: with none, the sound
indicator turns them to the "alert" role (the ringtone's volume), which it did during Goat Simulator
(measured 2026-12-03: alert 40 % to 14 %, multimedia unchanged; a paused stream does not count, one that
plays does). So while this helper follows at least one stream, it plays one of its own with the role:
silence, 8 kHz mono, written in 2 s blocks.

Read and write through libpulse (the phone's, ARM64), no other program. Ends with PID, or when PulseAudio
goes away. A line in LOG for each stream it takes over.
"""
import ctypes
import os
import sys
import time
from ctypes import (CFUNCTYPE, POINTER, Structure, byref, c_char_p, c_int, c_uint8, c_uint32, c_uint64,
                    c_void_p)

ROLE = b"sink-input-by-media-role:multimedia"
NORM = 0x10000  # PA_VOLUME_NORM, 100 %

pid = int(sys.argv[1])
log_path = sys.argv[2] if len(sys.argv) > 2 else None


def log(line):
    if log_path:
        with open(log_path, "a") as f:
            f.write("volume: " + line + "\n")


def cgroup(p):
    try:
        with open("/proc/%s/cgroup" % p) as f:
            return f.read().strip()
    except OSError:
        return None


game_group = cgroup(pid)
if not game_group:
    sys.exit(0)

pa = ctypes.CDLL("libpulse.so.0")


class SampleSpec(Structure):
    _fields_ = [("format", c_int), ("rate", c_uint32), ("channels", c_uint8)]


class ChannelMap(Structure):
    _fields_ = [("channels", c_uint8), ("map", c_int * 32)]


class CVolume(Structure):
    _fields_ = [("channels", c_uint8), ("values", c_uint32 * 32)]


class SinkInputInfo(Structure):
    _fields_ = [("index", c_uint32), ("name", c_char_p), ("owner_module", c_uint32), ("client", c_uint32),
                ("sink", c_uint32), ("sample_spec", SampleSpec), ("channel_map", ChannelMap),
                ("volume", CVolume), ("buffer_usec", c_uint64), ("sink_usec", c_uint64),
                ("resample_method", c_char_p), ("driver", c_char_p), ("mute", c_int), ("proplist", c_void_p),
                ("corked", c_int), ("has_volume", c_int), ("volume_writable", c_int), ("format", c_void_p)]


class BufferAttr(Structure):
    _fields_ = [("maxlength", c_uint32), ("tlength", c_uint32), ("prebuf", c_uint32), ("minreq", c_uint32),
                ("fragsize", c_uint32)]


class RestoreInfo(Structure):
    _fields_ = [("name", c_char_p), ("channel_map", ChannelMap), ("volume", CVolume), ("device", c_char_p),
                ("mute", c_int)]


NotifyCb = CFUNCTYPE(None, c_void_p, c_void_p)
SubscribeCb = CFUNCTYPE(None, c_void_p, c_int, c_uint32, c_void_p)
SinkInputCb = CFUNCTYPE(None, c_void_p, POINTER(SinkInputInfo), c_int, c_void_p)
RestoreReadCb = CFUNCTYPE(None, c_void_p, POINTER(RestoreInfo), c_int, c_void_p)
SuccessCb = CFUNCTYPE(None, c_void_p, c_int, c_void_p)
WriteCb = CFUNCTYPE(None, c_void_p, ctypes.c_size_t, c_void_p)


def fn(name, res, *args):
    f = getattr(pa, name)
    f.restype = res
    f.argtypes = list(args)
    return f


mainloop_new = fn("pa_mainloop_new", c_void_p)
mainloop_get_api = fn("pa_mainloop_get_api", c_void_p, c_void_p)
mainloop_prepare = fn("pa_mainloop_prepare", c_int, c_void_p, c_int)
mainloop_poll = fn("pa_mainloop_poll", c_int, c_void_p)
mainloop_dispatch = fn("pa_mainloop_dispatch", c_int, c_void_p)
context_new = fn("pa_context_new", c_void_p, c_void_p, c_char_p)
context_connect = fn("pa_context_connect", c_int, c_void_p, c_char_p, c_int, c_void_p)
context_get_state = fn("pa_context_get_state", c_int, c_void_p)
context_set_subscribe_callback = fn("pa_context_set_subscribe_callback", None, c_void_p, SubscribeCb, c_void_p)
context_subscribe = fn("pa_context_subscribe", c_void_p, c_void_p, c_uint32, SuccessCb, c_void_p)
get_sink_input_list = fn("pa_context_get_sink_input_info_list", c_void_p, c_void_p, SinkInputCb, c_void_p)
get_sink_input = fn("pa_context_get_sink_input_info", c_void_p, c_void_p, c_uint32, SinkInputCb, c_void_p)
set_sink_input_volume = fn("pa_context_set_sink_input_volume", c_void_p, c_void_p, c_uint32, POINTER(CVolume),
                           SuccessCb, c_void_p)
set_sink_input_mute = fn("pa_context_set_sink_input_mute", c_void_p, c_void_p, c_uint32, c_int, SuccessCb, c_void_p)
operation_unref = fn("pa_operation_unref", None, c_void_p)
proplist_gets = fn("pa_proplist_gets", c_char_p, c_void_p, c_char_p)
restore_read = fn("pa_ext_stream_restore_read", c_void_p, c_void_p, RestoreReadCb, c_void_p)
restore_subscribe = fn("pa_ext_stream_restore_subscribe", c_void_p, c_void_p, c_int, SuccessCb, c_void_p)
restore_set_subscribe_cb = fn("pa_ext_stream_restore_set_subscribe_cb", None, c_void_p, NotifyCb, c_void_p)
proplist_new = fn("pa_proplist_new", c_void_p)
proplist_sets = fn("pa_proplist_sets", c_int, c_void_p, c_char_p, c_char_p)
proplist_free = fn("pa_proplist_free", None, c_void_p)
stream_new = fn("pa_stream_new_with_proplist", c_void_p, c_void_p, c_char_p, POINTER(SampleSpec), c_void_p, c_void_p)
stream_set_write_callback = fn("pa_stream_set_write_callback", None, c_void_p, WriteCb, c_void_p)
stream_connect_playback = fn("pa_stream_connect_playback", c_int, c_void_p, c_char_p, POINTER(BufferAttr), c_int,
                             c_void_p, c_void_p)
stream_write = fn("pa_stream_write", c_int, c_void_p, c_void_p, ctypes.c_size_t, c_void_p, ctypes.c_int64, c_int)
stream_disconnect = fn("pa_stream_disconnect", c_int, c_void_p)
stream_unref = fn("pa_stream_unref", None, c_void_p)

READY, FAILED, TERMINATED = 4, 5, 6
MASK_SINK_INPUT = 0x0004
FACILITY_MASK, FACILITY_SINK_INPUT = 0x000F, 0x0002
TYPE_MASK, TYPE_REMOVE = 0x0030, 0x0020

target = None      # (volume, mute) of the role, once read
taken = set()      # streams this helper follows
silence = None     # this helper's own stream with the role, while it follows any
RATE = 8000
zeros = ctypes.create_string_buffer(RATE * 2 * 2)   # 2 s of S16 mono


@WriteCb
def on_write(stream, nbytes, ud):
    while nbytes > 0:
        n = min(nbytes, len(zeros))
        stream_write(stream, zeros, n, None, 0, 0)
        nbytes -= n


def silence_on(ctx):
    global silence
    if silence:
        return
    props = proplist_new()
    proplist_sets(props, b"media.role", b"multimedia")
    proplist_sets(props, b"application.name", b"UTDeck volume role")
    spec = SampleSpec(3, RATE, 1)   # PA_SAMPLE_S16LE
    silence = stream_new(ctx, b"UTDeck: the volume buttons follow the game", byref(spec), None, props)
    proplist_free(props)
    if not silence:
        return
    stream_set_write_callback(silence, on_write, None)
    attr = BufferAttr(0xFFFFFFFF, len(zeros), 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF)
    if stream_connect_playback(silence, None, byref(attr), 0, None, None) < 0:
        stream_unref(silence)
        silence = None
        return
    log("playing silence with the multimedia role, so that the buttons set that role's volume")


def silence_off():
    global silence
    if silence:
        stream_disconnect(silence)
        stream_unref(silence)
        silence = None
        log("the game's streams are gone: the silence stopped")


def drop(op):
    if op:
        operation_unref(op)


@SuccessCb
def ignore(ctx, ok, ud):
    pass


def apply(ctx, info):
    """Give one stream the role's volume and mute, if it is the game's and lacks the role."""
    if target is None or not info.proplist or not info.has_volume or not info.volume_writable:
        return
    role = proplist_gets(info.proplist, b"media.role")
    if role == b"multimedia":
        return
    p = proplist_gets(info.proplist, b"application.process.id")
    if not p or not p.isdigit() or cgroup(p.decode()) != game_group:
        return
    vol, mute = target
    n = info.volume.channels
    silence_on(ctx)
    if info.index not in taken:
        taken.add(info.index)
        app = proplist_gets(info.proplist, b"application.name") or b"?"
        log("%s stream #%d (role %s) follows the multimedia volume (%d %%%s)" % (
            app.decode(errors="replace"), info.index, repr(role.decode(errors="replace")) if role else "none",
            round(vol * 100 / NORM), ", muted" if mute else ""))
    if n and any(info.volume.values[i] != vol for i in range(n)):
        cv = CVolume()
        cv.channels = n
        for i in range(n):
            cv.values[i] = vol
        drop(set_sink_input_volume(ctx, info.index, byref(cv), ignore, None))
    if bool(info.mute) != bool(mute):
        drop(set_sink_input_mute(ctx, info.index, 1 if mute else 0, ignore, None))


@SinkInputCb
def on_sink_input(ctx, info, eol, ud):
    if eol or not info:
        return
    apply(ctx, info.contents)


@RestoreReadCb
def on_restore(ctx, info, eol, ud):
    global target
    if eol:
        if target is not None:
            drop(get_sink_input_list(ctx, on_sink_input, None))
        return
    if not info or info.contents.name != ROLE:
        return
    r = info.contents
    n = r.volume.channels
    vol = sum(r.volume.values[i] for i in range(n)) // n if n else NORM
    target = (min(vol, NORM), bool(r.mute))


@NotifyCb
def on_restore_changed(ctx, ud):
    drop(restore_read(ctx, on_restore, None))


@SubscribeCb
def on_event(ctx, kind, index, ud):
    if kind & FACILITY_MASK != FACILITY_SINK_INPUT:
        return
    if kind & TYPE_MASK == TYPE_REMOVE:
        taken.discard(index)
        if not taken:
            silence_off()
    else:
        drop(get_sink_input(ctx, index, on_sink_input, None))


loop = mainloop_new()
ctx = context_new(mainloop_get_api(loop), b"UTDeck game volume")
if not ctx or context_connect(ctx, None, 0, None) < 0:
    sys.exit(0)
started = False
while True:
    try:
        os.kill(pid, 0)
    except OSError:
        break
    state = context_get_state(ctx)
    if state in (FAILED, TERMINATED):
        break
    if state == READY and not started:
        started = True
        context_set_subscribe_callback(ctx, on_event, None)
        drop(context_subscribe(ctx, MASK_SINK_INPUT, ignore, None))
        restore_set_subscribe_cb(ctx, on_restore_changed, None)
        drop(restore_subscribe(ctx, 1, ignore, None))
        drop(restore_read(ctx, on_restore, None))
    if mainloop_prepare(loop, 1000000) < 0 or mainloop_poll(loop) < 0 or mainloop_dispatch(loop) < 0:
        time.sleep(1)
silence_off()
