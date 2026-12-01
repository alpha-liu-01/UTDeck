#!/usr/bin/env python3
"""heap-types.py PID START [TOP] -- which kinds of objects fill a process's heap region (read-only).

Made for Lomiri's growing malloc arena (2026-11-30): C++ objects with virtual functions start with a
pointer to their class's vtable, which lives in a library's read-only data, so counting the 8-byte
words of a heap region that point into a library's read-only (non-executable) mappings shows which
classes the region is full of. Reads /proc/PID/mem from the mapping that starts at START (hex, e.g.
7ec0000000) to its end, as the same user. Prints only counts, library paths and file offsets, never
the memory's contents (Lomiri's memory can hold typed text). The offsets are turned into symbol names
on the PC, from copies of the same libraries. On the phone: python3 -I heap-types.py 1234 7ec0000000 40
"""
import bisect
import struct
import sys

pid, start = int(sys.argv[1]), int(sys.argv[2], 16)
top = int(sys.argv[3]) if len(sys.argv) > 3 else 40

region = None
targets = []   # (begin, end, file offset, path) of read-only, non-executable file mappings
for line in open('/proc/%d/maps' % pid):
    f = line.split()
    b, e = (int(x, 16) for x in f[0].split('-'))
    if b == start:
        region = (b, e)
    if len(f) >= 6 and f[5].startswith('/') and f[1][0] == 'r' and f[1][2] == '-' and '.so' in f[5] or \
            len(f) >= 6 and f[5].startswith('/usr/bin/') and f[1][0] == 'r' and f[1][2] == '-':
        targets.append((b, e, int(f[2], 16), f[5]))
if region is None:
    sys.exit('no mapping starts at %x' % start)
targets.sort()
begins = [t[0] for t in targets]

counts = {}
words = 0
with open('/proc/%d/mem' % pid, 'rb') as mem:
    pos = region[0]
    while pos < region[1]:
        n = min(1 << 20, region[1] - pos)
        try:
            mem.seek(pos)
            data = mem.read(n)
        except OSError:
            pos += 4096
            continue
        for (v,) in struct.iter_unpack('<Q', data[:len(data) // 8 * 8]):
            words += 1
            i = bisect.bisect_right(begins, v) - 1
            if i >= 0 and v < targets[i][1]:
                counts[v] = counts.get(v, 0) + 1
        pos += max(len(data), 4096)

print('# region %x-%x (%d MB), %d words, %d distinct library pointers' % (
    region[0], region[1], (region[1] - region[0]) >> 20, words, len(counts)))
for v, c in sorted(counts.items(), key=lambda kv: -kv[1])[:top]:
    i = bisect.bisect_right(begins, v) - 1
    b, e, off, path = targets[i]
    print('%d %s 0x%x' % (c, path, v - b + off))
