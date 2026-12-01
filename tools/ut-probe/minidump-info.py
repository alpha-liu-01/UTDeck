#!/usr/bin/env python3
"""minidump-info.py FILE.dmp [DEPTH] -- what a Windows crash dump says about the crash (read-only).

Made for Ys IX's crashes (2026-12-01): the game writes a minidump (Windows' small crash dump format)
into its prefix's Temp/Ys9/ when it crashes, then ends with exit code 5 (0xC0000005, an access
violation, cut to 8 bits by Unix). A dump holds pieces of the game's memory (its threads' stacks),
which can hold account data, so it stays on the phone; this reads it there and prints only:
- the exception: its code, the address it happened at as module + offset, and for an access
  violation whether it was a read, a write or an execute, and the address it touched;
- the crashing thread's id and name, and its instruction and stack pointers as module + offset;
- a rough backtrace: the words on the crashing thread's stack that point into a loaded module, in
  stack order, as module + offset (some are stale values, not real return addresses);
- the modules, with their base address and size (where something happened).
Never the memory's contents. The offsets are turned into function names on the PC, from a copy of the
same module (the game's own files, or the runtime's). On the phone:
    python3 -I minidump-info.py "/path/to/1.1.4-20261201-004527-348-488.dmp" 30
"""
import struct
import sys

path = sys.argv[1]
depth = int(sys.argv[2]) if len(sys.argv) > 2 else 30
data = open(path, 'rb').read()

if data[:4] != b'MDMP':
    sys.exit('not a minidump')
n_streams, dir_rva = struct.unpack_from('<II', data, 8)
streams = {}
for i in range(n_streams):
    kind, size, rva = struct.unpack_from('<III', data, dir_rva + 12 * i)
    streams.setdefault(kind, (size, rva))


def utf16(rva):
    length = struct.unpack_from('<I', data, rva)[0]
    return data[rva + 4:rva + 4 + length].decode('utf-16-le', 'replace')


# Modules (stream 4): base, size, name
modules = []
if 4 in streams:
    _, rva = streams[4]
    count = struct.unpack_from('<I', data, rva)[0]
    for i in range(count):
        m = rva + 4 + 108 * i
        base, size = struct.unpack_from('<QI', data, m)
        name_rva = struct.unpack_from('<I', data, m + 20)[0]
        modules.append((base, size, utf16(name_rva).replace('\\', '/').rsplit('/', 1)[-1]))
modules.sort()


def where(addr):
    for base, size, name in modules:
        if base <= addr < base + size:
            return '%s+0x%x' % (name, addr - base)
    return None


# Thread names (stream 24)
names = {}
if 24 in streams:
    _, rva = streams[24]
    count = struct.unpack_from('<I', data, rva)[0]
    for i in range(count):
        tid, name_rva = struct.unpack_from('<IQ', data, rva + 4 + 12 * i)
        names[tid] = utf16(name_rva)

# Threads (stream 3): id -> (stack start, stack size, stack rva, context size, context rva)
threads = {}
if 3 in streams:
    _, rva = streams[3]
    count = struct.unpack_from('<I', data, rva)[0]
    for i in range(count):
        t = rva + 4 + 48 * i
        tid = struct.unpack_from('<I', data, t)[0]
        st_start, st_size, st_rva = struct.unpack_from('<QII', data, t + 24)
        ctx_size, ctx_rva = struct.unpack_from('<II', data, t + 40)
        threads[tid] = (st_start, st_size, st_rva, ctx_size, ctx_rva)

KINDS = {0: 'read', 1: 'write', 8: 'execute'}
if 6 not in streams:
    sys.exit('no exception in this dump')
_, rva = streams[6]
tid = struct.unpack_from('<I', data, rva)[0]
code, flags, _, addr, n_params = struct.unpack_from('<IIQQI', data, rva + 8)
params = struct.unpack_from('<%dQ' % min(n_params, 15), data, rva + 40)
ctx_size, ctx_rva = struct.unpack_from('<II', data, rva + 160)

print('# %s: %d modules, %d threads' % (path.rsplit('/', 1)[-1], len(modules), len(threads)))
line = 'exception 0x%08x at %s' % (code, where(addr) or '0x%x (in no module)' % addr)
if code == 0xC0000005 and len(params) >= 2:
    line += ', %s of address 0x%x%s' % (KINDS.get(params[0], 'access %d' % params[0]), params[1],
                                         ' (%s)' % where(params[1]) if where(params[1]) else '')
print(line)
print('thread %d "%s"' % (tid, names.get(tid, '')))

# The crashing thread's context: x86-64 (CONTEXT, 1232 bytes: Rsp at 0x98, Rip at 0xF8)
rsp = None
if ctx_size >= 0x100:
    rsp, rip = struct.unpack_from('<Q', data, ctx_rva + 0x98)[0], struct.unpack_from('<Q', data, ctx_rva + 0xF8)[0]
    print('rip %s, rsp 0x%x' % (where(rip) or '0x%x' % rip, rsp))
else:
    print('context: %d bytes (not x86-64)' % ctx_size)

# Backtrace: module pointers on the stack from rsp up
if tid in threads:
    st_start, st_size, st_rva, _, _ = threads[tid]
    off = 0 if rsp is None or not st_start <= rsp < st_start + st_size else (rsp - st_start) & ~7
    found = 0
    print('stack (words pointing into a module, from the stack pointer up):')
    while off + 8 <= st_size and found < depth:
        v = struct.unpack_from('<Q', data, st_rva + off)[0]
        w = where(v)
        if w:
            print('  +0x%04x %s' % (off, w))
            found += 1
        off += 8

print('modules:')
for base, size, name in modules:
    print('  0x%012x %8d KB %s' % (base, size // 1024, name))
