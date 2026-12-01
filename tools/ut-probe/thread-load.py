#!/usr/bin/env python3
"""thread-load.py [EVERY [WINDOW]] [--audio] -- where a game's threads run and how busy they are (stage 6.9).

Read-only, on the phone, started before the game (python3 -I thread-load.py 60 10 &): waits for the
game's own cgroup (systemd scope utdeck-game-*, from game-run.sh), then every EVERY seconds (default
60) measures for WINDOW seconds (default 10) each thread's CPU time (/proc/<pid>/task/<tid>/stat), every
0.2 s, giving the time used since the last sample to the cluster of the CPU it is on. Prints one block per window to
/tmp/utdeck-69/threads-<time>.log: the busiest threads with their share of a core and of their time on
each CPU cluster (the cpufreq policies), then each cluster's total. Ends with the scope, or after 30
minutes with no game.

--audio (2026-11-30, short silences in Unreal Engine games' sound): also, for the whole game, to
/tmp/utdeck-69/audio-<time>.log, one line every 0.25 s with how full PulseAudio's buffer is for each of the
game's playback streams (`pactl list sink-inputs`, Buffer Latency, the streams whose process is in the
game's scope; LOW when one is under 5 ms, as Need for Speed's ran dry) and, for each of the game's audio
threads (names with audio, pulse or mixer in them, e.g. Unreal's AudioMixerRenderThread), the time it
waited for a core and the time it ran in those 0.25 s, and its longest wait in one 50 ms step, from
/proc/<pid>/task/<tid>/schedstat (read every 50 ms). A thread that waits long while the buffer runs low
had no core in time. Starts one pactl every 0.25 s.
"""
import glob, os, re, subprocess, sys, threading, time

AUDIO = '--audio' in sys.argv
ARGS = [a for a in sys.argv[1:] if a != '--audio']
EVERY = float(ARGS[0]) if len(ARGS) > 0 else 60
WINDOW = float(ARGS[1]) if len(ARGS) > 1 else 10
HZ = os.sysconf('SC_CLK_TCK')

def clusters():
    out = []
    for p in sorted(glob.glob('/sys/devices/system/cpu/cpufreq/policy*'),
                    key=lambda p: int(p.rsplit('policy', 1)[1])):
        cpus = [int(c) for c in open(p + '/related_cpus').read().split()]
        out.append((os.path.basename(p), cpus))
    return out

def scope():
    # utdeck-compat's scope (utdeck-game-<appid>-<pid>.scope), in the user's app.slice
    found = glob.glob('/sys/fs/cgroup/user.slice/*/*/app.slice/utdeck-game-*.scope')
    return found[0] if found else None

def threads(sc):
    """{tid: (name, cpu time in ticks, cpu now)} for every thread in the scope (and below it)."""
    res = {}
    for procs in glob.glob(sc + '/cgroup.procs') + glob.glob(sc + '/**/cgroup.procs', recursive=True):
        try:
            pids = open(procs).read().split()
        except OSError:
            continue
        for pid in pids:
            for t in glob.glob('/proc/%s/task/*' % pid):
                try:
                    s = open(t + '/stat').read()
                except OSError:
                    continue
                name = s[s.index('(') + 1:s.rindex(')')]
                f = s[s.rindex(')') + 2:].split()
                # after the name: field 3 is f[0]; utime 14, stime 15, processor 39
                res[int(os.path.basename(t))] = (name, int(f[11]) + int(f[12]), int(f[36]))
    return res

