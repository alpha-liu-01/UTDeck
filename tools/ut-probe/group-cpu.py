#!/usr/bin/env python3
"""group-cpu.py [STEP] -- what takes the CPU while a game runs, by group (stage 6.6 step 1, 6.8's sampler cost).

Read-only, on the phone, started before the game through the user's systemd (systemd-run --user --collect
-u utdeck-watch-groups python3 -I /full/path/group-cpu.py 60 (a unit starts in the home folder), with XDG_RUNTIME_DIR and DBUS_SESSION_BUS_ADDRESS set
when started from adb), not from adb's shell: what adb starts lives in adbd.service, and systemd stops that
whole group when the USB cable comes out (a test with the phone unplugged lost its watchers). Waits for the
game's own cgroup (systemd scope utdeck-game-*, from utdeck-compat), then every STEP seconds (default 60) writes one
block to /tmp/utdeck-69/groups-<time>.log, in % of one core (100 = one core busy for the whole step):
- the whole phone's busy time (/proc/stat, all CPUs);
- each group's CPU time from its cgroup's cpu.stat: the game's scope split into Wine (the game) and
  game-run.sh's helpers (game-run.sh, the sensor sampler, utdeck-pause.py, utdeck-awake.py,
  utdeck-steamfocus.py, Steam's reaper), hidden Steam (utdeck-steam.service), its X screen
  (utdeck-xvfb.service), UTDeck's app, Lomiri, PulseAudio, then the other groups (user and system)
  that used the most, and what no group holds (kernel threads and interrupts);
- for those groups, where their threads ran: each thread's CPU time every 2 s given to the cluster
  (cpufreq policy) of the CPU it is on, as thread-load.py does for the game;
- each helper on its own; the sampler (awk) with the small processes it starts every 2 s (sleep, date,
  ps: their time comes back to it when they end, as its children's time);
- this tool's own cost.
At the end, the average of all steps but the first (loading). Each scope gets its own log, and
the next game is waited for (Steam runs a short scope of its own before the game); it ends after 30
minutes with no game. Prints no command lines, only process names.
"""
import glob, os, sys, time

STEP = float(sys.argv[1]) if len(sys.argv) > 1 else 60
SAMPLE = 2.0   # the cluster split's sampling: every 2 s costs this tool about 1 % of a core
HZ = os.sysconf('SC_CLK_TCK')
USER = glob.glob('/sys/fs/cgroup/user.slice/user-*.slice/user@*.service')
USER = USER[0] if USER else None
# Processes in the game's scope that are UTDeck's or Steam's, not the game's (Wine's are everything else).
HELPER_COMMS = {'sh', 'bash', 'dash', 'awk', 'mawk', 'gawk', 'python3', 'reaper', 'sleep', 'date', 'ps',
                'busctl', 'cat', 'timeout', 'systemd-run', 'utdeck-compat'}
WITH_CHILDREN = {'awk', 'mawk', 'gawk', 'python3'}   # their short children's time counts as theirs
NAMED = [('steam (hidden)', '/app.slice/utdeck-steam.service'),
         ("steam's X screen", '/app.slice/utdeck-xvfb.service'),
         ('UTDeck app', '/app.slice/lomiri-app-launch--application-click--utdeck'),
         ('lomiri', '/app.slice/lomiri-full-greeter.service'),
         ('pulseaudio', '/session.slice/pulseaudio.service')]


def clusters():
    out = []
    for p in sorted(glob.glob('/sys/devices/system/cpu/cpufreq/policy*'),
                    key=lambda p: int(p.rsplit('policy', 1)[1])):
        cpus = [int(c) for c in open(p + '/related_cpus').read().split()]
        out.append((os.path.basename(p), cpus))
    return out


def scope():
    found = glob.glob('/sys/fs/cgroup/user.slice/*/*/app.slice/utdeck-game-*.scope')
    return found[0] if found else None


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def usage(group):
    s = read(group + '/cpu.stat')
    if s:
        for line in s.splitlines():
            if line.startswith('usage_usec '):
                return int(line.split()[1])
    return None


