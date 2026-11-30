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

The profiles (added 2026-11-28, UTDeck's stage 6.9): five thermal balance levels, one chosen per game in
UTDeck. 1 CPU max (today's rules: the GPU and the A720s give way first, the X4 last); 2 CPU (the X4 and
the A720s held at a middle step, the GPU first); 3 balanced (every device steps together); 4 GPU (the
A520s and A720s first, the X4 held at a middle step); 5 GPU max (the GPU last, the X4 first). The steps
and set points are the port's, checked against the vendor's values; the skin set point and the vendor's
own limits stay the same at every level (a level only changes which device gives way first). Why: in
UTDeck's baseline Stray ends held by the GPU, Tales of Arise by the X4 alone, Ys IX by the GPU and the
A720s at 499 MHz, so one order cannot suit all three.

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

Item 21. Updated 2026-11-29, when UTDeck's stage 6.4 measured fsync on Proton's base: on Need for Speed
Most Wanted (32-bit, the most wineserver load of 6.1's games) fsync took wineserver from 21-26 % of a
core to 1 % and the game from 38-39 to 60 fps on a cool phone. NTSync does the same work in the kernel,
with Windows' own rules, and both UTDeck bases can use it, so the maintainer chose to try it next and
compare it with fsync. *NTSync* = the kernel driver behind `/dev/ntsync` (Linux 6.14) that implements
Windows' events, mutexes and semaphores, so a Wine program waits on them without asking wineserver.

### What the port does

1. **The driver source.** Upstream's `drivers/misc/ntsync.c` and `include/uapi/linux/ntsync.h` from
   v6.18 (identical to v6.17), plus upstream fix `61611481f7b5` ("ntsync: reject wait ioctls with zero
   owner", four lines). Not needed on this kernel:
   - the timer change of the existing GKI backport below: this Halium kernel exports
     `schedule_hrtimeout_range_clock()` (`out/kernel/Module.symvers`), which stock GKI trims away;
   - upstream fix `180a232ea780` (time namespaces): it calls `do_timens_ktime_to_host()`, which this
     kernel does not export, and nothing on the phone runs Wine in a time namespace;
   - the later upstream changes (`kzalloc_obj`, `FD_PREPARE`): new kernel APIs only, no behaviour.
   The driver uses no scoped locking (`guard()`), so the hand rewrite item 21 expected is not needed.
2. **The build.** An external module, the same way as `hci_vhci.ko` (`tools/build-rootfs.sh`: `make
   -C kernel/sm8650 O=out/kernel M=... modules` with `clang-r563880c`), the `vermagic` checked against
   `out/kernel/include/config/kernel.release` (`6.1.175-halium-g401c752bf56d`), and signed with the
   build's own key (`out/kernel/certs/signing_key.pem`, `scripts/sign-file`). The kernel checks
   signatures but does not require them (`CONFIG_MODULE_SIG=y`, no `MODULE_SIG_FORCE`): unsigned, it
   still loads but marks the kernel tainted.
3. **The first load, by hand.** `insmod` after the phone has booted, only with the maintainer's OK at
   that moment, then: `/dev/ntsync` present as `crw-rw-rw-` (the driver sets mode 0666 itself since
   upstream `fa2e55811ae2`, so a udev rule is likely unnecessary: check), `dmesg` free of warnings, and
   the existing backport's `test/ntsync_test.py` passing. Then UTDeck's tests (below).
4. **Loading at every boot, only once proven.** A systemd unit after the session is up, never in early
   boot, with a guard: a marker written before `insmod`, removed after 60 s stable; a marker still
   there at the next boot means the last load crashed the phone, so that boot skips the module and
   switches it off. Why: the GKI backport below first loaded its module at boot and left its device in
   a boot loop that ended in a factory reset; its fixed version loads 15 s after boot with this guard.
5. **What UTDeck needs from the port:** only `/dev/ntsync`, readable and writable by phablet, and the
   module named `ntsync` (UTDeck's logs read `/sys/module/ntsync`). No D-Bus interface.

Risk: a bug in the driver is a kernel crash (the phone reboots), not damage; it touches no hardware
value. Until it has run games for a while, it stays loaded by hand.

### Existing backports (searched 2026-11-29)

- [The412Banner/ntsync-ayaneo-pocket-fit-g3gen3](https://github.com/The412Banner/ntsync-ayaneo-pocket-fit-g3gen3)
  (GPL-2.0, 2026-10): upstream 6.17 for a Snapdragon G3 Gen 3 handheld's stock Android 14 kernel
  (`6.1.75-android14-11`, GKI), built with clang against `android14-6.1-2024-05_r1`. The closest to
  this port: the same kernel family and architecture, tested with Proton 11 and a game (DiRT Showdown),
  with a test script. Its only change to upstream is the timer replacement, not needed here.
- [ActiumDev/debian-ntsync-dkms](https://github.com/ActiumDev/debian-ntsync-dkms) (GPL-2.0, 2025-03):
  upstream 6.14 as a DKMS package for Debian Bookworm (Linux 6.1, x86). Older driver, a desktop kernel.
- The AUR's `ntsync-dkms`: users report build failures on kernels before about 6.12.

### What UTDeck does (its stage 6.4)

- Proton's base already uses `/dev/ntsync` (its own copy of the header) and prefers it over fsync;
  `PROTON_NO_NTSYNC=1` turns it off. Hangover's base is rebuilt with `linux/ntsync.h` (the same v6.18
  header) and gets the same switch through a small Wine patch, as upstream Wine has none.
- `game-run.sh`: a per-game `UTDECK_NTSYNC=0` (ARMDeck saw NTSync hang Subnautica) and a log line naming
  the synchronization in use.
- Measured with `syncbench` and `wineserver-cost.sh` on NFSMW against fsync (stage 6.4's numbers), then
  on other games before NTSync is a default.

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

## P10. Playback breaks up while something records

Found 2026-11-28 in UTDeck's stage 6.1 (Need for Speed Most Wanted, `docs/ut-deck/stage6.1-measuring.md`
and `docs/lessons-learned.md` in UTDeck). Any program that records from the built-in mic while it plays
sound gets broken-up sound; UTDeck will not hide the mic from games, so the fix is the port's.

What was seen:
- The game plays one stream (Wine, `float32le 2ch 48000Hz`, to `sink.primary_output`) and records one
  the whole time (`s16le 1ch 11025Hz` from `source.primary_input`, its voice chat). The source then
  runs at `s16le 2ch 44100Hz`, while the sink runs at `s16le 2ch 48000Hz`, 21 ms latency.
- The game's playback buffer (`pactl list sink-inputs`, Buffer Latency, sampled 4 times a second for
  10 s): with the source running, mean 18.9 ms, lowest 0.2 ms, 10 of 40 samples under 2 ms (it runs
  dry about once a second); with `pactl suspend-source source.primary_input 1` while the game ran,
  mean 24.4 ms, lowest 9.2 ms, none under 2 ms. The maintainer heard the sound break up with the source
  running and play clean with it suspended.
- Not the CPU: Wine's DirectSound mixer used 0.6 % of a core and no game thread waited more than
  0.09 ms for one. PulseAudio's own main threads did wait as long for a core as they ran (8-14 %), on
  an A520 at 364 MHz during the game, and `droid-source-primary` used about 20 % of a core while
  recording (P2's placement may help; it did not cause this, since suspending the source alone fixed
  it).

Setup read from the phone: PulseAudio 16.1, `module-droid-card-30` (`pulseaudio-modules-droid-30`
14.2.109) with `voice_virtual_stream=true output_deep_buffer=false usb_devices=true`, loaded by
`module-droid-discover` from `%t/giuliac-touch.pa`; HAL `android.hardware.audio@7.1`,
`audio.primary.pineapple.so`; the vendor's `primary input` mixPort offers 8000 to 48000 Hz,
16-bit, mono or stereo.

To find out (in this order, each checked by the buffer test below):
1. The rates: the input opens at 44.1 kHz while the output is at 48 kHz. Whether opening the input at
   48 kHz (a droid card or PulseAudio rate setting, so the input resamples to what a program asks for
   in PulseAudio instead of in the HAL) keeps the output steady. 44.1 and 48 kHz are different clock
   families, and a codec that has to serve both at once may reconfigure or resample.
2. The HAL's input and output paths: what the HAL does when the input starts (its log, `logcat` over
   the HAL's own log if it has one, the mixer controls it changes, the use case it picks), and whether
   the output's period or buffer changes at that moment.
3. The droid module: how `module-droid-card` schedules the sink while its source runs (both are driven
   by the same HAL; a shared lock or a blocking read on the source would delay the sink's writes).

A test without a game (no account, no game needed):
- play: `paplay` of a 48 kHz stereo file, or `pacat` from `/dev/urandom` at a low volume through
  `--volume`;
- record at the same time: `parec --rate=11025 --channels=1 > /dev/null`;
- read the playing stream's Buffer Latency 40 times, 4 a second, with and without the `parec`, and
  with `pactl suspend-source source.primary_input 1`; the fix is right when the buffer stays above a
  few ms with the recording running, as it does with the source suspended.

Hardware safety: the fix is in timing and rates only. Volumes, gains, mixer paths and the speaker's
protection stay the vendor's; the test plays at a low volume.

Done in the port (2026-11-28, giuliac-ut commit `4f49be0`, its `docs/stage4-hardware.md` item 17): not
the rates or the HAL but the droid source, whose IO thread waited in the HAL's reads, so each record
latency query held PulseAudio's main thread for up to 20 ms. The patched `libdroid-source-30.so` reads
in a thread of its own (`droid-source-rd`). Checked from UTDeck on that image with NFSMW running: the
buffer test above gave mean 29.7 ms, lowest 13.0 ms, none under 2 ms, and the recording kept its full
rate.

## P11. Let a user's cgroups carry a CPU floor

Found 2026-11-29 in UTDeck's stage 6.2 (the boost as a floor on the game's own systemd scope, instead
of a `uclamp_min` per thread through `Boost1`). A cgroup's `cpu.uclamp.min` is capped by its parent's,
up to the root, and three groups above the user's own systemd have it at 0 and belong to root:

| Group | `cpu.uclamp.min` | owner |
| --- | --- | --- |
| `user.slice` | 0.00 | root |
| `user.slice/user-32011.slice` | 0.00 | root |
| `user.slice/user-32011.slice/user@32011.service` | 0.00 | root |

So a floor written in the game's scope (phablet may write it: `100` is taken and reads back `max`)
is never applied: a process started in it afterwards still has `effective uclamp.min 0` in
`/proc/<pid>/sched`. Asked: `max` in those three files (and in `user-<uid>.slice` and `user@<uid>.service`
as each user's are made: a boot service or a systemd drop-in, whichever the port prefers). That
only allows a floor below; it boosts nothing by itself, since a new group's own floor starts at 0, and
`cpu.uclamp.max` stays `max` as it is. Hardware safety: a floor only asks the governor for a higher
clock within the vendor's table and limits, as `Boost1` does today; the thermal service still lowers
the allowed maximum. Until then UTDeck keeps the per-thread boost through `Boost1`.

Done in the port (2026-11-29, giuliac-ut `5b4005f`, `user@.service.d/zz-giuliac-uclamp.conf`): the three
groups read `max` after boot, and a floor on a running game's scope reached all 168 threads in it
(UTDeck's `docs/ut-deck/stage6.2-game-cgroup.md`).

## A correction to the port's notes

Item 17's last paragraph names `steam-in-container.sh` as Steam's own launch path, not changed yet. That
script is ARMDeck's (the OnePlus 8 project, whose documents share UTDeck's repository), not UTDeck's.
Steam games on this phone start through UTDeck's `utdeck-compat` and `game-run.sh`, which already calls
`RequestCap`.