def window(sc, cl, out):
    """Each thread's CPU time over WINDOW s, split by cluster: every 0.2 s the time it used since the
    last sample goes to the cluster of the CPU it is on (or last ran on) now."""
    cpu_of = {c: name for name, cpus in cl for c in cpus}
    a = prev = threads(sc)
    t0 = time.time()
    where = {}
    while time.time() - t0 < WINDOW:
        time.sleep(0.2)
        now = threads(sc)
        for tid, (name, ticks, cpu) in now.items():
            if tid in prev and ticks > prev[tid][1]:
                k = cpu_of.get(cpu, '?')
                where.setdefault(tid, {}).setdefault(k, 0)
                where[tid][k] += ticks - prev[tid][1]
        prev = now
    wall = time.time() - t0
    rows = []
    for tid, (name, ticks, cpu) in prev.items():
        if tid in a:
            rows.append(((ticks - a[tid][1]) / HZ / wall * 100, tid, name, where.get(tid, {})))
    rows.sort(reverse=True)
    out.write('%s window %.1f s, %d threads\n' % (time.strftime('%H:%M:%S'), wall, len(rows)))
    per = {name: 0.0 for name, _ in cl}
    for busy, tid, name, w in rows:
        for k, v in w.items():
            if k in per:
                per[k] += v / HZ / wall * 100
    for busy, tid, name, w in rows[:12]:
        n = sum(w.values()) or 1
        share = ' '.join('%s %d%%' % (k, v * 100 // n) for k, v in sorted(w.items()))
        out.write('  %5.1f %%  %-16s %6d  %s\n' % (busy, name, tid, share))
    out.write('  per cluster (%% of one core, game threads only): %s; all threads %.0f %%\n' % (
        ', '.join('%s %.0f' % (k, v) for k, v in per.items()), sum(r[0] for r in rows)))
    out.flush()

AUDIO_NAME = re.compile(r'audio|pulse|mixer', re.I)

def scope_pids(sc):
    pids = set()
    for procs in glob.glob(sc + '/cgroup.procs') + glob.glob(sc + '/**/cgroup.procs', recursive=True):
        try:
            pids.update(open(procs).read().split())
        except OSError:
            pass
    return pids

def audio_threads(pids):
    """{(pid, tid): name} for the scope's threads whose name looks like audio."""
    res = {}
    for pid in pids:
        for t in glob.glob('/proc/%s/task/*' % pid):
            try:
                name = open(t + '/comm').read().strip()
            except OSError:
                continue
            if AUDIO_NAME.search(name):
                res[(pid, os.path.basename(t))] = name
    return res

def schedstat(pid, tid):
    """(time run, time waited for a core) in ns, or None."""
    try:
        f = open('/proc/%s/task/%s/schedstat' % (pid, tid)).read().split()
        return int(f[0]), int(f[1])
    except (OSError, IndexError, ValueError):
        return None

def buffers(pids, env):
    """[(stream index, buffer latency ms)] for the sink inputs whose process is in pids."""
    try:
        txt = subprocess.run(['pactl', 'list', 'sink-inputs'], capture_output=True, text=True,
                             timeout=2, env=env).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    res = []
    for block in txt.split('Sink Input #')[1:]:
        m = re.search(r'Buffer Latency: (\d+) usec', block)
        p = re.search(r'application\.process\.id = "(\d+)"', block)
        if m and p and p.group(1) in pids:
            res.append((block.split()[0], int(m.group(1)) / 1000))
    return res

def audio_watch(sc):
    """The --audio log, until the scope ends."""
    env = dict(os.environ)
    env.setdefault('XDG_RUNTIME_DIR', '/run/user/%d' % os.getuid())
    with open('/tmp/utdeck-69/audio-%s.log' % time.strftime('%H%M%S'), 'w') as out:
        out.write('# %s; every 0.25 s: time, the game\'s streams (index:buffer ms), then per audio thread '
                  'name/tid wait ms, run ms, longest wait in a 50 ms step\n' % os.path.basename(sc))
        pids, thr, last, seen = set(), {}, {}, 0
        while os.path.isdir(sc):
            if time.time() - seen > 5:    # new processes and threads
                pids = scope_pids(sc)
                thr = audio_threads(pids)
                seen = time.time()
            acc = {k: [0, 0, 0] for k in thr}    # wait, run, longest wait (ns)
            t0 = time.time()
            while time.time() - t0 < 0.25:
                for k in thr:
                    st = schedstat(*k)
                    if st is None:
                        continue
                    if k in last:
                        run, wait = st[0] - last[k][0], st[1] - last[k][1]
                        acc[k][0] += wait; acc[k][1] += run; acc[k][2] = max(acc[k][2], wait)
                    last[k] = st
                time.sleep(0.05)
            bufs = buffers(pids, env)
            low = any(b < 5 for _, b in bufs)
            out.write('%s %s %s | %s\n' % (
                time.strftime('%H:%M:%S') + ('%.2f' % (time.time() % 1))[1:],
                'LOW' if low else 'ok ',
                ' '.join('%s:%.1f' % b for b in bufs) or '-',
                ' '.join('%s/%s %.1f %.1f %.1f' % (thr[k][:15], k[1], a[0] / 1e6, a[1] / 1e6, a[2] / 1e6)
                         for k, a in acc.items())))
            out.flush()

def main():
    os.makedirs('/tmp/utdeck-69', exist_ok=True)
    cl = clusters()
    idle = 0
    while idle < 1800:
        sc = scope()
        if not sc:
            time.sleep(1); idle += 1
            continue
        idle = 0
        if AUDIO:
            threading.Thread(target=audio_watch, args=(sc,), daemon=True).start()
        with open('/tmp/utdeck-69/threads-%s.log' % time.strftime('%H%M%S'), 'w') as out:
            out.write('# %s, clusters %s\n' % (os.path.basename(sc), ' '.join(
                '%s:%s' % (n, ','.join(map(str, c))) for n, c in cl)))
            while os.path.isdir(sc):
                t = time.time()
                window(sc, cl, out)
                while os.path.isdir(sc) and time.time() - t < EVERY:
                    time.sleep(1)
            out.write('%s the game\'s scope ended\n' % time.strftime('%H:%M:%S'))
        time.sleep(1)    # the audio log's last line

main()
