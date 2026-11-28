# For giuliac-ut: what UTDeck's stage 6 leaves to the port

Written 2026-11-28 in UTDeck's repository, to be copied into giuliac-ut. UTDeck's side of the same
work is UTDeck's `docs/ut-deck/stage6-roadmap.md`; the numbers here come from the port's own stage 3
notes (`docs/stage3-display-performance.md`) and from the phone (read-only, 2026-11-28).

Each item is something only the port can do: vendor services, the kernel, Mir and Lomiri, the vendor's
values. UTDeck asks for them through interfaces in its own namespace and never names a phone, as with
`DisplayTiming1` and `Boost1`.

## P1. A "game in front" interface: `io.github.alphaliu01.utdeck.Performance1`

What Android's performance HAL does for a game, which nothing does here (port item 12):
- `sched_fmax_cap` is `1804800 2707200 2707200 2147483647` until a hint lifts it: the A520s at 1.8 of
  2.27 GHz, both A720 clusters at 2.7 of 3.15 and 2.96 GHz (the vendor's
  `init.kernel.post_boot-pineapple_default_2_3_2_1.sh`, a resource of `perf2-hal`'s
  `commonresourceconfigs.xml`);
- `core_ctl` parks cpu 5-6 and cpu 7 at idle (`min_cpus` 0), so a game can start on five cores;
- the thermal order (item 23): the X4 last suits a translated game; another program may want another.

Proposed: one call when a game comes to the front and one when it leaves (or its process ends, as
`RequestCap` holds by pid), with a profile name ("translated game"). The service sends the vendor's own
hints (the perf HAL's hint IDs for a game, as Android does) rather than writing the files, so the vendor
values stay the vendor's. Lifting the cap is a vendor value: the maintainer's OK first (port item 12's
open question). UTDeck calls it from `game-run.sh` when the service exists.

## P2. The system's own work off the cores a game needs

Port item 12: Lomiri's render thread, USC (`Mir/Comp`), the vendor's composer HAL, PulseAudio and 59 %
of all interrupts sit partly on cpu 0-1; the Android side's `top-app` and `foreground` cpusets are
empty. Which cores each of them should use (the A520s for audio and interrupts, the A720s for the
compositor and composer, so a frame's path is never on a 379-capacity core) is the port's, judged by
item 17's swap-to-commit latency on a cool phone. UTDeck's stage 6.6 places the game and UTDeck's own
helpers. P1 is best in place before UTDeck's 6.6, since lifted caps and unparked cores change what
that tuning measures.

## P3. The GPU governor

Port item 6, measured in item 23's run: `msm-adreno-tz` holds 310 to 578 MHz at 70 to 83 % busy with
all 12 levels allowed. Its own tunables only (as stone's `mod_percent`), never the frequency table.

## P4. The frame's way to the panel

Lomiri commits about 19.5 ms (plus or minus 3) after a frame is handed over (item 17): two refreshes of
latency, and its spread is what keeps 40 fps on 120 Hz a few percent uneven. Stone's present-fence fix
(item 2) and a direct display plane for a fullscreen game (item 18, step 2) are the port's. UTDeck's
limiter and phase search already adapt to whatever the latency is.

## P5. NTSync

Item 21, as planned there: the module built outside the kernel tree, `/dev/ntsync` for phablet by a udev
rule. UTDeck's stage 6.4 builds both runtimes with `linux/ntsync.h`, so they use it by themselves, and
measures it.

## P6. Q-Sync's frame-driven mode for power

Item 18: with config 3, Q-Sync mode 3 and the 30 Hz minimum, the panel refreshes once per frame (about
45 times a second for a 47 fps game instead of 120). It does not make frames even on this panel, but it
may lower the power during games. If it measures lower, `RequestCap` (or P1) can use it while a game
holds the panel.

## P7. X11 with the GPU

Items 19 and 20: Xwayland with libhybris glamor, then OpenGL inside X11 programs. Hidden Steam's
interface is drawn by llvmpipe on Xvfb today; how UTDeck would use Xwayland for it (Steam must stay
invisible) is decided once item 19 runs.

## P8. Pads

Item 12 step 2, still open: `hidraw` and `/dev/input/*` permissions with a pad connected (Steam Input and
SDL read `hidraw`).

## P9. Smaller items, only if a measurement asks for them

- Proton's userfaultfd write watches need `UFFD_FEATURE_WP_ASYNC` (Linux 6.7); 6.1 lacks it, so Proton's
  Wine falls back to its older write watches. A kernel backport is not worth its risk unless a game
  shows the cost.
- A root path for `process_madvise(MADV_PAGEOUT)` (the replacement for `/proc/<pid>/reclaim`, which this
  kernel lacks): only if UTDeck's stage 6.2 (Steam in a cgroup of its own, `memory.reclaim`) does not
  work out.

## A correction to the port's notes

Item 17's last paragraph names `steam-in-container.sh` as Steam's own launch path, not changed yet. That
script is ARMDeck's (the OnePlus 8 project, whose documents share UTDeck's repository), not UTDeck's.
Steam games on this phone start through UTDeck's `utdeck-compat` and `game-run.sh`, which already calls
`RequestCap`.
