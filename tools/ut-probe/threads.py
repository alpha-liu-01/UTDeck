#!/usr/bin/env python3
"""UTDeck stage 6.1: where a running game's threads run, on any phone. Reads only.

    python3 -I threads.py [SECONDS] [TOP]      (defaults: 10 s, the 15 busiest threads)

The game is the one game-run.sh recorded in $XDG_RUNTIME_DIR/utdeck/game: every process with that
script's WINEPREFIX (the game's Wine processes and its wineserver; UTDeck's own helpers left out). Every 0.5 s it
reads each thread's CPU time and the core it last ran on, then prints:
- the cores grouped by size (the kernel's cpu_capacity, 1024 for the biggest; stone: 2 sizes, the
  Nothing Phone (1): 3, the OnePlus Ace 5: 4), with each group's mean load and clock;
- the GPU's mean busy share and clock (KGSL);
- for the busiest threads: the share of one core each used, the share of the samples it was seen on
  each core size, and its effective uclamp_min (the boost's floor, 0-1024, its own or its cgroup's).
Replaces threads.sh, which assumed stone's layout (big cores 6-7). Runs as phablet: it only reads
/proc and /sys, and sched_getattr on the user's own threads.
"""
import ctypes
import os
import struct
import sys
import time

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
TOP = int(sys.argv[2]) if len(sys.argv) > 2 else 15
STEP = 0.5
CPU = "/sys/devices/system/cpu"
KGSL = "/sys/class/kgsl/kgsl-3d0"
libc = ctypes.CDLL(None, use_errno=True)
TICK = os.sysconf("SC_CLK_TCK")


def read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def number(path):
    try:
        return int("".join(c for c in read(path) if c.isdigit() or c == "-"))
    except ValueError:
        return None


def clusters():
    """[(capacity, [cpus], cpufreq policy path)], smallest first."""
    groups = {}
    n = 0
    while os.path.isdir(f"{CPU}/cpu{n}"):
        cap = number(f"{CPU}/cpu{n}/cpu_capacity") or 0
        groups.setdefault(cap, []).append(n)
        n += 1
    out = []
    for cap in sorted(groups):
        cpus = groups[cap]
        out.append((cap, cpus, os.path.realpath(f"{CPU}/cpu{cpus[0]}/cpufreq")))
    return out


def environ(pid):
    try:
        with open(f"/proc/{pid}/environ", "rb") as f:
            return dict(x.split(b"=", 1) for x in f.read().split(b"\0") if b"=" in x)
    except OSError:
        return {}


def game_pids():
    """The processes of the recorded game-run.sh's Wine prefix (wineserver included).

    Not its descendants: Wine detaches the game's processes, and a launcher that is a subreaper
    (Steam's reaper) adopts them, so they are found by the WINEPREFIX in their environment.
    """
    state = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "utdeck", "game")
    root = read(state).split()
    if len(root) < 2:
        sys.exit("no game recorded in " + state)
    root = int(root[1])
    prefix = environ(root).get(b"WINEPREFIX")
    if not prefix:
        sys.exit(f"game-run.sh (pid {root}) has no WINEPREFIX")
    pids = [int(p) for p in os.listdir("/proc")
            if p.isdigit() and int(p) != root and environ(int(p)).get(b"WINEPREFIX") == prefix
            and read(f"/proc/{p}/comm") not in ("sh", "awk", "sleep", "python3")]
    return root, sorted(pids)


def process_name(pid):
    cmd = read(f"/proc/{pid}/cmdline").replace("\0", " ").strip()
    if ".exe" in cmd.lower():
        exe = cmd[:cmd.lower().index(".exe") + 4]
        return exe.replace("/", "\\").split("\\")[-1]
    return read(f"/proc/{pid}/comm")


def uclamp_min(tid):
    """The floor the scheduler applies (stage 6.2: a floor on the game's cgroup counts too, while the
    thread's own request stays 0), from /proc's sched file; the thread's own request where that file
    does not show it."""
    for line in (read(f"/proc/{tid}/sched") or "").splitlines():
        if line.startswith("effective uclamp.min"):
            try:
                return int(line.split(":")[1])
            except (IndexError, ValueError):
                break
    buf = ctypes.create_string_buffer(56)
    if libc.syscall(275, tid, buf, 56, 0) != 0:      # sched_getattr, aarch64
        return None
    return struct.unpack("=IIQiIQQQII", buf.raw)[8]