def groups():
    """Every cgroup that holds processes, under the user's manager and system.slice: {path: usec}."""
    res = {}
    roots = ['/sys/fs/cgroup/user.slice', '/sys/fs/cgroup/system.slice', '/sys/fs/cgroup/init.scope']
    for r in roots:
        # the user's services are four levels down: user.slice/user-N.slice/user@N.service/app.slice/X
        for d, subdirs, _ in os.walk(r):
            if d.count('/') - r.count('/') >= 4:
                subdirs[:] = []
            if not (read(d + '/cgroup.procs') or '').strip():
                continue
            u = usage(d)
            if u is not None:
                res[d] = u
    return res


def busy():
    f = open('/proc/stat').readline().split()[1:]
    v = [int(x) for x in f]
    return sum(v) - v[3] - v[4]   # all but idle and iowait, in ticks


def pids(group):
    return [int(p) for p in (read(group + '/cgroup.procs') or '').split()]


def stat(path):
    s = read(path)
    if not s:
        return None
    name = s[s.index('(') + 1:s.rindex(')')]
    f = s[s.rindex(')') + 2:].split()
    # after the name, f[0] is field 3: utime 14, stime 15, cutime 16, cstime 17, processor 39
    return name, int(f[11]) + int(f[12]), int(f[13]) + int(f[14]), int(f[36])


def label_of(path, sc):
    if path == sc:
        return 'game scope'
    for label, part in NAMED:
        if part in path:
            return label
    return None


class Run:
    def __init__(self, sc, cl):
        self.sc, self.cl = sc, cl
        self.cpu_cluster = {c: name for name, cpus in cl for c in cpus}
        self.ticks = {}      # (pid, tid) -> last cpu ticks, for the cluster split
        self.proc = {}       # pid -> last (own, children) ticks, for the helpers
        self.split = {}      # label -> {cluster: ticks}
        self.helper = {}     # helper name -> ticks in this step
        self.sums = []       # per step: {row: % of a core}

    def tracked(self):
        """(label, pid) for the processes whose threads are placed on clusters."""
        out = []
        for pid in pids(self.sc):
            st = stat('/proc/%d/stat' % pid)
            if st:
                out.append(('helpers' if st[0] in HELPER_COMMS else 'game (Wine)', pid, st))
        for label, part in NAMED:
            for g in glob.glob(USER + part + '*') if USER else []:
                for pid in pids(g):
                    out.append((label, pid, None))
        return out

    def sample(self):
        for label, pid, st in self.tracked():
            for t in glob.glob('/proc/%d/task/*' % pid):
                ts = stat(t + '/stat')
                if not ts:
                    continue
                key = (pid, int(os.path.basename(t)))
                last = self.ticks.get(key)
                self.ticks[key] = ts[1]
                if last is not None and ts[1] > last:
                    c = self.cpu_cluster.get(ts[3], '?')
                    d = self.split.setdefault(label, {})
                    d[c] = d.get(c, 0) + ts[1] - last
            if label == 'helpers' and st:
                own, kids = st[1], (st[2] if st[0] in WITH_CHILDREN else 0)
                last = self.proc.get(pid)
                self.proc[pid] = (own, kids)
                if last is not None:
                    name = helper_name(pid, st[0])
                    self.helper[name] = self.helper.get(name, 0) + (own - last[0]) + (kids - last[1])


def helper_name(pid, comm):
    """A helper's name without its arguments: the script for sh and python3, else the process name."""
    a = (read('/proc/%d/cmdline' % pid) or '').split('\0')
    for w in a[1:3]:
        b = os.path.basename(w)
        if b.endswith('.py') or b.endswith('.sh') or b == 'utdeck-compat':
            return b
    if comm in ('awk', 'mawk', 'gawk'):
        return 'sampler (awk, with the small processes it starts)'
    return comm


def pct(ticks, secs):
    return 100.0 * ticks / HZ / secs


