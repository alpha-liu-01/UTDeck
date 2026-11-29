#!/usr/bin/env python3
"""UTDeck stage 6.1 (F14): every frame of a run, from Wine's frame times (patch 0031, Proton's base
0027: UTDECK_FRAMETIMES, set by game-run.sh to the run's name + ".frametimes").

    frametimes.py RUN [--from S] [--to S] [--short]

RUN: the run's path without its extension (wine/games/steam-740130-232516), or one of its
.frametimes.<pid> files. Each process that draws writes its own file; the one with the most frames is
the game. --from and --to: only the frames between these seconds of the run (counted from its first
frame), for example to leave the loading out. --short: the summary lines only (game-run.sh adds them
to the run's .log).

What it gives: the frame rate; the frame times' median, the 1 % and 0.1 % longest frames (the time
from which the slowest 1 % or 0.1 % of the frames start, and the frame rate it stands for, the usual
"1 % low"); the worst frame; the hitches, a frame over twice the median of the 60 frames before it
(the per-second count in the .frames file only saw seconds whose longest frame was over twice their
mean); and the same per minute. A gap over 1 s (the game paused, a loading screen that draws nothing)
is counted on its own and left out of the rest.
"""
import array
import bisect
import glob
import os
import sys

GAP_US = 1_000_000
WINDOW = 60


def load(run):
    if ".frametimes." in os.path.basename(run):
        files = [run]
    else:
        files = glob.glob(glob.escape(run) + ".frametimes.*")
    if not files:
        sys.exit("no frame times for %s (a runtime without patch 0031, or a run that drew nothing)" % run)
    found = []
    for f in files:
        a = array.array("I")
        with open(f, "rb") as fh:
            data = fh.read()
        a.frombytes(data[: len(data) // 4 * 4])
        if sys.byteorder != "little":
            a.byteswap()
        found.append((len(a), f, a))
    found.sort(key=lambda x: -x[0])
    return found


def percentile_from(sorted_times, share):
    """The frame time from which the slowest `share` of the frames start."""
    if not sorted_times:
        return 0
    k = max(0, min(len(sorted_times) - 1, int(len(sorted_times) * (1 - share))))
    return sorted_times[k]


def fps(us):
    return 1e6 / us if us else 0


def main():
    args = sys.argv[1:]
    short = "--short" in args
    args = [a for a in args if a != "--short"]
    lo = hi = None
    if "--from" in args:
        i = args.index("--from"); lo = float(args[i + 1]); del args[i:i + 2]
    if "--to" in args:
        i = args.index("--to"); hi = float(args[i + 1]); del args[i:i + 2]
    if len(args) != 1:
        sys.exit(__doc__)
    found = load(args[0])
    count, path, times = found[0]
    pid = path.rsplit(".", 1)[-1]
    others = found[1:]

    t = 0  # microseconds since the first frame
    kept, gaps, gap_us = [], 0, 0
    window, ring = [], []
    hitches, per_min = 0, {}
    for dt in times:
        t += dt
        if lo is not None and t < lo * 1e6:
            continue
        if hi is not None and t > hi * 1e6:
            break
        if dt > GAP_US:
            gaps += 1
            gap_us += dt
            continue
        m = per_min.setdefault(int(t // 60e6), {"times": [], "hitches": 0})
        if len(window) == WINDOW and dt > 2 * window[WINDOW // 2]:
            hitches += 1
            m["hitches"] += 1
        kept.append(dt)
        m["times"].append(dt)
        bisect.insort(window, dt)
        ring.append(dt)
        if len(ring) > WINDOW:
            window.pop(bisect.bisect_left(window, ring.pop(0)))

    if not kept:
        sys.exit("no frames in that part of the run")
    span = sum(kept) / 1e6
    s = sorted(kept)
    p1, p01 = percentile_from(s, 0.01), percentile_from(s, 0.001)
    name = os.path.basename(path).split(".frametimes.")[0]
    part = "" if lo is None and hi is None else ", %s-%s s" % (lo if lo is not None else 0, hi if hi is not None else "end")
    print("frame times: %s%s, pid %s%s" % (name, part, pid,
          "" if not others else " (the process with the most frames; %d other(s): %s frames)" % (
              len(others), ", ".join(str(o[0]) for o in others))))
    print("  %.1f s, %d frames, %.1f fps on average" % (span, len(kept), len(kept) / span))
    print("  frame time: median %.1f ms; the 1 %% longest from %.1f ms (%.1f fps), the 0.1 %% from %.1f ms (%.1f fps); worst %.1f ms" % (
          s[len(s) // 2] / 1e3, p1 / 1e3, fps(p1), p01 / 1e3, fps(p01), s[-1] / 1e3))
    print("  hitches (a frame over twice the median of the %d before it): %d, %.1f a minute" % (
          WINDOW, hitches, hitches / (span / 60)))
    if gaps:
        print("  gaps over 1 s, left out: %d (%.1f s)" % (gaps, gap_us / 1e6))
    if short:
        return
    print("  per minute: minute, fps, median ms, 1 % longest from ms, hitches, worst ms")
    for k in sorted(per_min):
        mt = per_min[k]["times"]
        ms = sorted(mt)
        print("    %3d  %5.1f  %5.1f  %6.1f  %3d  %6.1f" % (
              k, len(mt) / (sum(mt) / 1e6), ms[len(ms) // 2] / 1e3, percentile_from(ms, 0.01) / 1e3,
              per_min[k]["hitches"], ms[-1] / 1e3))


if __name__ == "__main__":
    main()