def sample(pids):
    """{tid: (pid, comm, cpu ticks, last cpu)}"""
    out = {}
    for pid in pids:
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for t in tids:
            stat = read(f"/proc/{pid}/task/{t}/stat")
            if not stat:
                continue
            name = stat[stat.index("(") + 1:stat.rindex(")")]
            f = stat.rsplit(")", 1)[1].split()
            out[int(t)] = (pid, name, int(f[11]) + int(f[12]), int(f[36]))
    return out


def cpu_times():
    t = {}
    for line in read("/proc/stat").splitlines():
        a = line.split()
        if a and a[0].startswith("cpu") and a[0] != "cpu":
            v = [int(x) for x in a[1:]]
            t[int(a[0][3:])] = (sum(v), v[3] + v[4])
    return t


def main():
    groups = clusters()
    size_of = {c: cap for cap, cpus, _ in groups for c in cpus}
    root, pids = game_pids()
    names = {p: process_name(p) for p in pids}
    print(f"game-run.sh pid {root}: {len(pids)} processes "
          f"({', '.join(sorted(set(names.values())))[:200]})")
    first, t0 = sample(pids), cpu_times()
    seen = {}                                   # tid -> {capacity: samples}
    clocks = {cap: [] for cap, _, _ in groups}
    gpu_busy, gpu_clock = [], []
    end = time.monotonic() + SECONDS
    while time.monotonic() < end:
        time.sleep(STEP)
        now = sample(pids)
        for tid, (pid, name, ticks, cpu) in now.items():
            prev = first.get(tid)
            # counted only when it ran since the last sample
            if prev is not None and ticks > prev[2]:
                d = seen.setdefault(tid, {})
                d[size_of.get(cpu, 0)] = d.get(size_of.get(cpu, 0), 0) + 1
        for tid, v in now.items():
            first.setdefault(tid, v)
        for cap, _, policy in groups:
            khz = number(f"{policy}/scaling_cur_freq")
            if khz:
                clocks[cap].append(khz // 1000)
        b, c = number(f"{KGSL}/gpu_busy_percentage"), number(f"{KGSL}/gpuclk")
        if b is not None:
            gpu_busy.append(b)
        if c:
            gpu_clock.append(c // 1000000)
        last = now
    t1 = cpu_times()
    print(f"over {SECONDS:g} s:")
    for cap, cpus, _ in groups:
        busy = [(t1[c][0] - t0[c][0], t1[c][1] - t0[c][1]) for c in cpus if c in t0 and c in t1]
        tot, idle = sum(b[0] for b in busy), sum(b[1] for b in busy)
        load = 100 * (tot - idle) / tot if tot else 0
        mhz = sum(clocks[cap]) // len(clocks[cap]) if clocks[cap] else 0
        print(f"  cores {cpus[0]}-{cpus[-1]} (size {cap}): {load:.0f} % busy, {mhz} MHz mean")
    if gpu_busy:
        print(f"  GPU: {sum(gpu_busy) / len(gpu_busy):.0f} % busy, "
              f"{sum(gpu_clock) // max(1, len(gpu_clock))} MHz mean")
    # each thread's CPU time over the run: from its first sample to its last
    rows = []
    for tid, (pid, name, ticks, _) in last.items():
        used = (ticks - first[tid][2]) / TICK / SECONDS * 100
        if used >= 1:
            rows.append((used, tid, pid, name))
    rows.sort(reverse=True)
    sizes = [cap for cap, _, _ in groups]
    print(f"  busiest threads (share of one core; where it ran, by core size {'/'.join(map(str, sizes))}; uclamp_min):")
    for used, tid, pid, name in rows[:TOP]:
        d = seen.get(tid, {})
        n = sum(d.values()) or 1
        where = " ".join(f"{100 * d.get(cap, 0) // n:>3}%" for cap in sizes)
        u = uclamp_min(tid)
        print(f"    {used:5.1f} %  [{where}]  uclamp {u if u is not None else '?':>4}  "
              f"{name[:16]:<16} in {names.get(pid, pid)}")
    print(f"  all the game's threads: {sum(r[0] for r in rows):.0f} % of one core")


main()