def main():
    """Each game scope gets its own log; after one ends, the next is waited for (Steam runs a short
    game-run.sh of its own, about 6 s, before the game itself). Ends after 30 minutes with no game."""
    os.makedirs('/tmp/utdeck-69', exist_ok=True)
    cl = clusters()
    idle = 0
    while idle < 1800:
        sc = scope()
        if not sc:
            time.sleep(2)
            idle += 2
            continue
        idle = 0
        with open('/tmp/utdeck-69/groups-%s.log' % time.strftime('%H%M%S'), 'w', buffering=1) as out:
            one_scope(sc, cl, out)
        while os.path.isdir(sc):
            time.sleep(1)


def one_scope(sc, cl, out):
    out.write('# %s, clusters %s, step %d s, %d cores\n' % (os.path.basename(sc),
              ' '.join('%s:%s' % (n, ','.join(map(str, c))) for n, c in cl), STEP, os.cpu_count()))
    run = Run(sc, cl)
    names = [n for n, _ in cl]
    while os.path.isdir(sc):
        t0, b0, g0, me0 = time.time(), busy(), groups(), stat('/proc/self/stat')
        run.split, run.helper = {}, {}
        run.sample()
        while time.time() - t0 < STEP and os.path.isdir(sc):
            time.sleep(SAMPLE)
            run.sample()
        secs = time.time() - t0
        b1, g1, me1 = busy(), groups(), stat('/proc/self/stat')
        if not os.path.isdir(sc) and secs < STEP / 2:
            break
        du = {g: (g1[g] - g0[g]) / 1e6 / secs * 100 for g in g1 if g in g0}
        rows = {}
        game_total = du.get(sc, 0.0)
        helpers = sum(run.helper.values())
        rows['game (Wine)'] = max(game_total - pct(helpers, secs), 0.0)
        rows['helpers'] = pct(helpers, secs)
        for label, part in NAMED:
            rows[label] = sum(v for g, v in du.items() if part in g)
        known = [g for g in du if g == sc or any(part in g for _, part in NAMED)]
        # leaf groups only, so a slice and its services are not counted twice
        leaves = [g for g in du if not any(o != g and o.startswith(g + '/') for o in du)]
        others = sorted(((du[g], g) for g in leaves if g not in known), reverse=True)
        all_groups = sum(du[g] for g in leaves)
        total = pct(b1 - b0, secs)
        rows['outside every group (kernel, interrupts)'] = max(total - all_groups, 0.0)
        rows['this tool'] = pct(me1[1] - me0[1], secs)
        run.sums.append(rows)
        out.write('%s step %.0f s: all CPUs %.0f %% (of one core)\n' % (time.strftime('%H:%M:%S'), secs, total))
        out.write('  %-42s %7s   %s\n' % ('group', '% core', ' '.join('%7s' % n for n in names)))
        for label in ['game (Wine)', 'helpers'] + [l for l, _ in NAMED]:
            sp = run.split.get(label, {})
            st = sum(sp.values())
            cells = ' '.join('%6.0f%%' % (100.0 * sp.get(n, 0) / st) if st else '      -' for n in names)
            out.write('  %-42s %7.1f   %s\n' % (label, rows[label], cells))
        for v, g in others[:6]:
            out.write('  %-42s %7.1f\n' % (os.path.basename(g)[:42], v))
        out.write('  %-42s %7.1f\n' % ('outside every group (kernel, interrupts)', rows['outside every group (kernel, interrupts)']))
        out.write('  helpers: %s\n' % (', '.join('%s %.2f' % (n, pct(v, secs))
                  for n, v in sorted(run.helper.items(), key=lambda x: -x[1])) or 'none seen'))
        out.write('  this tool: %.2f\n' % rows['this tool'])
    out.write('%s the game\'s scope ended\n' % time.strftime('%H:%M:%S'))
    if len(run.sums) > 1:
        rest = run.sums[1:]
        out.write('average of %d steps after the first (%% of one core): %s\n' % (len(rest), ', '.join(
            '%s %.1f' % (k, sum(r[k] for r in rest) / len(rest)) for k in rest[0])))




if __name__ == '__main__':
    main()
