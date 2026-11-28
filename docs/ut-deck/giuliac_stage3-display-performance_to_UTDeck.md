# Stage 3: display, performance and UTDeck

Started 2026-11-27, after stage 4's hardware items ([stage4-hardware.md](stage4-hardware.md)).
Nothing in this document has been run on the phone yet, apart from the read-only checks in "Where
it stands". As in every stage, each write waits for the maintainer's OK at that moment (roadmap D7).

Scope (the maintainer, 2026-11-27): this stage does **everything in
[stage6-new-phone.md](stage6-new-phone.md)**. That file was copied from UTDeck's repository, and its
"stage 6" is UTDeck's numbering, not this port's: all of it is done here, together with the
roadmap's own stage 3 (the display) and the performance work moved here from stage 4 (thermal
profiles). The roadmap's stage 6 is merged into this one. Where code lives in UTDeck's or
dolphin-ut's repository rather than this one, the item says so; the work is still this stage's.

Goal: the display as on Android (120 Hz pacing, the 60/90/120 Hz switch, the camera cutout); the
GPU, CPU and thermal behaviour under load; UTDeck running here (Turnip on the Adreno 750, Wine and
DXVK, a Direct3D 11 game measured), dolphin-ut running here; the display following games (the
refresh rate by frame cap, then Q-Sync); X11 drawn with the GPU; and two new ideas evaluated
(NTSync, an NPU upscaler).

Rules (roadmap D7, UTDeck's `CLAUDE.md`): live tests first, fixes into the repository after;
hardware values stay at the vendor's (GPU and CPU frequency tables, thermal limits, panel timings
and voltages, the device tree). Stage 4's item 13 is the one recorded exception
(`vblankoffdelay`), made on a measurement.

Done when:
1. the panel switches 60/90/120 Hz from System Settings, Lomiri scrolls at the panel's rate, and
   the cutout is set;
2. the vendor's thermal profiles can be chosen;
3. Turnip runs on the Adreno 750 over KGSL and presents to Lomiri; UTDeck's runtime and app are
   installed and a Direct3D 11 game is measured with the overlay against the Nothing Phone (1)'s
   numbers; dolphin-ut runs;
4. the refresh rate follows a game's frame cap (level 1), and Q-Sync works in a game or has a
   recorded reason (level 2);
5. X11 is drawn with the GPU (Xwayland with libhybris glamor), and OpenGL inside X11 programs has
   a result or a recorded reason;
6. NTSync and the NPU upscaler each have a recorded decision, with numbers where they were tried.

## Terms used here

The terms of [stage6-new-phone.md](stage6-new-phone.md) (Halium, HAL, GKI, KMI, KGSL, Turnip, zink,
composer, VRR, Q-Sync, Xwayland, glamor, GBM, DRI3) apply. A few more:
- *vsync* = the panel's once-per-refresh signal; *vblank* = the kernel's name for it. *Present
  fence* = a marker the composer signals when a frame is on the panel.
- *governor* = the kernel code that picks a clock frequency from the load (`walt` for the CPUs here,
  `msm-adreno-tz` for the GPU).
- *thermal-engine* = Qualcomm's daemon that lowers clocks as parts heat up, by rules from the
  vendor's configuration; a *thermal profile* is a set of those rules (Android picks one per mode,
  for example a game mode).
- *perf HAL* = Qualcomm's (and OnePlus's) service that raises clock floors for a moment when
  Android says something happens (a touch, an app start).
- *UBWC* = Qualcomm's compressed buffer layout; a reader that expects plain (linear) pixels sees
  garbage in it.
- *android_wlegl* = libhybris' Wayland protocol for sharing Android graphics buffers between a
  client and Lomiri; UTDeck's Turnip patch presents through it.
- *LFC* = low frame rate compensation: below the panel's VRR minimum, each frame is shown twice.
- *NTSync* = a kernel driver (`/dev/ntsync`, Linux 6.14) that implements Windows' synchronization
  objects (events, mutexes, semaphores) in the kernel, so Wine does not ask its server for each
  wait. *fsync* is the older way, built on the `futex_waitv` system call (Linux 5.16).
- *wineserver round trip* = a request from a game to Wine's server process and its reply.
- *NPU* = the neural processing unit; on Snapdragon it is the Hexagon processor's tensor part
  (HTP, version 75 on the 8 Gen 3), reached through FastRPC (calls from Linux into the DSP).
  *QNN* = Qualcomm's AI Engine Direct runtime, which runs neural networks on it.
- *FSR 4* = AMD's upscaler with a neural network: the game renders at a lower resolution, the
  network rebuilds the full one. *OptiScaler* = a tool that swaps a game's upscaler (DLSS, FSR 2/3,
  XeSS) for another.

## Where it stands (2026-11-27)

Read-only, on the running port:

| Area | State |
| --- | --- |
| Lomiri | on the panel with touch, GPU acceleration, rotation, brightness, screen off and on (stage 2) |
| Network shell | ssh over Wi-Fi from the first boot (stage 2); Wi-Fi stays up with the screen off (stage 4, item 11) |
| Refresh rate | 120 Hz (`1264x2780x120cmd`, a command mode panel); 60 and 90 offered by the panel; no switch |
| Camera cutout | not set: [OP5D2BL1.yaml](../overlay/system/etc/deviceinfo/devices/OP5D2BL1.yaml) says "set in stage 3" |
| Display cost | `crtc_event` fixed (stage 4, item 13: 0.8 % of a core); Mir keeps HWC vsync on whenever the display is on |
| Mir's Android platform | the same build as stone's (`mir1-platform-graphics-android2-16` `1.8.0~20260320103600.20~72f96d2+ubports24.04.2`), so stone's 120 Hz findings may apply as they are |
| Q-Sync | the panel's minimum is 30 Hz, `qcom,qsync-enable` set ([stage0-probe.md](stage0-probe.md), item 7); the vendor's display config service has `setQsyncMode` |
| CPU | 8 cores in four clusters: `policy0` (cpu 0-1, 2.27 GHz), `policy2` (cpu 2-4, 3.15 GHz), `policy5` (cpu 5-6, 2.96 GHz), `policy7` (cpu 7, 3.30 GHz); governor `walt` |
| GPU | Adreno 750 v2, 231 to 903 MHz in 12 steps, governor `msm-adreno-tz` |
| Thermal | `thermal-engine-v2` and the thermal HAL run; 104 thermal zones |
| Perf services | `vendor.qti.hardware.perf2-hal-service`, `vendor.oplus.hardware.performance-service`, the power HAL and `qspmhal` run; nothing on the Ubuntu side calls them |
| Memory | 11.5 GB; zram swap 6 GiB; cgroup v2 with `cpuset cpu io memory` |
| Kernel | `6.1.175-halium`, `CONFIG_PREEMPT=y`, `HZ=250`; `futex_waitv` present (fsync possible); no NTSync (6.1 predates it) |
| Device access for phablet | `/dev/kgsl-3d0` 0666; `/dev/dma_heap/system` 0444 (allocation works read-only, as on Android); `/dev/uinput` root:plugdev 0660, phablet is in plugdev |
| Measuring | `/sys/class/drm/sde-crtc-0/` has `measured_fps` and `vsync_event`, as stone's |
| NPU | the vendor's FastRPC driver (`/dev/adsprpc-smd`, system:system 0664, and `-secure`), `cdsprpcd` running, `fastrpc_shell_unsigned_3` in `/vendor/dsp/cdsp`; no QNN libraries in the vendor partition |
| Firmware | the crDroid 12.12 build and the ColorOS firmware recorded in stage 0; the phone's updates stay off (roadmap, risk 3) |

## Part A: the display

### 1. Measuring tools and a baseline

Goal: every later item measured the same way, before and after.

Planned steps:
1. Port stone's tools: `tools/phone-debug/fps-panel.py` (the panel's vsync period and committed
   frames from `sde-crtc-0`, GPU busy and clock from kgsl, CPU clocks, once a second) and
   `fps-probe.qml` (a full-screen animating test app). Paths checked above.
2. Add the battery current (`current_now`, mA on this driver) and the power, as in stage 4's
   `vblank-power.py`, so each change also gets a power number.
3. Baseline: scrolling the app drawer and System Settings, the test app, a still screen; frames on
   the panel, GPU clock, CPU load, current.

Implementation notes (2026-11-27):
- `tools/phone-debug/fps-panel.py`: stone's, with the battery's current and power on every line and
  their means in the summary (marked "not valid" on a charger), and the `VSYNC=` line read on its
  own (this driver's `vsync_event` has a second line, `AVR_STATUS=`); the CPU clusters listed
  `policy0`, `policy2`, `policy5`, `policy7` (the folder also holds a `boost` file).
- `fps-probe.qml`: stone's test app, unchanged. `fps-test.sh`: stone's phases and its root clock
  comparison, with a GPU floor of 578 MHz (a step of this GPU's table) in place of stone's 490.
- `fps-baseline.sh`: the baseline's phases with the phone's vibrator as the cue
  (`com.lomiri.hfd.Vibrator.vibrate`, system bus), so no terminal is needed while scrolling: idle
  10 s, the test app 12 s, the app drawer 20 s, System Settings 20 s.
- Checked on the phone: the sysfs files exist (`gpu_busy_percentage`, `gpuclk`,
  `devfreq/mod_percent` = 100, `card0-DSI-1/modes`), Lomiri is `lomiri-full-greeter.service` (as
  stone's), the vibrator answers; `fps-panel.py` runs (screen off: no vsyncs, as expected).

Baseline (2026-11-27, `fps-baseline.sh`; the maintainer: unplugged, automatic brightness off, the
phone untouched except when scrolling; 120 Hz, `vblankoffdelay=0`, stock governors):

| Phase | Frames on the panel per second | GPU | CPU clusters (MHz) | Power |
| --- | --- | --- | --- | --- |
| Idle, home screen (10 s) | 0 (nothing to commit) | idle, 231 MHz | idle | 88 mA, 396 mW |
| Test app (12 s) | 112 to 118 | 231 MHz, 53 to 59 % busy | low | 152 mA, 677 mW |
| App drawer, scrolling (20 s) | **116 to 120**, mean 119.0 | 231 MHz, 55 to 59 % | `cpu0` 0.8 to 1.7 GHz, the others at their floor | 342 mA, 1,523 mW |
| System Settings, scrolling (20 s) | **40 to 47** (one second 94), mean 47.0 | 231 MHz (twice 310), 35 to 54 % | `cpu0` 0.6 to 1.25 GHz, the others at their floor | 285 mA, 1,271 mW |

The panel's vsync was 8.32 ms (120.2 Hz) in every phase. The test app's own counter said 60 frames
a second with at most 10 ms between frames, which cannot both be true: the same undercount stone
found (its QML `frameSwapped` counter); the panel's 112 to 118 are its real rate.

What it says:
- Lomiri itself reaches the panel's rate: the app drawer at 116 to 120. Stone's 60 fps limit (the
  system compositor's present-fence wait) does not show here, so item 2's fix may not be needed;
  item 2's first step is done.
- Apps are where it falls short: System Settings at 40 to 47 while the GPU sits at its lowest clock
  half busy and the big CPU clusters stay at their floor. So the limit is on the CPU side of the
  app (its main or render thread on a slow core, or the governor not ramping), not the panel or
  Mir. Items 6 (governor) and 8 (boost) take it up, with a sample of the app's threads while it
  scrolls.
- Power with the screen on: 0.4 W still, 1.3 to 1.5 W scrolling.

### 2. 120 Hz pacing in Mir

Goal: Lomiri at the panel's rate while scrolling (stone reached 95 to 103 fps of 120).

What is known: on stone, `RealHwc2Wrapper::set()` in Mir's Android platform waited for the previous
frame's present fence, which cost a whole vsync per frame with Qualcomm's composer, so the system
compositor never passed 60 fps (stone's `roadmap-hardware-2.md`, item 11). The same Mir build runs
here.

Planned steps:
1. Measure with item 1's tools: if the app drawer stops near 60 fps on a 120 Hz panel, it is the
   same wait.
2. Then the fix from stone's source patch
   (`stone-ut/tools/upstream/mir-android2-platform-0001-server-dont-block-on-the-previous-frames-present-fence.patch`):
   a rebuilt `graphics-android2.so.16` in the overlay, as `tools/upower/` rebuilds `upowerd`, rather
   than stone's byte patch at boot. The same rebuild carries item 18's commit change later.
3. The GPU governor next (item 6), since stone needed both.

### 3. The 60/90/120 Hz switch

Goal: System Settings > Brightness offers 60, 90 and 120 Hz, as stone's offers 60 and 120.

What is known: stone switches through the composer's `vendor.display.config@2.0::IDisplayConfig`
(hwbinder) with its `display-mode.py`; this vendor's display config service is AIDL
(`vendor.qti.hardware.display.config.IDisplayConfig`, clients V2 to V11 in `/vendor/lib64`). Mir
reads the rate only when it starts, so a switch restarts the display stack, as on stone.

Planned steps:
1. Read which interface this composer offers, then port stone's `display-mode.py`,
   `stone-refresh-rate` and the System Settings section to it.
2. Check each mode for flicker or a wrong panel rate after a cold boot (stone's 60 Hz flicker came
   from its video mode panel's refresh command; this panel is command mode, so a different check:
   the panel's `measured_fps` and the TE rate per mode).
3. Keep the switch callable without System Settings: item 17 drives it from a game's frame cap.

Scope (the maintainer, 2026-11-27): not stone's way (a saved choice applied by restarting the
display stack). The targets are (1) the refresh rate slider in System Settings (to be written; the
vendor's back end exists) switching the panel **live**, and (2) Q-Sync (item 18), which needs the
same live path.

### What each layer can do (2026-11-27)

| Layer | What it offers |
| --- | --- |
| Mir's Android platform (`mir1-platform-graphics-android2-16`, the same build as stone's) | one mode only: `RealHwc2Wrapper::display_configs()` returns the active config (the listing code is commented out), `set_active_config()` does nothing; the mode's rate is read once, at start |
| Halium's `libhwc2_compat_layer.so` (in the GSI, `/system/lib64`) | `hwc2_compat_display_get_active_config` (the **current** config with its vsync period), no call to list or set configs |
| The vendor's `vendor.qti.hardware.display.config.IDisplayConfig/default` (AIDL, V11; no HIDL `vendor.display.config@2.0` on this vendor) | `setActiveConfig`, `getActiveConfig`, `getConfigCount`, `getDisplayAttributes`, `getSupportedDisplayRefreshRates`, `setQsyncMode`, `controlQsyncCallback`, and 50 more |
| qtmir's `mirserver` plugin (Lomiri, Qt 5.15) | reads each mode's refresh rate from Mir and passes a change on to Qt (`handleScreenRefreshRateChange`) |
| qtubuntu's `ubuntumirclient` plugin (apps, Qt 5) | the same, from `mir_output_mode_get_refresh_rate`, with change handling |

The transaction numbers of `IDisplayConfig` V11 were read from the vendor's own client library
(`vendor.qti.hardware.display.config-V11-ndk.so`: each `BpDisplayConfig` method passes its number
to `AIBinder_transact`; the argument order from its `AParcel_writeInt32` calls): 4
`getConfigCount(DisplayType)`, 5 `getActiveConfig(DisplayType)`, 6 `setActiveConfig(DisplayType,
int)`, 7 `getDisplayAttributes(int config, DisplayType)`, 39 `setQsyncMode`, 42
`controlQsyncCallback`, 45 `getSupportedDisplayRefreshRates`, 48 `isSupportedConfigSwitch`. The
panel is `DisplayType` 1 (PRIMARY). Read with the container's `/system/bin/service call`:

| Config | Vsync period | Rate | Size |
| --- | --- | --- | --- |
| 0 (active at boot) | 8,333,333 ns | 120 Hz | 1264x2780 |
| 1 | 16,666,666 ns | 60 Hz | 1264x2780 |
| 2 | 11,111,111 ns | 90 Hz | 1264x2780 |
| 3 | 8,333,333 ns | 120 Hz | 1264x2780 (the kernel's mode list has 120 twice too) |

`getSupportedDisplayRefreshRates`: 120, 60, 90.

### Live switch under the running Lomiri (2026-11-27)

`tools/phone-debug/refresh-switch-test.sh` (root): `setActiveConfig` through the vendor service, 12 s
per phase, the maintainer scrolling the app drawer throughout, `fps-panel.py` sampling:

| Phase | Config | Panel vsync | Committed per second | The maintainer |
| --- | --- | --- | --- | --- |
| 1 | 0 (120) | 8.32 ms | 116.5 to 119.9 | smooth, as before |
| 2 | 1 (60) | 16.64 ms | 59.1 to 60.0 | much less smooth |
| 3 | 2 (90) | 11.10 ms | 89.2 to 90.0 | between the two |
| 4 | 0 (120) | 8.32 ms | 119.1 to 120.0 | smooth |

Every call answered OK, the switch took effect at once, no flicker, and Lomiri committed a frame on
every refresh at each rate. So the panel side of a live switch works with the vendor's service as it
is. What does not follow is Mir and what sits on it:

- **Apps' animations run at twice the real speed, at any rate (an existing bug, not caused by the
  switch).** A test app (`anim-speed.qml`: 360 degrees in 2,000 ms, so 180 degrees a second)
  measured **360 degrees a second** at 120 Hz and at 60 Hz. Qt's log: "Animation Driver: using
  vsync: 16.67 ms", and about 120 frames rendered a second: Qt 5's threaded render loop steps
  animations by a fixed 16.67 ms per frame because the app's screen reports no refresh rate (stone's
  probe printed `Screen.refreshRate=0.00` too), and frames every 8.33 ms sit exactly on its "too
  fast" limit (half the step), so it never falls back to its timer. With `QSG_RENDER_LOOP=basic`
  (timer-driven) the same app measured 180.0 degrees a second at both rates, but rendered only about
  62 frames a second, so that is not a fix.
- **At 60 Hz, apps still render about 120 frames a second**: Lomiri still paces its clients at the
  120 Hz it read at start, so half the frames are drawn and dropped.
- Lomiri's own animations: stone measured Lomiri's driver at 8.33 ms (it gets 120 from Mir through
  qtmir); after a live switch it keeps that step until Mir publishes a new rate. Not measured here yet.

### Design (agreed with the maintainer, 2026-11-27)

1. **Back end**: a small system service around the vendor's `IDisplayConfig` (set and read the
   mode, list the rates; later Q-Sync), the one place that System Settings, item 17 and item 18 call.
2. **Mir**: a patch to Mir's Android platform (rebuilt as stone rebuilt it): when the composer's
   active config changes, read it again through the compat layer's `get_active_config` and publish a
   display configuration change; qtmir already turns that into Lomiri's new refresh rate.
3. **Apps**: find where the refresh rate is lost between Lomiri and its clients, and fix it there.
4. **UI**: the refresh rate slider in System Settings (60, 90, 120), calling the service.

Started with step 3 (read-only, and it fixes a bug users see today).

### Step 3: where apps lose the refresh rate (2026-11-27)

- Not in the servers: `mirout` against the system compositor (`/run/mir_socket`) and against Lomiri
  (`/run/user/32011/mir_socket`, the server apps connect to) both print `1264x2780 120.00*+` for the
  panel. So an app is told 120.
- In qtubuntu's `ubuntumirclient` plugin (the apps' Qt platform plugin; UBports `qtubuntu`, the
  installed `qtubuntu-android` 0.66 is commit `b4f0209`, and `src/ubuntumirclient/qmirclientscreen.*`
  is unchanged from it to `main` `977a4c0`), two bugs:
  1. `QMirClientScreen` stores the rate (`mRefreshRate = mir_output_mode_get_refresh_rate(mode)` in
     `updateMirOutput()`) but **does not override `refreshRate()`**, so Qt asks the base class,
     `QPlatformScreen::refreshRate()`, which returns 60. Every Qt 5 app believes its screen is 60 Hz,
     whatever Mir says: on a 120 Hz panel its animations run at twice the real speed.
  2. In `updateMirOutput()`, the "old" values (`oldRefreshRate`, `oldScale`, `oldFormFactor`,
     `oldGeometry`) are taken **after** the new ones are written, so they always equal the new ones
     and no change is ever passed on to Qt (`handleScreenRefreshRateChange`, the geometry and scale
     signals). A later live rate change would not reach the app even with bug 1 fixed.
- Lomiri's side (qtmir's `mirserver` plugin) has neither bug: it overrides `refreshRate()` and
  compares before it writes.

Fix (planned): a qtubuntu patch (both bugs), built for the Qt 5 plugin (and the Qt 6 one, same
source), tested first on one app through `QT_PLUGIN_PATH` without touching the installed plugin.
Expected: Qt's "Animation Driver: using vsync: 8.33 ms" and 180 degrees a second in
`anim-speed.qml` at 120 Hz. After a live switch, Qt 5's animation driver keeps the step it read at
start, but falls back to its timer when frames come at more than 1.5 times that step (at 60 Hz,
16.7 ms against 8.33): to be measured, with step 2 (Mir) in place.

Implementation (2026-11-27): `tools/qtubuntu/` builds the Qt 5 plugin as `tools/qtubuntu-camera/`
builds the camera plugin: qtubuntu at `b4f0209` plus
`qtubuntu-0001-QMirClientScreen-report-the-output-s-refresh-rate-to-Qt.patch` (`refreshRate()`
overridden, the rate starting at Qt's 60 until Mir's arrives; the old values taken before the
update; the change signals skipped when called from the constructor, before Qt has a `QScreen`),
cross-built in Docker with qmake and `PLATFORM_API_TOUCH`, as `debian/rules`, against Qt's GLES
variant as on the phone (`libqt5gui5-gles` 5.15.13). The content hub and URL dispatcher libraries
pull Lomiri's application stack, which cannot be installed in a cross image, so the image unpacks
those four packages without their dependencies. Output:
`overlay/system/usr/lib/aarch64-linux-gnu/qt5/plugins/platforms/libqpa-ubuntumirclient.so`, sha256
`a4c48278...`, the same from two builds; it links the same libraries as the packaged plugin.

Live (2026-11-27, `anim-speed2.qml`, the panel at 120 Hz, the patched plugin for that one app through
`QT_PLUGIN_PATH`, `QT_DEBUG_PLUGINS` showing which file loaded):

| Plugin | Qt's animation step | Rotation (180 degrees a second expected) |
| --- | --- | --- |
| packaged | "using vsync: 16.67 ms" | 359.3 to 360.7 degrees a second |
| patched | "using vsync: **8.33 ms**" | **179.6 to 180.4** degrees a second |

The Qt 6 plugin (`qtubuntu-qt6`) has the same source; which apps use it is checked before it is
built too.

Image: `ubuntu.img` `9e240d6c...`, `userdata-ut.img` `d9516f58...` (the patched plugin checked inside
it, `a4c48278...`). To check after its reboot: apps' animations at their real speed (half what they
were), `anim-speed2.qml` at 180 degrees a second without `QT_PLUGIN_PATH`.

After its reboot (2026-11-27): the installed plugin is the patched one (`a4c48278...`); `anim-speed2.qml`
with no overrides: Qt's step 8.33 ms, **179.8 to 180.2 degrees a second**. The app's own QML
`frameSwapped` counter now counts **120** frames a second instead of 60: the undercount found in item 1
(and on stone) was this bug too. The rest as before (`vblankoffdelay` 0, QMS, Wake-on-WLAN).

### Step 2: Mir follows a live switch (2026-11-27)

What is missing: Mir reads the panel's mode once. The compat layer has no call to list or set
configs, and passes on only three composer callbacks (vsync, hotplug, refresh), not the composer's
"vsync period changed" event. But the vsync timestamps already arrive in Mir, and the compat
layer's `get_active_config` gives the current config with its vsync period.

Patch (`tools/mir-android2-platform/mir-android2-platform-0001-android-read-the-display-configuration-again-when-the-refresh-rate-changes.patch`,
on `72f96d2`, the installed build: the packaged `graphics-android2.so.16` is stone's stock
`146cf674...`): `mga::Display::on_vsync` watches the primary output's vsync intervals; when 8 in a row
agree with each other (within 5 %) but not with the configured period (by more than 10 %), it marks
the configuration dirty through the existing hotplug path (`on_hotplug()`, outside the vsync lock),
so Mir reads the active config again from the composer and passes the change on as a display
configuration change; at most every 2 s. One missed vsync or the gap while the display is off does
not make such a streak, nor do a variable refresh rate's varying intervals (item 18). It logs "vsync
every X ms, configured Y ms: reading the display configuration again". The configured period is kept
in an atomic, set at start and at every configuration read.

Build: `tools/mir-android2-platform/build.sh` (stone's cross-build, with stone's Dockerfile), output
`overlay/system/usr/lib/aarch64-linux-gnu/mir1/server-platform/graphics-android2.so.16`, sha256
`a9545ed2...` with patch 0001 alone, the same from two builds (with 0002 below: `60769f0e...`); 528 KB against the package's 463 KB (Debian builds with
link-time optimization; the exported entry points are the same).

Live (2026-11-27; the module bind-mounted over the packaged one and lightdm restarted, the maintainer
agreeing):
- First try: the compositor did not start ("Failed to load module ... failed to map segment from
  shared object"): `/run` is `noexec`, and a file bind-mounted from it keeps that. The packaged module
  was put back and lightdm started again; the second try used a tmpfs of its own, without `noexec`.
- The switch, unlocked, with the patched qtubuntu (step 3) installed:

| State | System compositor (`mirout`, `/run/mir_socket`) | Lomiri (`/run/user/32011/mir_socket`) | A new app: Qt's step, frames per second, degrees per second |
| --- | --- | --- | --- |
| 120 Hz | 120.00 | 120.00 | 8.33 ms, 120, 180 |
| `setActiveConfig` 60 | **60.00** (log: "vsync every 16.65 ms, configured 8.33 ms", 0.2 s after the call) | **60.00** | **16.67 ms, 60, 180** |
| `setActiveConfig` 120 | 120.00 ("vsync every 8.32 ms, configured 16.67 ms") | 120.00 | 8.33 ms, 120, 180 |

- An app already running when the rate changes (`anim-speed3.qml`, started at 120, switched to 60 after
  5 s): 120 frames and 180 degrees a second, then Qt's "animation driver switched to timer mode",
  one second at 171.4 degrees, then **60 frames and 180.0 degrees a second**. So a running app follows
  too, through Qt 5's own fallback.
- In the first run Lomiri still showed 120 after the switch: Lomiri had been started before the
  compositor restart; it restarted when the maintainer unlocked, and from then on it followed.

So with steps 2 and 3, a live switch reaches the whole stack: the panel, the system compositor,
Lomiri and apps; apps render only the frames the panel shows, and animations keep real time.

### Step 1: the service (2026-11-27)

What the service has to deal with, found on the way:
- **A switch waits for a frame.** `setActiveConfig` takes effect at the composer's next commit. On a
  still screen nothing is composed, so the panel kept its old mode: 8 s on the idle home screen
  without a change (`vsync-watch.py`, the vsync period every 250 ms), and the two switches of an
  earlier idle test landed at 19:17:00 and 19:18:00, when the indicator clock was redrawn. In the
  first live test the maintainer was scrolling, so the switch was immediate.
- `refreshScreen` (transaction 11) makes the composer ask its client for a frame (`onRefresh`; the
  compat layer passes it on), which Mir ignored (`on_refresh()`: "Could be used later"). Mir composes
  only when the scene changes or the compositor starts, and its Android platform answers every
  configuration apply "in place" (`apply_if_configuration_preserves_display_buffers` true unless an
  external display comes or goes), so its hotplug path forces no frame (Mir 1.8.2's
  `MediatingDisplayChanger::apply_config` stops and starts the compositor only for an apply that is
  not in place).
- **Patch 0002** (`tools/mir-android2-platform/mir-android2-platform-0002-android-answer-the-composer-s-refresh-request-with-a-redraw.patch`):
  `on_refresh()` marks a redraw as requested and goes through the hotplug path (at most every
  250 ms, not from the composer's own callback); that one apply then answers "not in place", so the
  compositor is stopped and started, and composes a frame. Module with 0001 and 0002: `60769f0e...`.
- Live (2026-11-27; lightdm restarted with the module, the maintainer agreeing; the first attempt to
  swap the bind mount failed, "target is busy", before anything was restarted; stopping lightdm
  first, then a lazy unmount, worked): on the still home screen, **0 redraw requests from the
  composer in 60 s** (one at the compositor's start), and with `setActiveConfig` plus
  `refreshScreen` the panel switched **within 250 ms** both ways (120 to 60, 60 to 120), the system
  compositor and Lomiri following.
- Screen off and on: not tested yet (repowerd's `setScreenPowerMode` answered `false` from adb).

The service, `overlay/system/usr/libexec/giuliac/display-config.py` (`giuliac-display.service`, root,
after `lxc-android-config.service`): the vendor's `IDisplayConfig` through libgbinder from the Ubuntu
side (as `keymint-shared-secret.py` talks to KeyMint), no container hop. At start it waits for the
service, reads each config's vsync period and maps the rates to configs (60 Hz config 1, 90 Hz
config 2, 120 Hz config 0; the second 120 Hz config is left out), and sets the saved rate. On the
system bus as `io.giuliac.Display1` (`/io/giuliac/Display1`; the name is the port's own, to rename
if it goes upstream): properties `RefreshRates` (`au`) and `RefreshRate` (`u`, read from the
composer's active config), method `SetRefreshRate(u)` (only the panel's rates; `setActiveConfig`,
`refreshScreen`, a check of the active config, `PropertiesChanged`), the choice kept in
`/var/lib/misc/giuliac-refresh-rate` (on Ubuntu Touch's persistent writable list). D-Bus policy
`overlay/system/usr/share/dbus-1/system.d/io.giuliac.Display1.conf`: root owns the name, any local
user may call it.

Live (2026-11-27; the policy through a tmpfs copy of `/usr/share/dbus-1/system.d` and a D-Bus
`ReloadConfig`, the service as a transient unit), as phablet with `busctl`, the screen still:

| Call | `RefreshRate` | Panel | System compositor | Lomiri | Saved |
| --- | --- | --- | --- | --- | --- |
| (start) | 120 | | | | |
| `SetRefreshRate 60` | 60 | 60.1 Hz | 60.00 | 60.00 | 60 |
| `SetRefreshRate 90` | 90 | 90.1 Hz | 90.00 | 90.00 | 90 |
| `SetRefreshRate 120` | 120 | 120.2 Hz | 120.00 | 120.00 | 120 |
| `SetRefreshRate 75` | refused: "75 Hz is not one of the panel's rates [60, 90, 120]" | | | | |

To check after the image: the saved rate set at boot; screen off and on; a click app's access (UTDeck is
confined by AppArmor, with D-Bus mediation since stage 4's item 10) when item 17 comes.

Image: `ubuntu.img` `010d75cc...`, `userdata-ut.img` `6e78f90d...` (checked inside it: the Mir module
`60769f0e...`, the qtubuntu plugin `a4c48278...`, `display-config.py` 755, the D-Bus policy, the unit and
its `multi-user.target.wants` link).

After its reboot (2026-11-27): `giuliac-display.service` active at 5.5 s, "panel rates: 60 Hz
(config 1), 90 Hz (config 2), 120 Hz (config 0)", the saved 120 set at 6.6 s; `RefreshRates` 60 90
120; both rebuilt modules installed (Mir `60769f0e...`, qtubuntu `a4c48278...`); the rest as before
(`vblankoffdelay` 0, QMS, Wake-on-WLAN; only `console-setup` failed, as at every boot).
- **The saved rate at start**: 60 set through the service (saved), the service stopped, the panel set to
  120 directly, the service started: "refresh rate 60 Hz (was 120 Hz)", the panel, the system
  compositor and Lomiri at 60. (One sample right before, with the service stopped, still read 60 after
  the direct switch to 120; a repeat switched within 500 ms, with Mir's redraw logged: not explained,
  most likely the 2 s median taken across the switch.)
- **Screen off and on** (the maintainer, the power button, at 60 Hz): still 60 afterwards (panel
  16.65 ms, the service, the system compositor and Lomiri); the composer asked for one redraw at
  screen on, which Mir answered.
- Set back to 120 (saved).

Steps 1 to 3 of the design done; step 4 (the slider in System Settings) next.

### Step 4: the slider in System Settings (2026-11-27)

stone's section (`stone-ut/.../usr/share/stone/settings/RefreshRate.qml`) offered two choices and
then "the new rate takes effect when the display restarts". Here the switch is live, so the
section is a slider that switches when it is let go:
- `overlay/system/usr/share/giuliac/settings/RefreshRate.qml`: "Refresh rate:", a Lomiri `Slider`
  from the lowest to the highest of the service's `RefreshRates` (60 to 120 here), the value to the
  right ("120 Hz", the rate it would snap to while it is dragged), and a caption ("Higher rates
  make scrolling and animations smoother, and use more battery."). On release it snaps to the
  nearest rate and calls `SetRefreshRate`; it reads the state again from the answer. Hidden when the
  service does not answer or offers only one rate.
- `overlay/system/usr/share/giuliac/settings/refresh_rate.py` (pyotherside, as stone's section):
  `state()` and `set_rate(hz)` over the system bus (`python3-dbus`).
- `patches/lomiri-system-settings/0001-Brightness-refresh-rate-slider.patch`: a `Loader` for the section
  after the brightness controls (after "Adjust automatically"), applied by `tools/build-rootfs.sh` to
  the root filesystem's own `qml-plugins/brightness/PageComponent.qml` (the same as the phone's), no
  fuzz.

Live (2026-11-27; test copies in a tmpfs, the page bind-mounted): the maintainer: "The slider works,
snaps cleanly and switches instantly." The service's log: 60, 90, 120 in turn; ends at 120 (saved).

Image: `ubuntu.img` `a3ba62ff...`, `userdata-ut.img` `72d96390...` (checked inside it: the patched
Brightness page with the `Loader`, `RefreshRate.qml` and `refresh_rate.py`, the APN database beside them in
`/usr/share/giuliac/`). To check after its reboot: the section from the installed files, and item 3 done.

After its reboot (2026-11-27): no test mounts left; the installed page loads the section, its back end answers
`{'available': True, 'rates': [60, 90, 120], 'rate': 120}`; the maintainer: the slider appears and switches.
**Item 3 done.**

### Item 3: a black screen after a wake (2026-11-28)

The maintainer: the screen stays completely black; USB connects and the fingerprint glow shows, nothing
else responds (seen the day before too). Seen live in that state: the panel on (`dpms` On, backlight 866),
vsync events still coming, but the last frame retired to the panel 204 s earlier, at the moment of a
wake (power key at 1215.67 s; the last retired frame 1215.93 s); Lomiri, Mir's system compositor (its
`Mir/Comp` thread) and the composer's worker threads all waiting on futexes. The system compositor's log
(`/var/log/lightdm/unity-system-compositor.log`): "the composer asked for a redraw", then patch 0002's
"redraw requested: restarting the compositor" and a new GL renderer, and nothing after: the restart a
minute earlier had ended with "New display configuration", this one never did.

Patch 0002 restarted Mir's compositor on every redraw request from the composer, and the composer asks
for one each time it turns the panel on: of 17 requests in that boot, 4 came 10 to 50 ms after a power
key press, 2 after the display service's mode switches (what the patch is for), 3 without a visible
cause; 16 restarts, one of which (at a wake) hung. On a wake Mir composes anyway, so the restart is not
needed there.

Fix (patch 0002, `tools/mir-android2-platform/mir-android2-platform-0002-...patch`, rebuilt: module
`fc921e4d...`, was `60769f0e...`): `configure_locked` notes when it changes the primary display's power
mode (before it calls the composer, which asks for the frame while turning the panel on), and
`on_refresh` does not answer requests within 1.5 s of that ("the composer asked for a redraw while the
display's power changed: not needed"); otherwise as before (at most every 250 ms). The time is an atomic,
so the composer's callback takes no lock for it.

Live (lightdm stopped, the module bound from a tmpfs of its own, lightdm started; the phone came back
from the black screen with it): `tools/phone-debug/wake-test.py` presses a virtual power key (uinput;
every key device is a logind power switch here) 30 times off and on and checks the panel after each wake:
**30 of 30 wakes with new frames**; 30 redraw requests, all 30 skipped, no compositor restart (before:
a restart at each). (repowerd's `setScreenPowerMode` answers false and changes nothing, so it cannot
drive such a test.) A mode switch on a still screen still reaches the panel: a 30 fps cap request
(60 Hz) moved the vsync from 8.32 to 16.64 ms with a new frame retired, back to 8.32 ms at release, one
compositor restart for each switch.

Image: `ubuntu.img` `717162ce...`, `userdata-ut.img` `fa75c066...` (the module checked inside it).

### 4. The camera cutout

Goal: indicators skip the front camera and the rounded corners (stone release item 16).

Planned steps: take `config_mainBuiltInDisplayCutout` from the vendor's framework overlay, turn it
into `DisplayCutoutsCollapsed` and `DisplayCutoutsExpanded` rectangles in physical pixels in
`OP5D2BL1.yaml`, test with `device-info get` and a restart of Lomiri, as stone did.

### Item 4: the top panel and the camera (2026-11-28)

The maintainer: the top bar is at about 65 % of the right height. Lomiri's default panel is 3 grid
units, 84 px at `GridUnit: 28`; `OP5D2BL1.yaml` set none of the cutout keys (stone's release item 16:
`CollapsedPanelHeight`, `DisplayCutoutsCollapsed`, `DisplayCutoutsExpanded`, in physical pixels).

The values, from OnePlus's framework overlay `/odm/overlay/OPlusFrameworksResTarget.apk` (its
`resources.arsc` read with a small parser; the device's own overlay from crDroid and the other
framework overlays have none of them):

| Resource | Value | On this panel (1264 x 2780, 3.5 px per dp, 361 dp wide) |
| --- | --- | --- |
| `status_bar_height_portrait` | 40 dp (default), 35.56 dp (sw320dp), 40 dp (sw360dp), 45.67 dp (sw411dp) | sw360dp applies: 140 px |
| `config_mainBuiltInDisplayCutout` | `M 0,79 M -35,79 A 35,32 0 1,0 35,79 A 35,32 0 1,0 -35,79 Z` (pixels: no `@dp`) | an ellipse 70 x 64 px centred at x 632, y 79: x 597 to 667, y 47 to 111 |
| `config_mainBuiltInDisplayCutoutRectApproximation` | `M -38,0 L -38,140 L 38,140 L 38,0 Z` | x 594 to 670, y 0 to 140 |
| `rounded_corner_radius` | 115 px | |

So Lomiri's 84 px is 60 % of Android's 140 px. In `OP5D2BL1.yaml`: `CollapsedPanelHeight: 140`;
collapsed cutouts `0 0 32 140` (the left corner: r - sqrt(r^2 - (r - h/4)^2) = 32 for r 115, h 140),
`591 0 82 140` (the camera with 6 px either side, stone's tighter cutout, after a wider one let a wider
indicator jump left of it), `1240 0 24 140` (the right corner narrower, only the clock there); expanded
the same at 196 px (7 grid units), both corners 32 px.

Live (the yaml bound from a tmpfs over `/etc/deviceinfo/devices/OP5D2BL1.yaml`, `lomiri-full-greeter`
restarted): `device-info get` returns the three keys, and Lomiri loads `Panel/WithCutouts`. Its log
says `Panel/WithCutouts/LomiriPanel/graphics/rectangular_dropshadow.sci` cannot be opened: the panel's
QML asks for it next to itself, the package has it only in `Panel/graphics/` (Lomiri's own packaging,
the same on stone; only the menus' drop shadow).

The maintainer: 140 px looks a bit too tall; 128 px. So `CollapsedPanelHeight: 128` and the collapsed
cutouts at 128 px: `0 0 35 128` (the left corner by the same estimate, wider as the icons sit closer to
the curve), `591 0 82 128` (the camera ends at 111 px), `1240 0 24 128`; the expanded ones unchanged.

Image: `ubuntu.img` `4dff2b29...`, `userdata-ut.img` `d4a552c6...` (the yaml checked inside it).

### 5. Mir and idle vsync (open from stage 4, item 13)

Mir keeps HWC vsync on whenever the display is on; Android's SurfaceFlinger turns it off when
nothing draws. With `vblankoffdelay=0` the cost is now one interrupt per frame (0.8 % of a core), so
this is low priority; it would matter for idle battery with the screen on. A Mir change, made with
item 2's rebuild if at all.

## Part B: performance

### 6. GPU governor

Goal: the GPU clocks up when Lomiri or a game needs it and back down when idle, within the
vendor's frequency table.

What is known: on stone, `msm-adreno-tz` saw about 60 % busy for serialized frames and stayed low;
`mod_percent=200` let it ramp. The Adreno 750's table goes to 903 MHz.

Planned steps: measure under item 2's scrolling and item 14's game; change only the governor's
own tunables, never the frequency table.

### 7. Thermal profiles

Goal: the vendor's thermal profiles readable and selectable from the Ubuntu side, as UTDeck uses
the Nothing Phone (1)'s `high.perf` (+16 % in Stray at the same temperature). Moved here from stage
4, item 10.

Planned steps:
1. Read-only: `thermal-engine-v2`'s configuration and profiles, how Android selects one (a
   property, the thermal HAL, OnePlus's performance service), and which zones cover the CPU
   clusters, the GPU, the NSP (the NPU) and the skin.
2. A small selector (a script or `giuliac-thermal`), with only the vendor's own profiles.
3. UTDeck's sampler and boost read this phone's cluster names and sensors (item 12).

### 23. Thermal throttling: the phone gets far too hot (2026-11-28, the maintainer)

Goal: the phone throttles on its surface temperature as OnePlus made it to, so it never gets as hot as
it does now. The maintainer: in Stray the phone does not seem to throttle at all, and it really should
not get that hot; the port's issue, not UTDeck's. Seen (item 12's session): the CPU sensors 79 to 94 °C,
the GPU 86 °C, `skin-msm-therm` 63 then 69 °C, the battery 49 °C, with only one cooling step (cpu7) ever
active.

What throttles on this phone, read-only (2026-11-28):

- **The kernel's own trips are last-resort limits.** The CPU zones (for example `cpu-1-2-0`) pause cores
  at 108 and 110 °C (`thermal-pause-*`, `cpu-hotplug*`); `gpuss-0` lowers the GPU at 95 °C; `xo-therm`
  takes cores offline at 78 and 80 °C. `skin-msm-therm` showed trips at 50 and 60 °C, but its only bound
  cooling device is `gpu-dump-skip-cdev` (a debugging aid, not a limit); neither is a throttling
  threshold (see "The skin sensor's trips" below).
- **Qualcomm's `thermal-engine-v2` runs with no device policy.** `/vendor/etc/thermal-engine.conf` is
  empty ("File empty by default"), so it uses its built-in configuration (`thermal-engine-v2 -o`, 944
  lines): shutdown rules at 115 °C (`VIRTUAL-*-TJ-SHUTDOWN`), `CHARGE-SKIN-MONITOR` (charging reduced
  above 51 °C on `skin-msm-therm`), and copies of the kernel's zones. Nothing throttles the CPU or GPU on
  the surface temperature.
- **OnePlus's own throttling is the missing piece.** The vendor has it ready: `horae_shell_temp.ko`
  takes the phone's estimated surface temperatures through `/proc/shell-temp` (world-writable, "ID
  TEMPERATURE", for `SHELL_FRONT`, `SHELL_FRAME`, `SHELL_BACK`) and makes them the thermal zones
  `shell_front`, `shell_frame`, `shell_back`; `oplus_ipa_thermal.ko` (which depends on it) runs the
  kernel's power budget governor (IPA, `power_allocator`: it shares a power budget among the CPU and GPU
  to hold a target temperature) on them. Here the three zones are disabled and read 0 °C, and their
  budget files (`sustainable_power`, `k_po`, `k_pu`, `k_i`, `k_d`) answer with I/O errors: nothing has
  configured or fed them. On ColorOS that is OnePlus's daemon `horae`, with its encrypted configuration
  (`/odm/etc/horae/horae_target.conf`, present here, and per-SoC files on the system side).
- **Why it is missing: the port's system image.** horae is a system-side program
  (`/system_ext/bin/horae`, `/system_ext/etc/horae/*.conf`, `/system_ext/etc/init/horae.rc`, started when
  `persist.sys.horae.enable` is 1). This port's Android system image is Halium's generic one
  (`lineage_halium_arm64-userdebug`), not crDroid's, so it lacks it; crDroid 12.12's own `system_ext`
  (from the release's `payload.bin`) has all of it (`bin/horae`, `horae.conf`, `horae_SM8650.conf` and
  three other SoCs' files, `horae.rc`, and `persist.sys.horae.enable=1` in its `build.prop`). LineageOS
  ships the same for the OnePlus 12 family (`sm8650-common`: horae, its configurations, `horae.rc`,
  `persist.sys.horae.enable=1`).

What horae needs, checked against this port's system image: most of its libraries are there; six come
from crDroid's `system_ext` (`vendor.oplus.hardware.performance-V1-ndk`, `charger-V1-ndk`,
`displaypanelfeature@1.0` and `-V1-ndk`, `libostatslog`, `libprotobuf-cpp-lite-21.7`), one from crDroid's
system (`android.hardware.health-V1-ndk`), and `libostatslog` needs statsd's `libstatspull` and
`libstatssocket` (Android's statsd APEX).

The rest of its needs are on the phone: statsd's APEX (`libstatspull`, `libstatssocket`), the health
HAL, OnePlus's charger, display panel and performance services, `/odm/etc/horae/horae_target.conf`,
`/proc/oplusVersion`.

**Live test** (2026-11-28, the maintainer's OK; Stray running): horae, its 7 libraries, its 5
configurations and `horae.rc` from crDroid 12.12's images in a tmpfs (`/run/giuliac-horae`), merged with
overlay mounts over `/android/system/system_ext/{bin,lib64,etc}` (the container's `rootfs/system` is in
the same shared mount group, so it saw them); started by hand in the container. First run: "horae is not
enabled"; with `persist.sys.horae.enable` set to 1 (as crDroid's `build.prop` has it; a persistent
property, kept in the container's data) it runs: "starting horae version:a6cec4d", "platform (SM8650)",
"load normal fitting model", every 5 s "target_temp:38800, back:38800, frame:38800, front:38800 ...
algo:0", rising to 40.0 °C in 3 minutes of play; `/proc/shell-temp` and the three `shell_*` zones follow
(still disabled). Missing for it: "unable to get ThermalService" (Android's framework, not run on
Halium), "BATTERY_ID mismatch! use default", no ambient, `temp_level_config` or heat source models.

**horae only estimates; nothing acts on it.** Every 5 s it logs "Entering notifyCallback, binder clients
size 0": it sends its results ("broadcast thermal level:%d, temp:%d", "Broadcast throttling %d: %d") to
clients registered with its binder service (`horae`), and none is. On ColorOS that is OnePlus's
framework. No vendor binary or library refers to horae, and nothing in crDroid's `system` or
`system_ext` does either (their native files and the code in every APK and JAR searched): on crDroid,
and LineageOS (whose `thermal-engine.conf` for the OnePlus 12 family is empty too), horae runs with no
client as here. So with horae the shell zones get a real temperature, which OnePlus's kernel parts and
daemons read (the touch daemon logs "shellback temperature updated"), but no CPU or GPU limit follows.

During the test (12 samples, 2 minutes): 23.6 to 35.1 fps, CPU 65 to 76 °C, GPU 61 to 63 °C, skin 51 °C,
battery 39 °C, no cooling device active (this session ran cooler than item 12's). The GPU at 310 to 422
MHz while 73 to 83 % busy is not thermal: all 12 of its power levels are allowed (`max_pwrlevel` 0,
`thermal_pwrlevel` 0, `devfreq` 231 to 903 MHz), so that is `msm-adreno-tz`'s own choice.

What can throttle here: `thermal-engine-v2` takes rules from `/vendor/etc/thermal-engine.conf` (empty on
this phone and on LineageOS), with the cooling devices by name (`cpufreq-cpu0` to `cpu7`, the GPU's
`devfreq-3d00000.qcom,kgsl-3d0`, `thermal-pause-*`, `cpu-hotplug*`); of its 100 copies of the kernel's
zones, only `cpu-1-2-1` limits a clock below near-shutdown temperatures (`cpufreq-cpu7` at 90 °C: the
one cooling step seen in item 12).

**The skin sensor's trips** (corrected the same day; the maintainer had chosen "the skin sensor at the
vendor's 50/60 °C" on my wrong description): the vendor's device tree gives `skin-msm-therm` three trips,
`active-config0` and `active-config1` at 125 °C and `skin-msm-config0` at 60 °C with 10 °C of hysteresis,
the last bound to `gpu_dump_skip` (a debugging aid that skips GPU snapshots when hot). The "50 °C" read
before is the second 125 °C trip reprogrammed at runtime: it read 50, then 48 °C (thermal-engine's own
rule for it: set 49 °C, clear 3 °C), most likely thermal-engine moving it to be woken near its charging
monitor's 51 °C. So the vendor has no throttling threshold on the skin sensor; the 60 °C trip is the
only device tree value there.

Planned steps:
1. Done above: horae's needs, and what it does without the Android framework (estimates only).
2. Done above: the live test.
3. To decide with the maintainer: the controller that acts on the temperature (a `thermal-engine.conf`
   with rules on horae's shell temperature or on `skin-msm-therm`, limiting the CPU clusters and the GPU
   through the vendor's own cooling devices), its sensor and its temperatures (OnePlus's are in
   horae's encrypted files; the vendor's device tree has no throttling trip on `skin-msm-therm`, only 60
   °C for the GPU dump skip).
4. In the image: horae and its files through the Halium overlay (`system/system_ext`, as `odm/lib64`
   already is), started as on crDroid, and the controller; NOTICE (OnePlus's binaries, from crDroid's
   build).

**The controller** (2026-11-28, the maintainer: the skin sensor, 55 and 62 °C). `thermal-engine-v2`'s
own control loop (`algo_type ss`: above the set point it steps the device's maximum down one level every
sample, below the clear point back up, in between it holds), one rule per device, so the kernel's skin
zone (whose trips the engine's charging monitor and the GPU dump skip use) stays as it is:

| Stage | Set point | Released below | Devices (thermal-engine's names) |
| --- | --- | --- | --- |
| 1 | 55 °C | 52 °C | `cpu-cluster3` (cpu7, X4), `cpu-cluster2` (cpu5-6), `cpu-cluster1` (cpu2-4), `gpu` |
| 2 | 62 °C | 59 °C | the same, and `cpu-cluster0` (cpu0-1, A520) |

What the engine accepts was found by trying (its format is not published): the kernel's cooling device
names (`cpufreq-cpu7`, `devfreq-...kgsl-3d0`) and `cpu7`, `gpu0` give "Error with field 'device'";
`cpu-cluster3` and `gpu` parse. The engine numbers clusters as the kernel's topology does (`cluster_id` 0
to 3). Checked live with a set point below the skin's temperature (35 °C for `cpu-cluster3` and `gpu`,
sampled every second): policy7's maximum fell 3302, 3187, 2995, 2803, 2630, 2380 MHz in 15 s and the
GPU's 903, 770, 629, 422, 231 MHz, the other clusters untouched. Removing the rule and restarting the
engine gave the GPU back but left policy7 at 2380 MHz (the `cpu-cluster3` cooling device at state 15 of
34; set back to 0 by hand): the engine does not release a device it stops controlling, so the rules stay
loaded from boot on. Then the real rules, live (a tmpfs file bound over `/vendor/etc/thermal-engine.conf`,
the engine restarted): all 9 sections in its active settings, no parse errors.

In the repository: `overlay/system/usr/share/halium-overlay/vendor/etc/thermal-engine.conf` (bound over
the vendor's empty file, before the container starts). horae: `tools/extract-crdroid-horae.sh` takes its
14 files from crDroid 12.12's release zip (`payload.bin`: `system_ext` and `system`, through
`payload_dumper` and `debugfs`), checks each against its SHA-256 and keeps them in `out/crdroid-horae/`
(31 s the first time, then cached); `tools/build-rootfs.sh` puts them in the Halium overlay under
`android/system/system_ext/{bin,lib64,etc}` (each with `.halium-overlay-dir`, merged as in the live test),
and `.../system_ext/etc/init/giuliac-horae.rc` sets `persist.sys.horae.enable` 1 at boot complete, as
crDroid's `build.prop` does. Nothing of OnePlus's is in the repository. Why horae although it does not
throttle: OnePlus's charger, touch daemon and kernel read its surface temperature, which without it
reads 0 °C (the charger would see a cold phone; item 12's hot session was while charging, the battery
at 49 °C).

**After the image** (2026-11-28, `a94eb750...`): horae started by itself (`persist.sys.horae.enable` 1,
`/proc/shell-temp` 38.6 °C), thermal-engine with the 9 rules, `Boost1` activatable; Stray (app 0.3.59)
boosted through it ("6 of them through io.github.alphaliu01.utdeck.Boost1", the rest inheriting). The
maintainer: the boost works, but the throttling nerfs the CPU, the X4 most, while for UTDeck one core's
speed matters most (games run translated, the GPU more or less natively). In the run (UTDeck's sampler
every 2 s, the engine's log; 6 minutes):

| | Start | Within 40 s on |
| --- | --- | --- |
| Frame rate | 58.5 fps | 25 to 44, then a flat 30.0 for the last 3 minutes |
| X4 (cpu7) maximum | 3302 MHz | 1708 to 2553 MHz (load 84 to 99 %) |
| A720s (cpu2-4, cpu5-6) maximum | 3148, 2956 MHz | 1401 to 2380, 1075 to 2246 MHz |
| GPU maximum | 903 MHz | often 231 to 500 MHz |

- It started about 40 s after the game did: `skin-msm-therm` sits on the board near the chip and rises
  with the chip's power within seconds (horae's surface estimate stays about 11 °C below it).
- It swings: each `ss` rule steps its device one level every 2 s regardless of the others; the GPU went
  from level 9 to 1 in 16 s and back to 10 in the next 16, the CPU clusters likewise (195 actions in 6
  minutes).
- Every device is stepped alike, so the X4, flat out with the boost, loses as much as the GPU.

Where the fix belongs: the policy is the port's (the vendor gives none), so the order in which devices
give way is fixed here; which order suits the program in front (a translated game: keep the X4, give way
with the GPU and the A720s first) is UTDeck's to say, through a profile it asks for, as with item 17's
cap and item 7's plan for thermal profiles.

**The X4 last** (2026-11-28, the maintainer's choice of the fix here; a profile UTDeck could ask for is
left until a program wants another order). New rules:

| Stage | Set point | Released below | Devices |
| --- | --- | --- | --- |
| 1 | 55 °C | 53 °C | `gpu`, `cpu-cluster1` and `cpu-cluster2` (A720), `cpu-cluster0` (A520) |
| 2 | 62 °C | 59 °C | `cpu-cluster3` (X4), `device_perf_floor 2496000`: never below 2.5 GHz |

Sampling every 5 s instead of 2 (a slower step, less overshoot past the clear point), released 2 °C below
the set point instead of 3. Above this the vendor's own limits still apply to the X4 (`cpufreq-cpu7` at
90 °C on `cpu-1-2-1`, pauses at 108 and 110 °C). The floor's unit was checked live (a probe rule on
`cpu-cluster3` below the skin's temperature: policy7's maximum 3187, 2995, 2803, 2630, then 2496 MHz and
held, while the engine's level kept rising; released by hand after). The 5 rules live: all in the
engine's active settings, no parse errors.

Image: `ubuntu.img` `5fee09dd...`, `userdata-ut.img` `6431ba78...` (the new rules checked inside it).


### 8. Boost on touch and app start

Goal: the short clock floors Android gets from the perf HAL on a touch or an app start, for
Lomiri's first frames.

Planned steps: read how the perf HAL is called (`vendor.qti.hardware.perf2`, its hint IDs), then a
small client on the Ubuntu side, the same way stage 4 talks to other vendor services; measure
item 1's numbers with and without it.

## Part C: UTDeck and dolphin-ut on this phone

From [stage6-new-phone.md](stage6-new-phone.md), sections 2, 3, 6 and 7, in that file's order of
work. UTDeck's code lives in its own repository; this port carries what the phone needs (kernel,
udev rules, overlay files, vendor services).

### 9. UTDeck's stage 0 probe

Goal: UTDeck's read-only probe on this port (kernel features, KGSL, device access, memory), the
same checks it ran on stone and the Nothing Phone (1).

Planned steps: run it; record what differs from the other two phones; anything missing becomes an
item here (most of section 6's list is already known, see "Where it stands").

Implementation notes (2026-11-27): UTDeck's stage 0 was a set of checks, not one script. Its
section 1 checks are now `tools/phone-debug/utdeck-stage0.py` (read-only, as phablet: the kernel
configuration, system calls called directly through ctypes, sysctls, device nodes, CPUs, memory);
its section 2 is UTDeck's own `wlegl-probe.py`, run from a scratch copy that also asks for this
panel's sizes (1264x2780 and 2780x1264). Its sections 4 and 5 (Turnip, DXVK's features,
Geekbench) belong to items 10 and 14.

Results (2026-11-27), against stone's (UTDeck `stage0-probe.md`):

| # | Question | giuliac | stone | What it changes |
| --- | --- | --- | --- | --- |
| 1a | 4 KiB pages | yes | yes | |
| 1b | Address space | 39 bits | 39 bits | the same: Wine 11.15 or later, or `-static-pie` (UTDeck's bases are both fine) |
| 1c | Fast synchronization | **fsync possible** (`futex_waitv` present), esync possible, no NTSync | esync only | Proton's Wine can use fsync here; NTSync is item 21 |
| 1d | `userfaultfd` | **present**: plain call EPERM (`vm.unprivileged_userfaultfd` 0), but **`UFFD_USER_MODE_ONLY` works** as phablet | missing | Proton's fast write-watch path is open |
| 1e | User namespaces | yes (`unshare -Ur` gives uid 0) | yes | pressure-vessel possible |
| 1f | `/dev/uinput` | **rw for phablet** (root:plugdev 0660) | no access | touch controls can become a virtual gamepad |
| 1f' | `/dev/uhid` | root:root 0660, no access | root:3011 | only needed for HID-level virtual devices |
| 1g | `/dev/input/event*` | rw (android_input) | readable | |
| 1g' | `hidraw` | `CONFIG_HIDRAW` y, no node now (no pad); HID drivers for Sony, PlayStation, Nintendo, Steam, Microsoft built in | the same | permissions to check with a pad connected (item 12) |
| 1h | GPU device | `/dev/kgsl-3d0` 0666; `card0` and `renderD128` are the display controller's | the same | Turnip can open KGSL from any app |
| 1i | CPU | 2x Cortex-A520 (cpu 0-1), 5x Cortex-A720 (cpu 2-6), 1x Cortex-X4 (cpu 7); **LSE2 (`uscat`) and RCPC2 (`ilrcpc`)**, i8mm, bf16 | A55 and A78, no LSE2 or RCPC2 | FEX gets the instructions that make x86 memory ordering cheaper |
| 1j | Core parking | `core_ctl` **on for cpu 5-6 and cpu 7, minimum 0: the three fastest cores parked at idle**; off for cpu 0-1 and 2-4; `nproc` 8 | on for the little cluster, `nproc` 6 | thread pools see all 8 here, but a game may start on 5 active cores; items 6 and 8 (it may also be why System Settings scrolled at 42 fps, item 1) |
| 1k | Kernel | `PREEMPT`, HZ 250, `UCLAMP_TASK` and `UCLAMP_TASK_GROUP` y, **transparent huge pages `always`**, PSI y, `memory.reclaim` in phablet's cgroup | THP not set; `/proc/<pid>/reclaim` | small gains for FEX and big games; UTDeck's stage 5.3 reclaim can use the cgroup file |
| 1l | Memory | 11.5 GB, 8.8 GB available at idle; zram 6 GiB; swappiness 100; `overcommit_memory` 1; `mmap_min_addr` 32768 | 7.3 GB, zram 2 GB | |
| 1m | Others | `memfd_secret` missing; `clone3`, `pidfd_open`, `process_madvise`, `close_range`, `openat2`, `epoll_pwait2`, `io_uring` present; `binfmt_misc` built in, not mounted; open files 1024 soft, 1048576 hard | `close_range`, `openat2`, `epoll_pwait2` missing | |
| 1n | NPU | `/dev/adsprpc-smd` 0664 system: **read-only for phablet** | | item 22 |
| 2 | `android_wlegl` buffers | **pass**: version 2, no `zwp_linux_dmabuf_v1`; every size gives a linear buffer, stride rounded up to 64 px (1264 to 1280, 2780 to 2816), from the `qcom,system` heap, 2 fds (the second 32 KiB of metadata), mmap and `DMA_BUF_IOCTL_SYNC` work | pass, 22 ints | the handle has **26 ints** here (22 on stone); RGBA buffers are padded to a height rounded up to 32 rows (2784 for 2780, 736 for 720), still linear. UTDeck's patch reads fd[0] and the stride only: item 10 confirms it |

The load average at idle is about 3.5, from three vendor kernel threads that sleep in the
uninterruptible state (`usbtemp_kthread`, `ufcs_sm`, `smcinvoke_adci_thread`): counted in the load,
no CPU used.

Item 9 done: nothing in it stops UTDeck; the core parking goes to items 6 and 8, the pad's `hidraw`
permissions to item 12, the NPU node to item 22.

### 10. Turnip on the Adreno 750

Goal: Vulkan 1.3 through Turnip's KGSL backend on this GPU, presenting to Lomiri through
`android_wlegl`.

What is known: UTDeck's Turnip patches were only tested on Adreno 6xx (a6xx); the Adreno 750 is a7xx,
which upstream Turnip supports, but not yet with UTDeck's presentation path. Buffers shared with
Lomiri must be linear: a UBWC buffer would be read wrongly (stone's stage 0 checked this for its
Lomiri, stage6-new-phone.md section 2).

Planned steps:
1. `vulkaninfo` and Mesa's own tests (`deqp-vk` subsets) on KGSL, headless.
2. A Vulkan program presenting through `android_wlegl`: correct colours, no tearing, the buffer's
   layout checked (linear).
3. zink on Turnip for OpenGL, through Mesa's EGL (UTDeck's patch 0003), on Lomiri.
4. DXVK's own test (UTDeck's Direct3D 11 test program).

Implementation notes (2026-11-27): the driver is UTDeck's own build, `UTDeck/build/turnip`
(`tools/mesa-build/build-turnip.sh`: panxiao81/debian-mesa `adb4b85e82`, Mesa 26.2.5 with the
`android_wlegl` WSI patch, plus UTDeck's patches 0001 to 0006; library sha256 `664e9a88...`),
unchanged. As in UTDeck's stage 0, the phone has no standard Vulkan loader and no `vulkaninfo`
(only libhybris' `libvulkan.so.1.2.183`), so Ubuntu 24.04's arm64 `libvulkan1` and `vulkan-tools`
1.3.275 were unpacked on the PC and put in the test folder (`/home/phablet/utdeck-probe/vk/`); the
driver is chosen with `VK_DRIVER_FILES` and its ICD file, the loader with `LD_LIBRARY_PATH`.
Nothing system-wide changes.

Step 1 (2026-11-27), as phablet over adb:
- `vulkaninfo`: one device, **"Turnip Adreno (TM) 750"**, API **1.4.354**, driver Mesa 26.2.5
  (`git-adb4b85e82`), conformance 1.4.0.0, 185 device extensions. No driver errors.
- Presentable surface on Lomiri (`VK_KHR_wayland_surface`): 4 formats, all RGBA (R8G8B8A8 SRGB
  and UNORM, UTDeck's patch 0005); present modes MAILBOX and FIFO; `minImageCount` 4.
- DXVK 2.7.1's required features (`UTDeck/tools/ut-probe/dxvk-check.py` against DXVK's
  `dxvk_device_info.cpp`): **41 of 41**, Vulkan 1.3 and 256-byte push constants: ok.
- Beyond 2.7.1: `storageBuffer16BitAccess` and `storageBuffer8BitAccess` **present** (missing on
  stone's Adreno 619, where they kept DXVK at 2.7.x), so DXVK 3 is possible here;
  `descriptorBuffer` and `nullDescriptor` present (VKD3D-Proton); `shaderFloat64` absent (DXVK
  does not need it).
- Full dumps in the phone's test folder (`turnip750-vulkaninfo.txt`, the JSON `VP_VULKANINFO_...`),
  not committed. Mesa's `deqp-vk` subsets are left for a later look, if a game shows a driver bug.

Step 2 (2026-11-27): `vkcube-wayland --c 1200 --present_mode 2` (FIFO) on Turnip, presenting
through `android_wlegl`, with `fps-panel.py` beside it (the screen on, the phone on the charger):
- 1,200 frames in 10.40 s; the panel committed **119.2 to 119.8 frames a second** for the whole run
  (the first and last seconds partial); GPU 231 MHz, 57 % busy.
- **0.73 s of CPU in all, about 0.6 ms per frame** (7 % of one core), against 25 ms per frame for
  stone's software presentation before the patch: the frames go to Lomiri without CPU copies.
- The maintainer: colours and the logo right, smooth, no tearing. So the 26-int buffer handle
  (item 9) is read correctly, and the buffers are linear.

Step 3 (2026-11-27): zink on Turnip, through Mesa's EGL (UTDeck's build `UTDeck/build/zink`, the
same Mesa with patches 0001 to 0005), set up in `/home/phablet/utdeck-probe/zink/` as UTDeck's stage
1.3 did (`lib/`, a glvnd vendor file, an ICD file, `env.sh`); the one difference here:
`LD_LIBRARY_PATH` also puts our Vulkan loader before libhybris' `libvulkan.so.1`. Test program:
UTDeck's `gltest`.
- Headless: OpenGL **4.6 core** and OpenGL ES **3.2**, renderer "zink Vulkan 1.4 (Turnip Adreno (TM)
  750)"; the triangle 0 pixels wrong, the compute shader 0 values wrong, no GL errors, in both.
- On screen (the window 1264x2708, below the indicator panel), 1,200 frames each; the maintainer:
  all three looked the same, right and smooth:

| Run | Frame rate (median frame time) | Frames per band (6-10.5 / 10.5-14 / 14-20 ms) | Committed per second | CPU per frame |
| --- | --- | --- | --- | --- |
| zink, OpenGL 4.6, swap interval 1 | 74.7 fps (13.15 ms) | 1 / 884 / 282 | about 76 | 1.61 ms |
| zink, OpenGL ES, interval 1 | 74.1 fps (13.23 ms) | 0 / 842 / 325 | about 77 | 1.65 ms |
| vendor Adreno GLES through libhybris, interval 1 | 117.5 fps (8.31 ms) | 1,163 / 5 / 0 | 120 | 0.89 ms |

- So zink waits about 5 ms more per frame than the vendor driver when it waits for vsync: UTDeck's
  stage 1.4 found why (Mesa's EGL for zink, `dri2_wl_kopper_swap_buffers_with_damage`, waits for
  its frame callback before it sends the frame's GPU work). On this phone Lomiri itself answers in
  time (the vendor driver and native Turnip reach 120), so that wait is zink's own.
- UTDeck's game defaults (no vsync wait, `vblank_mode=0` / interval 0, and a frame limiter), zink
  GLES, 600 frames each:

| Run | Frame rate (median) | Frames per band (<6 / 6-10.5 / 10.5-14 / 14-20 ms) | Committed per second | stone (UTDeck stage 1.4, M3) |
| --- | --- | --- | --- | --- |
| interval 1, `--flush` | 80.6 fps (12.20 ms) | 0 / 5 / 516 / 46 | 80.2 to 81.5 | 51 to 55 |
| interval 0, limiter 60 | 60.0 fps (16.63 ms) | 0 / 0 / 7 / 562 | **59.5 to 59.7** | 59.6 to 59.9, less even |
| interval 0, limiter 90 | 90.0 fps (11.27 ms) | 0 / 202 / 356 / 11 | **89.4 to 89.7** | 86 to 89.5 |
| interval 0, limiter 120 | 120.0 fps (8.32 ms) | 17 / 525 / 27 / 0 | **115.5 to 119.9** | 101 to 107 |

  UTDeck's defaults hold here and work better than on stone: steady 60 and 90, and 120 nearly
  reached. 120 becomes a real target for light games on this phone.

Step 4 (DXVK's Direct3D 11 test) needs UTDeck's Wine runtime: it moves to item 13.

Item 10 done (steps 1 to 3): Turnip on the Adreno 750 creates a device with DXVK's features, presents
through `android_wlegl` at 120 Hz without CPU copies, and zink gives OpenGL 4.6 and ES 3.2 on it.

### 11. Lomiri's Wayland protocols, touch and input

Goal: Wine's Wayland driver works as UTDeck's patches expect.

Planned steps: check the protocols Lomiri offers here against UTDeck's patches (no `wp_viewporter`,
no relative pointer, no pointer locking, no text input on Mir 1: the same as stone, or better);
touch through `wl_touch` (Wine's first finger as the mouse, patches 0002 and 0025); a mouse's side
buttons (lost inside Lomiri on the Nothing Phone (1) although the kernel sees `BTN_SIDE` and
`BTN_EXTRA`).

### 12. Device access, memory and per-phone names

Goal: UTDeck's runtime starts here without workarounds.

Planned steps:
1. Already fine: KGSL, the dma-buf heaps, `uinput`, zram, cgroup v2 with the memory controller,
   `futex_waitv` (Wine's fsync).
2. To check: `hidraw` and `/dev/input/*` for controllers; `memory.reclaim` in phablet's cgroup
   (stage 5.3 of UTDeck had to use `/proc/<pid>/reclaim` on 5.4); the GPU's kgsl files readable for
   the overlay (`/sys/class/kgsl/kgsl-3d0/`).
3. UTDeck's sampler and boost: this phone's four CPU clusters (`policy0`, `policy2`, `policy5`,
   `policy7`; the sampler broke on the Nothing Phone (1) by assuming stone's `policy6`) and its
   thermal sensor names (item 7).
4. Missing pieces are added here as udev rules or overlay files, never by loosening the vendor's
   own nodes beyond what UTDeck needs.

### Item 12: Stray held at 24 to 30 fps, UTDeck's boost refused (2026-11-28)

The maintainer: Stray (Direct3D 11 through DXVK, MAILBOX, no frame limit, overlay Full) runs at about
24 to 30 fps at any resolution, although this phone should have about 5 times the CPU and 15 times
the GPU of the Nothing Phone (1). Seen during the game (read-only, then one runtime test):

- **No thread is saturated.** Over 3 s: `RenderThread` 47 % of a core (cpu3), `dxvk-cs` (DXVK's
  command thread) 31 % on **cpu1, a Cortex-A520**, the game thread 27 % (cpu6), the task threads
  16 % and less; 185 % in all. The A520s (cpu0-1) were the busiest cluster (68 %), the prime core
  (cpu7, X4, 3.3 GHz) idle at its 672 MHz minimum. The GPU 70 to 80 % busy at 578 of 903 MHz.
- **UTDeck's boost is refused on this kernel.** `utdeck-boost.py` (stage 3.5: `uclamp_min` 1024 on
  the game's threads every 2 s, as phablet) was running, but every thread read `uclamp.min 0`:
  `sched_setattr` with the clamp flags gives EPERM. This Android 6.1 kernel refuses clamp changes
  without `CAP_SYS_NICE` (`user_check_sched_setscheduler` in `kernel/sched/core.c`: "Can't change
  util-clamps"); stone's and the Nothing Phone (1)'s older kernels do not, so the boost worked there.
  Without it, WALT keeps threads that are each well below a full core on the small cores.
- **The vendor caps the clocks for Android's performance HAL to lift.** `/proc/sys/walt/sched_fmax_cap`
  is `1804800 2707200 2707200 2147483647`: the A520s held at 1.8 of 2.27 GHz, both A720 clusters at
  2.7 of 3.15 and 2.96 GHz, the prime core uncapped. Set by the vendor's
  `init.kernel.post_boot-pineapple_default_2_3_2_1.sh` ("maximum frequency ... when load is not
  detected"); `sched_fmax_cap` is one of the resources of the vendor's performance HAL
  (`vendor/etc/perf/commonresourceconfigs.xml`, `perf2-hal` running), which on Android lifts it on the
  framework's hints (a game in front). Ubuntu Touch sends no such hints, so the cap never lifts. Not
  changed (a vendor value).
- **Hot.** The CPU sensors 79 to 94 °C, `skin-msm-therm` 63 °C (after about 9 minutes of play,
  charging). UTDeck's sampler finds none of this phone's thermal zones ("0 CPU zones, 0 GPU zones, skin
  none": the names here are `cpu-1-2-0`, `cpuss-0`, `gpuss-0`, `skin-msm-therm`; item 12, step 3).

The test (runtime only, the maintainer's game running): UTDeck's own boost (`uclamp_min` 1024 on the
game's 103 threads and the wineserver's) applied as root, then switched off and on three times, 8 s
each, the frame rate from the game's `.frames` file:

| Round | Boost off | Boost on |
| --- | --- | --- |
| 1 | 30.1 fps | 37.6 fps (prime 3244 MHz, GPU 770 MHz) |
| 2 | 30.8 fps | 40.4 fps (prime 1939 MHz, GPU 834 MHz) |
| 3 | 33.1 fps | 41.3 fps (prime 2112 MHz, GPU 834 MHz) |

25 to 30 % more with the boost UTDeck already asks for; the prime core then takes the task threads and
`dxvk-cs` moves to an A720, and the GPU clocks up with the frame rate. The prime core's clock fell
from 3244 to about 2 GHz over the rounds (heat). The boost was left on for the rest of that run.

**What the A520s do** (the maintainer: they should be avoided, for their delay). The scheduler's
switches on cpu0-1 for 3 s (`sched_switch` with the trace's CPU mask set to 0-1, restored after), the
boost on: each about 50 % busy, Stray's own threads 0.7 % (with the boost they have left). The rest:
`pulseaudio` 8.0 %, Lomiri (its scene graph render thread) 6.3 %, the vendor's display composer HAL
5.8 %, Mir's system compositor (USC, `Mir/Comp`) 4.5 %, Steam 2.2 %, `winedevice.exe` 2.0 %,
`thermal-engine` 1.5 %, `kgsl_hwsched` 1.2 %; and 59 % of all interrupts land on cpu0-1. So every
stage between a game's frame and the panel runs partly on A520s (item 17's 19.5 ms from hand-over to
commit). Nothing keeps them off: `cpu_capacity` marks the A520s (379, the A720s 867 and 923, the X4
1024), but Lomiri, USC and the composer are allowed on 0-7, and the Android side's `top-app` and
`foreground` cpusets are empty (the composer sits in the root cpuset). cgroup v2 offers `cpuset`.

Pinned off them at runtime (`taskset` on every thread of Lomiri, USC, the composer and the game's
18 processes, 2-7 against 0-7, three rounds of 8 s, put back to 0-7 after): 54.9 / 44.6 fps (a scene
change), 28.0 / 29.8, 29.3 / 29.7: no difference in the frame rate that shows, but by then the phone was
thermally limited (skin 69 °C, battery 49 °C, CPU 90 to 94 °C, GPU 86 °C, a cooling step on cpu7, every
A720 at the vendor's 2707 MHz cap, about 29 fps even with the boost), so the frame rate is not the
measure; item 17's hand-over to commit latency is, with a cool phone.

**The boost, permanently** (2026-11-28, the maintainer: apply the fix). A root service in UTDeck's
namespace, `io.github.alphaliu01.utdeck.Boost1` (`overlay/system/usr/libexec/giuliac/boost-service.py`,
`giuliac-boost.service`, started by D-Bus on the first call and ended after 5 minutes without one; its
D-Bus policy lets any local user call it): `ClampThreads(u util_min, au tids) -> (u done, u refused)` sets
`uclamp_min` on each thread, keeping its policy, nice value and `uclamp_max`, only on threads whose real
and effective user are the caller's, so it does nothing a user could not do to their own threads on a
kernel without that check. UTDeck's `utdeck-boost.py` (in UTDeck's repository) hands the threads the
kernel refuses with EPERM to it, once per pass, when the phone offers it; elsewhere as before (app
0.3.59). Live (the service by hand, its policy bound at runtime): a test process's 6 threads got
`uclamp.min 1024` ("6 of them through io.github.alphaliu01.utdeck.Boost1"); pid 1 (root's) was refused
(0 done, 1 refused) and kept 0.

Asked before: To decide with the maintainer: how UTDeck's boost gets `CAP_SYS_NICE` here (a root service applying it
to a game's process on request, in UTDeck's namespace like item 17's interface, or the port's own
helper), and whether the WALT cap is lifted while a game holds the panel, as Android's performance HAL
does (a vendor value: only with the maintainer's OK).

### 13. UTDeck's runtime and app

Goal: UTDeck installed as on the other phones: the runtime (Wine, FEX, Box64, DXVK, VKD3D-Proton),
the app, Steam.

Planned steps: install from UTDeck's build; run its console test in all four architectures and
its first-start checks; DXVK's Direct3D 11 test (moved here from item 10, step 4); Steam's library
on userdata.

### Item 13: the app installed (2026-11-27)

UTDeck's newest click (0.3.57) predated UTDeck's last commits (it was built from uncommitted work on
2026-11-25 at 02:07; since then the picture scaling choice, the input test programs and item 17's
`game-run.sh`), so a new one was built from UTDeck's tree at `83f8e03`: the version raised to 0.3.58
in `app/CMakeLists.txt` (as UTDeck's own commits do), `tools/app-build/build.sh` and
`build-click.sh` (`utdeck.alphaliu01_0.3.58.2x_arm64.click`, framework `ubuntu-touch-24.04-2.x`;
checked inside it: the bundled `game-run.sh` is the repository's, with `RequestCap`), installed with
`tools/app-build/install-click.sh` (the click service over adb): `/opt/click.ubuntu.com/utdeck.alphaliu01/current`
is 0.3.58.2x. Room: 198 GB free on userdata, 11 GB of memory. Next: the app's first-time setup (the
runtime from UTDeck's release `runtime-11.16-20261124.2`, Xvfb, Steam and its QR code sign-in), by the
maintainer on the phone; its logs in `~/utdeck-probe/setup-*.log`.

### 14. The first game numbers

Goal: a Direct3D 11 game measured with UTDeck's overlay, the first number for this phone, against
the Nothing Phone (1)'s (Ys IX, Stray and Need for Speed ran at 14 to 18 fps there, the reason this
phone was chosen).

Planned steps: the same games and spots as UTDeck's stage 4.10 game round; frame rate, GPU and CPU
clocks, temperatures, current; with items 6 and 7's settings at stock first, then tuned.

### 15. dolphin-ut

Goal: the Dolphin emulator runs here as on stone (roadmap's former stage 6, step 3).

Planned steps: install dolphin-ut's build; a GameCube and a Wii title; its Vulkan backend on
Turnip and its OpenGL backend on the vendor's driver, compared.

### 16. Firmware pinned

Goal: the vendor and modem builds the port and UTDeck's numbers depend on stay as recorded.

Already done in stage 0 (the crDroid build and ColorOS firmware archived) and kept by turning the
phone's updates off; this item only checks it again before item 14's numbers are published.

## Part D: the display for games

### 17. Level 1: the refresh rate follows the frame cap

Goal: a cap of 30 shows on 60 or 120 Hz, 40 on 120 Hz (three refreshes a frame), 45 on 90 Hz, 60 on
60 Hz: even frame times at the cap, as the Steam Deck does (stage6-new-phone.md section 3; UTDeck's
`stage5.2-frame-limiter.md`).

Planned steps: UTDeck's frame limiter asks for a rate; item 3's switch sets the panel's mode while
the game is in front and puts it back after. Mir reads the rate at start, so first measure whether
a running game follows a live switch (stone: running clients keep their old pacing); if not, Mir
needs to re-read it (item 2's rebuild).

### Item 17 measured: a running client, a live switch, and what makes a cap even (2026-11-27)

Tools: `tools/phone-debug/frame-pacing/` (each script says how it is run). The client is UTDeck's
`gltest` in its game mode (`--gles --interval 0`, no vsync wait, its own limiter sleeping to absolute
deadlines, as MangoHud's "early" method does), on the vendor EGL under Lomiri. A frame is "even" when
the interval between frames retired to the panel (`retire_frame_event`) is the expected number of
refreshes; a "slip" is one refresh more or less (it comes in pairs: one frame late, the next on time).
The panel config was set through the vendor service directly (transaction 6), not saved; every run
ended on config 0 (120 Hz), the service's saved rate (120) untouched.

**1. A running client follows a live switch.** With item 3's Mir patches the switch needs nothing from
the client: a 45 fps client at 120 Hz retired frames 25.0 / 16.5 ms apart (151 / 71, the judder of 45 on
120); switched live to 90 Hz without restarting, 204 of 225 frames came 22.2 ms apart (2 refreshes
each). 30 and 60 fps switched live to 60 Hz: 151 of 151 and 300 of 300 even. So the plan's question is
answered: no further Mir change is needed for the switch itself.

**2. The panel's rates are not the nominal ones.** The slips at 90 Hz came in bursts every 8 s. The
vendor reports the nominal periods (`getDisplayAttributes`: 8,333,333, 16,666,666 and 11,111,111 ns);
the panel's vsync timestamps, on the same monotonic clock the limiter sleeps on, give (`te-period.py`,
6 s each, with the client running):

| Config | Nominal | Measured period | Measured rate |
| --- | --- | --- | --- |
| 0 (`sdc_fhd_120`) | 120 Hz | 8.3209 ms | 120.179 Hz |
| 1 | 60 Hz | 16.6418 ms | 60.090 Hz |
| 2 | 90 Hz | 11.0949 ms | 90.131 Hz |
| 3 (`oplus_fhd_120`) | 120 Hz | 8.3209 ms | 120.180 Hz |

About 0.15 % fast. A cap of 45.000 on 90.131 Hz moves its phase against the panel by one refresh every
8 s, and while it crosses a refresh edge frames slip: 102 of 900 frames in 20 s, in bursts at 2 to 3 s,
10 to 11 s and 17 to 19 s. A cap must be the measured rate divided by n (45.0657, not 45). MangoHud
accepts that: `fps_limit` in its settings file is a float (`std::stof`; v0.8.4's `parse_fps_limit`), its
frame time `1e9 / fps` in nanoseconds; only its environment variable `MANGOHUD_FPS_LIMIT` truncates to
an integer.

**3. With the exact rate, the phase decides.** Caps at the exact rates, 20 s each: 45.0657 on 90 Hz, 6
slips of 901; 30.0449 on 60 Hz, 2 of 601; but 40.0599 on 120 Hz, **186 of 801**: with no drift, the
limiter's phase stays where it happened to start, here near an edge. So `gltest` got a test option
(`gltest-vsync-lock.patch`: `--lock PERIOD_NS N OFFSET_NS`, deadlines every N refreshes at a fixed offset
after a vsync timestamp read from `/sys/class/drm/sde-crtc-0/vsync_event`, which is world-readable), and
the offset was swept (`lock-sweep.sh`, 6 s per offset; slips per about 240 frames):

| 120 Hz, cap 40 (offset in ms) | 0: 2 | 1: 0 | 2: 4 | 3: 6 | 4: 44 | 5: 106 | 6: 98 | 7: 9 | 8: 0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **90 Hz, cap 45** | 0: 16 | 2: 91 | 3: 79 | 5: 2 | 7: 2 | 8: 0 | 9: 6 | 10: 12 | |
| **60 Hz, cap 30** (of 180) | 0: 0 | 3: 2 | 5.5: 2 | 9: 0 | 12: 78 | 14: 5 | | | |

**4. Why: Lomiri commits a fixed time after the client's swap.** The display driver's event log
(`lock-trace.sh`: 4 s, the trace clock set to `mono` for the run and put back to `local` after;
`trace-analyze.py`), per frame:

| | 120 Hz, offset 1.3 ms | 90 Hz, offset 8 ms (good) | 90 Hz, offset 2.5 ms (bad) |
| --- | --- | --- | --- |
| client swap to the composer's commit (`atomic_commit`) | 19 ms (17 to 23) | 20 ms (16 to 23) | 19 ms (17 to 22) |
| commit after the panel's TE | 3 to 5.5 ms | 4.5 to 9 ms | about 10.5 ms (period 11.1) |
| commit to transfer (`wr_ptr`) | 3 to 6 ms | 3 to 6 ms | 9 to 12 ms |
| frames retired (refreshes apart) | 3: 154, slips 6 | 2: 135, slips 0 | 2: 133, slips 24 |

Lomiri composes and commits about 19.5 ms (plus or minus 3) after the client hands a frame over,
whatever the panel's phase: two refreshes or so of composition latency (Mir's present path waits for
the previous frame's present fence, `real_hwc2_wrapper.cpp`; the rest is in Lomiri, not traced
further). The client's phase therefore sets the commit's phase, and a commit has to arrive before the
next TE (minus about 0.7 ms) or its frame waits one refresh more. One model fits every sweep: the
best deadline offset is (P / 2 minus 20.25 ms) modulo the period P (19.5 ms to the commit, the
limiter's 0.4 ms wake-up, half the 0.7 ms margin), about 0.55 ms at 120 Hz, 7.5 ms at 90 Hz and 4.7 ms
at 60 Hz (the 60 Hz slips predicted at 13 ms, seen at 12). The delay moved by about 1 ms between
sessions, so a fixed calibration is approximate.

**5. 120 Hz has little room.** Lomiri's spread (17 to 23 ms, 6 ms) nearly fills the 120 Hz slot (8.3 ms
less the 0.7 ms margin): 20 s locked at the best offset still slipped 59 of 801 frames at cap 40 and 70
of 602 at cap 30 on 120 Hz, while 30 on 60 Hz slipped 6 of 601. So the lowest panel rate that the cap
divides is the better choice (more room and fewer refreshes, so less power), not the highest one as
proposed under item 18's Q-Sync notes: 30 and 60 on 60 Hz, 45 on 90 Hz, 40 only on 120 Hz.

What this means for the design (to be agreed with the maintainer):
- The service reports each mode's measured period (nanoseconds), not a rounded rate, and gives the
  exact cap for a request (45.0657).
- A limiter that wants even frames locks its deadlines to the panel's vsync at an offset; the service
  gives the vsync reference (a recent vsync timestamp and the period) and the offset. MangoHud's limiter
  has no such option: a small MangoHud patch in UTDeck.
- 40 fps (120 Hz) stays a few percent uneven until Lomiri's composition latency spread is smaller; that
  is Lomiri's own (or a direct display plane for the game: item 18, step 2), not the panel's.

The maintainer's decisions (2026-11-27): the interface in UTDeck's namespace
(`io.github.alphaliu01.utdeck.DisplayTiming1`), so any port can offer it and UTDeck never names a phone;
and the phase lock in UTDeck too (a MangoHud patch).

### Item 17, the service: `io.github.alphaliu01.utdeck.DisplayTiming1` (2026-11-27)

`overlay/system/usr/libexec/giuliac/display-config.py` (item 3's service, one process) now offers two
interfaces: `io.giuliac.Display1` for the slider as before, and the display timing interface for games,
with its D-Bus policy (`io.github.alphaliu01.utdeck.DisplayTiming1.conf`: root owns it, any local user
may call it) and `/run/utdeck` from the unit (`RuntimeDirectory=utdeck`). The service's docstring is the
interface's description; in short:

| Member | What |
| --- | --- |
| `Modes` (a(dt)) | each mode's measured rate and period (ns): 60.0897 / 16641800, 90.1315 / 11094900, 120.179 / 8320900 |
| `RefreshPeriod` (t) | the active mode's period |
| `VariableRefresh` (b), `VariableRange` (dd), `VariableGrid` (t) | VRR, its range, the grid its refreshes snap to (0 = free timing); false here except in the test mode |
| `TimingFile` (s) | `/run/utdeck/display-timing` |
| `RequestCap(d fps, u pid) -> (d cap, d rate, t period, u id)` | the lowest mode the cap divides (within 1 %), the exact cap (45 gives 45.0658 on 90.1315 Hz); held until process `pid` ends (0: until the caller leaves the bus) or `Release(id)`; the newest request wins, the user's rate comes back after the last; no mode fits (28, 48): nothing changes, cap = fps |
| `Release(u id)` | ends a request |
| `GetVsync() -> (t vsync, t period, t offset)` | a recent vsync (CLOCK_MONOTONIC ns), the period, the hand-over offset |

The timing file exists only while a request holds the panel, rewritten about once a second (`period_ns`,
a fresh `vsync_ns`, `offset_ns`); a limiter in the game's process re-reads it each second and snaps each
deadline to `vsync_ns + offset_ns + k * period_ns`. The offset is item 17's (P / 2 minus 20.25 ms) modulo
P. While a request holds the panel the service watches the panel's vsync timestamps (only then: the
watch wakes the service on every refresh) and refines the measured periods: the trimmed mean of
intervals of one period, smoothed (single measurements spread by about 100 ppm, as the vsync interrupt
is switched on and off with the compositor; with the file re-read every second that moves the phase by
0.1 ms at most), kept in `/var/lib/misc/giuliac-display-periods` once the last request ends (no writes
during a game). A first version that counted gaps of several periods was off by up to 230 ppm.

The test mode (plan step 4): while `/run/giuliac-display-vrr-test` exists (root only), the interface
reports VRR from 30 Hz to 120.179 Hz on the 8320900 ns grid, and a request runs config 3 with Q-Sync
mode 3 and OnePlus's 30 Hz minimum (`0x5C00001E`); at release the minimum goes back to 0, Q-Sync off,
then the mode. The timing file then gives the grid (with free timing, `VariableGrid` 0, a port would
offer no file: nothing to snap to).

The user's slider while a game holds the panel: the rate is kept (and saved) and set when the last
request ends, so a game's mode is never changed under it.

Live (2026-11-27; the new script and a combined D-Bus policy bind-mounted from a tmpfs, D-Bus's
configuration reloaded, the service restarted; gone at the next boot): as phablet, `RequestCap` 45, 30,
40, 60, 28, 48 gave 45.0658 on config 2, 30.0448 and 60.0897 on config 1, 40.0598 on config 0, 28 and 48
unchanged; the timing file appeared (0644, root), went away and the panel came back to the user's 120 Hz
when the holding process ended; an unknown pid was refused before anything was held; a client holding a
request on the bus released it by `Release` and by leaving. The test mode: during a request the
connector's `qsync_mode` 1 and `qsync_min_fps` 30, after it 0 and 0, 120 Hz.

The whole chain as UTDeck will use it (`cap-e2e.sh`: `RequestCap` held by the script, then `gltest` with
the exact cap and `--timing /run/utdeck/display-timing`, the algorithm of the MangoHud patch to come;
20 s each, slips of one refresh):

| Cap | Mode | Integer cap, free phase (before) | Exact cap, snapped to the timing file |
| --- | --- | --- | --- |
| 30 | 60 Hz | 70 of 602 (30 on 120 Hz) | 6 of 601, 0 of 601, 0 of 601 |
| 45 | 90 Hz | 102 of 900 | 16 of 901, 10 of 902, 12 of 901 |
| 60 | 60 Hz | | 1 of 1201, 0 of 1201 |
| 40 | 120 Hz | 19 of 199 (5 s) | 28 of 801, 18 of 802 |

30 and 60 fps are even (0 to 1 %), 45 nearly (1 to 2 %), 40 a little less (2 to 3.5 %, Lomiri's spread
on the 120 Hz slot). Next: UTDeck's side (a MangoHud limiter patch reading the timing file, and
`game-run.sh` calling `RequestCap` with the game's process and writing the exact cap as `fps_limit`),
tested here once UTDeck is installed (item 13).

Image: `ubuntu.img` `5671f640...`, `userdata-ut.img` `e13279d6...` (checked inside it: the service, the
unit with `RuntimeDirectory=utdeck`, the D-Bus policy; stage 4 item 16's `bluetooth.ko` as before).

### Item 17, UTDeck's side and a phase found per game (2026-11-27)

**MangoHud's limiter random-walks.** UTDeck's MangoHud (v0.8.4, `fps_limit_method=early`) sleeps
relative to the end of its last sleep, not to absolute deadlines, so its phase against the panel
wanders even at the exact cap. `vkcube` on Turnip (UTDeck's probe; MAILBOX, as games run), MangoHud
loaded hidden, `fps_limit=45.0665` from `RequestCap` (`mangohud-run.sh base`): **457 of 1352 frames off
(34 %)**. So UTDeck got a MangoHud patch: `tools/mangohud-build/patches/0004-fps-limit-on-the-display-s-refresh-grid.patch`
(in the UTDeck repository): with `UTDECK_DISPLAY_TIMING` naming the timing file, each deadline is the
last one plus the target, snapped to the nearest `vsync_ns + offset_ns + k * period_ns`, the file
re-read every 250 ms; no file, the limiter as before. And `tools/ut-probe/game-run.sh` calls
`RequestCap` with its own process (it waits for the game, so the request lasts as long as the game;
the reply is cut, so the game's arguments in `"$@"` stay), writes the exact cap as `fps_limit` and
exports `UTDECK_DISPLAY_TIMING`; no service (other phones): as before. Checked on the phone with the
block cut out of the script: limit 45 became 45.0609 with the file, 28 stayed 28, off did nothing,
the panel back at 120 Hz after.

**The best phase depends on the game.** With the patch and the model's offset (7.49 ms at 90 Hz),
`vkcube` still lost 41 of 270 frames. Swept with its own timing file (`mangohud-sweep.sh`, 6 s each):

| Offset (ms) | 0 | 1.5 | 3 | 4.5 | 6 | 7.5 | 9 | 10.5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `vkcube` on Turnip through MangoHud, slips of about 270 | 4 | 0 | 0 | 14 | 62 | 143 | 59 | 4 |

The bad zone is centred at 7.5 ms, where `gltest` on the vendor's GLES was cleanest: Turnip's present
path takes about 5.5 ms longer to reach Lomiri. One offset cannot serve every game, and the client
cannot see the panel. The service can: it watches the frames retired to the panel
(`retire_frame_event`) while a request holds a mode.

**The phase search** (`PhaseTuner` in the service): after a warm-up (two 1 s windows in a row with the
game's frames within 30 % of its cap, at most 15 s; before that the frames are Lomiri's or the game's
start-up), it sets 8 offsets over one period in turn (the model's first), each for 0.5 s to settle and
1.2 s to count frames whose interval is not the cap's whole number of refreshes; a window that is not
the game's at its cap is measured again (up to 3 times). It keeps the offset whose neighbourhood is
cleanest (each share smoothed 1, 2, 1 with its neighbours: one late frame is already 3 to 5 % of a
window), then watches 5 s windows and searches again if frames slip clearly more than the search found
there (3 % and 5 points above, at most every 30 s). About 14 s of mixed phases at a game's start. Two
earlier versions were worse: one picked the middle of the longest run of windows under 2 % (noisy,
next to the bad zone), and both counted the first window, before the game runs (85 to 91 % "off" at the
model's offset, every time).

Also changed: a measured period replaces the one in use only beyond 500 ppm (live measurements sat
about 130 ppm above the 6 s measurement with the vsync on throughout, and drifted the stored value; a
port starting from the nominal periods, 1500 ppm off here, is still corrected); a request that no mode
fits (28 fps) gets no timing file and no search, so its limiter keeps its own timing. The test
`gltest` re-reads the file every 250 ms too.

After the search (frames 20 s on of 40 s runs; `mangohud-run.sh grid` and `cap-e2e.sh`):

| Client | 30 fps, 60 Hz | 60 fps, 60 Hz | 45 fps, 90 Hz | 40 fps, 120 Hz |
| --- | --- | --- | --- | --- |
| `vkcube`, MangoHud with patch 0004 | 2 of 601, 0 of 601 | 1 of 1201 | 17 of 902, 2 of 902 | 2 of 802 |
| `gltest` (the same algorithm) | | | 10 of 903 | 2 of 802 |
| `vkcube`, UTDeck's MangoHud as it is (exact cap) | | | 457 of 1352 (whole run) | |

The two clients' bad zones were found where they are (`vkcube` 7.5 to 10.3 ms, `gltest` 10.3 to 0.6 ms at
90 Hz), and 40 fps on 120 Hz is even now too (with the model's offset: 2 to 3.5 %; with `vkcube` and an
earlier version of the search: 3 to 21 %). The VRR test mode and the requests' lifetimes as before.

Left for when UTDeck runs here (item 13): a real game through `game-run.sh` with the runtime's MangoHud
built with patch 0004 (its next runtime release); Steam's own launch (`steam-in-container.sh`) is a
separate path, not changed yet. The phone's stored periods (written by the test versions) were deleted
after the tests, so the shipped calibration applies.

Image: `ubuntu.img` `945f3085...`, `userdata-ut.img` `47fedfa3...` (the service as tested last, checked inside
it; the D-Bus policy and stage 4 item 16's `bluetooth.ko` as before).

### 18. Level 2: Q-Sync

Goal: during a game the panel refreshes when a frame arrives, between 30 Hz (the panel's Q-Sync
minimum) and the mode's rate, so an uncapped game at 47 fps shows 47 even frames.

Planned steps (stage6-new-phone.md section 3):
1. Call `setQsyncMode` from the Ubuntu side (a small binder client through libhybris, or in the
   compositor), on when a game is in front, off after.
2. Read how Mir's Android platform schedules commits: it must commit as soon as the game's buffer
   arrives, not on a fixed vsync tick; best with the game's buffer going straight to a display plane
   (no extra copy by Lomiri).
3. Below 30 fps: show frames twice (LFC), or keep the cap above the minimum.

Hardware safety: only the vendor's own modes and Q-Sync, switched through the vendor's own service;
panel timings, voltages and the device tree are not changed.

### Q-Sync on this panel (2026-11-27)

Tools: `drmprops.py` (a DRM object's properties through libdrm, as root, read-only: the panel
connector is 69, its CRTC 199), `retire-watch.py` (the intervals between frames retired to the panel,
from `/sys/class/drm/sde-crtc-0/retire_frame_event`), `vsync-watch.py` (the panel's TE). The client:
UTDeck's `gltest` in its game mode (`--interval 0 --limit 47`, MAILBOX-like, no vsync wait) on the
vendor EGL, which keeps 47.0 fps steadily (432 of 449 frames 20 to 30 ms apart).

- `setQsyncMode(int disp, QsyncMode)` (transaction 39; the proxy writes the display, then the
  mode): display 0 is the panel (1 gives exception -3); mode 1 (`WAIT_FOR_FENCES_ONE_FRAME`) leaves
  the connector's `qsync_mode` at 0, **mode 3 (`WAIT_FOR_COMMIT_EACH_FRAME`) sets it to 1**, the
  kernel's continuous Q-Sync (`SDE_RM_QSYNC_CONTINUOUS_MODE`); mode 0 back to 0. `qsync_min_fps`
  stays 0 (the driver then uses the panel's 30, `qcom,mdss-dsi-qsync-min-refresh-rate`).
- The panel (`AA577 P 3 A0020`, DSC command mode) has `qcom,qsync-enable`, a 30 Hz minimum, and OnePlus's
  ADFR (`oplus,adfr-config = <0xe51>`, its high-precision modes on). In command mode the driver's
  Q-Sync widens the tear check's window (`_get_tearcheck_cfg`, OnePlus's ADFR can replace its minimum,
  "osync window"); the panel's own TE keeps its beat.
- **Config 0 (`sdc_fhd_120`)**: Q-Sync off and mode 3 give the same: frames retired 25.0 ms (131) and
  16.5 ms (104) apart, so 2 and 3 refreshes in turn, the usual judder of 47 fps on 120 Hz; the TE at
  8.32 ms. Q-Sync has no visible effect.
- **Config 3 (`oplus_fhd_120`, the second 120 Hz config)**: the one timing with an "osync" table
  (`oplus,adfr-osync-hw-stabilize-frame-config-table = <120 90 60>`) and a minimum-rate table of
  120 and 30. Q-Sync off: the same as config 0. **Q-Sync mode 3: frames retired 8.5 ms (142) and
  41.5 ms (92) apart**, 47 a second on average: Q-Sync changes the timing here, but in pairs, worse
  than the fixed grid. The TE still at 8.32 ms. Not understood yet (what `retire_frame_event` marks in
  this mode, whether Lomiri's composition pairs frames, what OnePlus's framework also sets: the
  connector's `high_precision_fps` stayed 0).
- OnePlus's ADFR tables (timing `sdc_fhd_120`): high-precision rates 120, 90, 72, 60; idle minimum
  rates 120, 60, 30, 20, 10, 1 (`/sys/kernel/oplus_display/min_fps` reads 1, `adfr_config` 0xe51).
  Fixed steps, not a variable rate.
- The phone was put back to config 0, Q-Sync off (the service: 120).

Tracing config 3 with Q-Sync (2026-11-27; the display driver's own event log, `sde_evtlog` in the
trace buffer, 3 s with the 47 fps client; `sde-analyze.py` on the PC):

| | Config 0, Q-Sync off | Config 3, Q-Sync mode 3 |
| --- | --- | --- |
| Kickoffs (`sde_encoder_phys_cmd_trigger_start`) | about 21 ms apart (19.5 to 23) | spread, 11.5 to 32 ms |
| Transfers into the panel (`wr_ptr_irq`) | 25.0 ms (77), 16.5 ms (61) | **8.5 ms (82), 41.5 ms (52)** |
| The panel's TE (`te_rd_ptr_irq`) | 8.5 / 8.0 ms only | **8.5 ms (107), 33.5 ms (53)** |
| Transfer after the last TE | 8 ms (all) | 8 ms (85), 33 ms (53) |

So in config 3 with Q-Sync **the panel does vary its own refresh**: with no new frame it waits up to
its 30 Hz minimum (33.5 ms). But a frame kicked off while it waits is not sent until that timeout;
the next one follows 8.5 ms later: the pairs. The reason, from the driver: in OnePlus's mode (OA,
`h_skew` `OPLUS_ADFR`), the window in which an early frame may go out comes from the connector's
`qsync_min_fps` property (`CONNECTOR_PROP_ADFR_MIN_FPS`, read by `oplus_adfr_set_osync_params`);
at 0, as here, the driver closes the window at once ("close osync window at once when osync min fps
is 0"). (The expected present time, `EPT`, is not used for command mode with Q-Sync.)

Who sets `qsync_min_fps` on Android: the composer. Its DRM layer (`libsdedrm.so`, "Setting Qsync min
fps %d", "Setting high_precision_fps %d") and core (`libsdmcore.so`: `OPlusSetQSyncMinFps`,
`OPlusSetHighPrecisionFps`, `OPlusIsQSyncMinFpsForAuto`, "VRR + update qsync mode %u minfps") have
OnePlus's code for it. And the composer service gates OnePlus's mode: in its config update, for each
config the vendor marks as OA (`g_oplus_adfr_panel_modes[i] == 2`), it reads
`persist.oplus.display.vrr.adfr`; if the property cannot be read or is 0, it logs "Get config is OA
mode, no support in GSI, skip it" and leaves the config out. On ColorOS the property is presumably
set; under crDroid (a "GSI" to the composer) it is not (`getprop`: absent). Next: set it and restart
the composer (it is read when the display is created), then repeat the trace.

With the switch (2026-11-27; the maintainer agreeing: `setprop persist.oplus.display.vrr.adfr 1` in the
container, lightdm stopped, the composer service `vendor.qti.hardware.display.composer` stopped and
started, lightdm started): the composer logged "persist.oplus.display.vrr.adfr: 1, ret = 0",
"num_configs = 4". The same trace (config 3, Q-Sync mode 3, 47 fps): **the same pairs** (transfers
8.5 / 41.5 ms, TE 8.5 / 33.5 ms), `qsync_min_fps` still 0. The switch only lets the composer take the OA
config; the minimum has to be given.

How the minimum is given: the composer's `sdm::DisplayBuiltIn::SetQSyncModeLocked(QSyncMode)`
(`libsdmcore.so`) reads the top byte of the value: `0x5C` = the low 24 bits are the Q-Sync minimum rate
(`OPlusSetQSyncMinFps`, "VRR + qsync minfps change to"), `0x5A` = a high-precision rate
(`OPlusSetHighPrecisionFps`), anything else an ordinary Q-Sync mode. The vendor service's
`setQsyncMode` passes the value through. So `setQsyncMode(0, 0x5C00001E)` (minimum 30): the connector's
**`qsync_min_fps` = 30**, and the trace (config 3, Q-Sync mode 3, 47 fps):

| | Minimum 0 (window closed) | Minimum 30 |
| --- | --- | --- |
| Transfer after kickoff | 7 ms (53), 25 to 31 ms (29) | **0 ms (118 of 134)** |
| Transfers (`wr_ptr`) | 8.5 ms (78), 41.5 ms (50) | **20 to 24 ms** (each frame) |
| Retire fence | 8.5 / 41.5 ms | **20 to 24 ms** |
| The panel's TE | 8.5 ms (86), 33.5 ms (51), 8.0 ms (43) | **25.0 ms (75), 16.5 ms (55)**: 134 in 3 s |

So OnePlus's frame-driven mode works: every frame goes to the panel the moment it is ready, and the
panel refreshes only when a frame arrives (about 45 times a second instead of 120). But the TE still
falls on the 8.33 ms grid (16.5 or 25 ms apart): if the TE marks when the panel shows the new frame,
a 47 fps game is still shown 2 and 3 refreshes in turn, as without Q-Sync; what it gains then is
fewer refreshes (power), not even frames. Open: whether the TE is the panel's real scan start in this
mode (a visual comparison, or a camera, decides), and whether OnePlus's high-precision rates (`0x5A`)
give a finer grid.

State afterwards: config 0, Q-Sync off (`qsync_min_fps` 0, `qsync_mode` 0); the switch
`persist.oplus.display.vrr.adfr` stays 1 for now (to be kept or cleared with the maintainer).

Is the panel's refresh tied to its 120 Hz grid in this mode? (2026-11-27; the maintainer's idea: if 47
is possible, 94 is too, so every frame would be shown for exactly 2 refreshes.) The same setup
(config 3, Q-Sync mode 3, minimum 30), the client at 94 and 72 fps:

| Client | Frames sent (`wr_ptr`) | The panel's TE |
| --- | --- | --- |
| 94 fps (10.6 ms) | 8.5 ms (133), then 9 to 16 ms | 8.5 / 8.0 ms (202), 16.5 / 17.0 ms (77) |
| 72 fps (13.9 ms) | 13.5 to 16 ms | 16.5 ms (117), 8.0 / 8.5 ms (67) |
| 47 fps (above) | 20 to 24 ms | 25.0 ms (75), 16.5 ms (55) |

Every TE interval is a multiple of 8.33 ms: **the panel only skips refreshes; the ones it makes stay on
its 120 Hz grid.** So no rate off the grid, neither 47 nor 94. The idea holds in its other form: a cap
is even when one of the panel's own rates is a whole multiple of it, each frame then shown for a fixed
number of refreshes:

| Panel rate | Even caps (refreshes per frame) |
| --- | --- |
| 120 Hz | 120 (1), 60 (2), 40 (3), 30 (4), 24 (5), 20 (6) |
| 90 Hz | 90 (1), 45 (2), 30 (3), 18 (5) |
| 72 Hz (OnePlus's high-precision rate, `0x5A` marker, not tried yet) | 72 (1), 36 (2), 24 (3), 18 (4) |
| 60 Hz | 60 (1), 30 (2), 20 (3), 15 (4) |

Between 30 and 60: 30, 36 (72 Hz), 40 (120 Hz), 45 (90 Hz) and 60 are even. That is level 1 (item 17)
with the multiplier: the service picks the highest panel rate that is a whole multiple of the cap, for
as long as the game runs. The frame-driven mode (config 3 with a minimum) may still lower the power in
games (the panel refreshes about once per frame), to be measured.

Where the grid comes from (2026-11-27, the maintainer's question):
- **The panel, not the stack.** The 8.33 ms grid is in the panel's own TE, read in the kernel driver;
  nothing above the kernel (Mir, Lomiri, libhybris, Halium) touches that signal. OnePlus's own tables
  follow the same rule: idle minimum rates 120, 60, 30, 20, 10, 1 (timing `sdc_fhd_120`) and 90, 45,
  30, 15, 10, 1 (`sdc_fhd_90`), whole divisions of the base rate, written by OnePlus for ColorOS. So
  the same panel on ColorOS refreshes the same way. In command mode the panel holds the frame in its
  own memory and scans it on its own clock; its "variable refresh" skips scans (120/n), it does not
  move them (an inference from these numbers and from how such panels usually work).
- **What was software, and is solved**: the pairs (OnePlus's osync minimum not set, which OnePlus's
  framework sets on ColorOS; given here through the vendor service).
- **Another phone**: Qualcomm's Q-Sync was made mainly for video-mode panels, where the display
  controller makes the timing and stretches the blanking between frames, so a frame can be shown at
  any moment between the minimum and maximum rate. To look for: `dsi_video_mode` with
  `qcom,qsync-enable` and a Q-Sync minimum in the device tree, the same display config service, and
  then this item's measurement (TE intervals following the frames, not whole multiples of the base
  period). Our stack would not be in the way: Mir sends each frame the moment it arrives. OLED flicker
  or brightness shifts at low rates may still limit a panel's usable range.

### VRR-ready without a VRR panel (2026-11-27, the maintainer's question)

The panel stops this phone from showing frames off the grid; it does not stop the stack, nor UTDeck,
from being ready for phones that can. What each layer needs, and how far it is tested here:

| Layer | State | Tested here |
| --- | --- | --- |
| Panel | per device; grid-locked on this one | yes (this item) |
| Vendor control (Q-Sync, its minimum) | `setQsyncMode` mode 3; OnePlus's `0x5C` minimum | yes |
| Mir: a frame committed the moment it arrives | yes: 0 ms from kickoff to transfer in the frame-driven mode | yes, up to the panel's own timing |
| Mir's rate watch (patch 0001) | ignores varying intervals by design | by design; one check with Q-Sync on to do |
| Qt's animations | timer mode on uneven frames, real speed (step 3) | yes |
| UTDeck's presentation | no vsync wait, the limiter paces (UTDeck's defaults) | yes (item 10) |
| UTDeck's limiter policy | needs the phone's capabilities | not yet |

Plan:
1. **A capability interface, not a giuliac-only one** (item 17): the service reports its rates, whether
   it has variable refresh and its range, and how refreshes behave (free timing, or a fixed grid with
   skipped refreshes, as here); UTDeck chooses from that, never from the phone model. This port is the
   reference implementation, under a neutral bus name, so other ports can offer the same.
2. **Back ends per vendor**: the Mir patches and the qtubuntu fix are generic (every Halium port); the
   service's back end is Qualcomm's `IDisplayConfig` (other Qualcomm phones), OnePlus's minimum marker
   OnePlus's own; other SoC vendors need their own.
3. **UTDeck's limiter, two paths**: with variable refresh, any cap from the minimum to the maximum is
   even (1 fps steps), and below the minimum each frame is presented 2 or 3 times (the maintainer's
   multiplier); without it, the even caps from whole multiples of the panel's rates (snapped, or the
   others marked uneven).
4. **Testing the VRR path here**: a test mode in which the service reports variable refresh while the
   phone runs the frame-driven mode, so UTDeck's VRR logic and the whole chain run for real and only
   the panel quantizes. The last step (how it looks) needs a VRR panel: stone's (video mode) is to be
   checked for `qcom,qsync-enable` (`/sys/firmware/fdt`) when it is connected.

stone checked (2026-11-27, read-only over adb: `/sys/firmware/devicetree/base`, world-readable; its
`/sys/firmware/fdt` is root-only and sudo asks for a password over adb): the active panel
(`msm_drm.dsi_display0=qcom,mdss_dsi_m17_38_0c_0a_fhdp_dsc_vid`, "xiaomi m17 38 0c 0a fhd dsc video dsi
panel") is `dsi_video_mode`, but declares **no Q-Sync** (no `qcom,qsync-enable`, no Q-Sync minimum, in
the panel node or its one timing); it has dynamic FPS only (`qcom,dsi-supported-dfps-list`,
`qcom,mdss-dsi-pan-enable-dynamic-fps`: 120 and 60) and dynamic DSI clocks. The only Q-Sync nodes in its
device tree are Qualcomm's reference panels (`qcom,mdss_dsi_sharp_qsync_*`), which stone does not use.
So stone cannot be the VRR test device either; the last step waits for a phone whose panel declares
Q-Sync. (A first `find /proc/device-tree` found nothing: `find` does not follow that symlink.)

The Nothing Phone (1) probed (2026-11-27, read-only over adb; UBports' port `Spacewar`, not ours;
kernel `5.4.289-qgki`, Ubuntu Touch on 24.04, vendor Android 11):

| | Nothing Phone (1) |
| --- | --- |
| Panel | Visionox RM692E5 (`qcom,mdss_dsi_rm692e5_visionox_amoled_120hz_cmd`), **command mode** |
| Modes | 60, 90, 120 Hz (`1080x2400x{60,90,120}cmd`), `qcom,dynamic-mode-switch-enabled` |
| Q-Sync | **not declared** (no `qcom,qsync-enable`, no minimum) |
| Running at | **60 Hz** (panel vsync 16.73 ms; `mirout`: `1080x2400 60.00`), no switch (the maintainer) |
| Mir platform | `mir1-platform-graphics-android2-16` 1.8.0, stock `146cf674...`: **the same build as here and stone's** |
| qtubuntu | `qtubuntu-android` 0.66 `b4f0209`: **the same** (step 3's bug too, seen only at 120 Hz) |
| Vendor display config | HIDL `vendor.display.config@2.0` (stone's interface), not this phone's AIDL one |

So it is where this phone was before item 3: Mir knows only the mode it starts in (60 Hz). Mir patches
0001 and 0002 and the qtubuntu fix apply unchanged; the service would need a second back end for the
HIDL `vendor.display.config@2.0` (stone's `display-mode.py` talks it); everything above the back end
(the D-Bus interface, the slider) is the same. No VRR (command mode, no Q-Sync): at best the same
switching and even caps. Three phones, two vendor interface generations, one Mir and qtubuntu build:
the case for generic layers with per-vendor back ends, and for the Mir and qtubuntu changes going
upstream (UBports), where every port gets them.

## Part E: X11

### 19. Xwayland with libhybris glamor

Goal: X11's own drawing (2D, windows) on the GPU. Today UTDeck's hidden Steam runs on Xvfb and
draws its interface with llvmpipe (the CPU) at 2 to 5 fps.

Planned steps: UBports' `hybris-support/xwayland-hybris` (Droidian's `glamor-hybris` is the same
idea), on this phone's vendor EGL; Steam's window and a few X11 programs measured.

### 20. OpenGL inside X11 programs

Goal: Steam's Chromium (and other X11 OpenGL programs) drawn with the GPU.

What is known: it needs buffers shared with the X server (DRI3), which needs GBM, which needs a DRM
GPU device, which this phone does not have (`card0` and `renderD128` are the display controller's).
Two ways, both open (stage6-new-phone.md section 2):
- Chromium drawing through ANGLE on Vulkan (Turnip), presented by Mesa's X11 WSI with a copy;
- a GBM over Turnip's dma-buf export (new Mesa work).

Planned steps: the ANGLE way first (no new Mesa code); the GBM way only if the copy costs too much.

## Part F: new ideas

### 21. NTSync

#### What it would give

- Upstream Wine uses `/dev/ntsync` by itself since Wine 10.16 (2025-10): both UTDeck bases
  (Hangover's Wine 11.16 and Proton's Wine 11.0) are newer, so neither needs patches, only a kernel
  that has the driver. That is its advantage over fsync, which only Proton's Wine carries.
- How much it gains is bounded by UTDeck's own measurement on stone (UTDeck `stage3.3-wine-base.md`,
  step 1, with server-side synchronization):
  - one wineserver round trip costs about 17 µs (native ARM64) to 25 µs (through FEX);
  - Ys IX: about 200 requests per frame, about 7 % of a frame spread over all threads, but the game
    is GPU-bound, so close to nothing to gain;
  - ATRI (CPU-bound): about 1.7 % of a frame, and its main thread is blocked only 8 % in all.
  - The large NTSync numbers published for desktop games compare it with plain server-side
    synchronization in games with heavy synchronization traffic. UTDeck's measured games are not
    those, so "a lot faster" is not expected for them; it can matter for a game with much more
    server traffic (UTDeck's `wineserver-cost.sh` shows that in a minute).
- What it also removes: wineserver's own CPU time (8 to 18 % of a core on stone), and part of the
  waiting on a slow round trip in CPU-bound games.

#### How it would be done on this port

- As an **external module**, the same way `hci_vhci.ko` is built (`tools/build-rootfs.sh`, against
  `out/kernel`): the kernel tree and its KMI stay untouched, so the stock modules keep loading and
  the release string stays clean.
- The source: `drivers/misc/ntsync.c` and `include/uapi/linux/ntsync.h` from a recent stable kernel
  (6.14 or later, with its fixes). It uses kernel helpers newer than 6.1 (the scoped locking of
  `cleanup.h`, from 6.5, among others), so the backport rewrites those parts by hand. Community
  DKMS packages exist, but their users report build failures on kernels older than about 6.12; none
  is known to build on 6.1.
- A udev rule gives `/dev/ntsync` to phablet.
- In UTDeck's repository: Wine built with the `linux/ntsync.h` header available (UTDeck builds in an
  Ubuntu 24.04 container, whose kernel headers predate it), and each base's way of choosing NTSync
  over fsync checked.

#### Suggestion

Worth trying, because it is small and contained: one module, one udev rule, no Wine patches. But
it should be **measured, not assumed**: UTDeck's `syncbench` (one round trip) and
`wineserver-cost.sh` on two or three games, without and with the module, once item 14's games run.
Keep it only if a game gains. Risk: a bug in a backported driver is a kernel crash, so the
backport follows upstream's stable fixes, and the module is loaded only for testing until it has
run games for a while.

### 22. An NPU upscaler (as vela)

#### What vela is

[vela](https://github.com/zrprod9-cmyk/vela) (read 2026-11-27) is a Decky plugin for armadaOS on
Snapdragon handhelds:
- it replaces a game's upscaler (DLSS, FSR 2/3, XeSS) through its own OptiScaler fork (an ARM64EC
  build) with FSR 4, and runs FSR 4's neural network on the Hexagon NPU through a Vulkan layer and
  a daemon (QNN 2.47, HTP);
- if the NPU is late for a frame, that frame runs on the GPU, so the game never waits;
- it works in a handful of games (Resident Evil 4, Control, Bright Memory: Infinite, Into the Dead:
  Our Darkest Days, Deep Rock Galactic), not in games without DLSS, FSR or XeSS, nor with
  anti-cheat;
- reported numbers: Control 8.32 ms on the NPU (Retroid Pocket 6, SM8550); Deep Rock Galactic at
  1920x1080 about 6.5 % faster;
- SM8650 is listed, but checked only by a contributor (a Lenovo Legion Tab Gen 3), not by its
  authors, who test on SM8550;
- licences: its code is GPL-3.0; it ships Qualcomm's QNN runtime in its own image under the
  Qualcomm AI Stack License, which allows distribution only inside an application.

#### What differs here

- armadaOS runs a mainline kernel with the upstream FastRPC driver (`/dev/fastrpc-cdsp`) and a
  glibc `libcdsprpc`. This port runs the vendor's kernel and FastRPC driver (`/dev/adsprpc-smd`)
  with the vendor's Android `libcdsprpc.so`. So vela's NPU package does not run here as it is.
- Two ways that look possible, both untested:
  - QNN's Android build with the vendor's `libcdsprpc.so`, loaded through libhybris into the game's
    process, as the vendor's EGL is;
  - a helper process inside the Android container that runs the network, with frames shared as
    dma-buf buffers.
- In favour: the cDSP is up (`cdsprpcd`), and the vendor ships the unsigned protection domain
  (`fastrpc_shell_unsigned_3`), which lets code that Qualcomm did not sign run on the DSP.

#### Where each part lives

- **In this repository**: a tested NPU path: device access for the game's user, the cDSP and its
  unsigned domain working from the Ubuntu side, and one small QNN HTP test network running through
  it (a "hello world"), with its time per run. The NPU's heat is handled by the vendor's
  thermal-engine (the NSP zones, item 7).
- **In UTDeck's repository**: everything on the game side: OptiScaler, FSR 4, the Vulkan layer, the
  models, per-game settings. That part is the same on every Snapdragon phone UTDeck supports.

#### Suggestion

After item 14, in this order:
1. FSR 4 or another upscaler on the **GPU** first, through OptiScaler. vela itself falls back to the
   GPU, so this part is needed anyway, and it shows whether the upscaler's GPU time is a real share
   of the frame on the Adreno 750.
2. Only if it is: the NPU "hello world" (above), to learn whether QNN runs through libhybris at all,
   and what one run costs.
3. Then the network moves to the NPU.

To check before step 2: the licence terms for FSR 4's network and for QNN's runtime (a user
download may be needed instead of shipping it), and whether the vendor's DSP libraries accept QNN's
Android build.

## Order of work (proposed)

1. Item 1 (tools), then item 9 and 10 early: Turnip on the a7xx is the largest unknown for the whole
   stage, and reading it costs little.
2. Items 2, 3 and 4 (the display), 6, 7 and 8 (performance).
3. Items 11, 12 and 13 (UTDeck installed), then 14 (the first numbers) and 15 (dolphin-ut).
4. Items 17 and 18 (the display for games), 19 and 20 (X11).
5. Items 21 and 22 once games run (both need item 14's numbers to judge); item 5 and 16 when they
   fit.

## Decisions for the maintainer

1. The order above, or another.
2. NTSync (item 21): an external module, tried and measured once games run (recommended), or not at
   all.
3. NPU upscaler (item 22): GPU upscaling first, the NPU check after (recommended), or the NPU check
   first.

## Risks

- **Turnip on a7xx with UTDeck's presentation** (item 10) is the stage's largest risk: UTDeck's
  patches were written for a6xx, and a UBWC buffer reaching Lomiri would give wrong pictures.
- A Mir rebuild (items 2, 17, 18) ties the overlay to one Mir build: the build script checks the
  installed package version, as stone's byte patch checks its hash.
- Q-Sync (item 18) depends on how Mir commits frames; it may need more Mir work than level 1.
- OpenGL inside X11 (item 20) may need new Mesa code (GBM over Turnip).
- A backported kernel driver (item 21) can crash the kernel; it is tested before it is loaded at
  every boot.
- NPU work (item 22) depends on Qualcomm's proprietary runtime and its licence.
- Thermal profiles (item 7): only the vendor's own; none is edited.

## Events

- 2026-11-27: stage 3 started (the maintainer); read-only snapshot of the CPU, GPU, thermal,
  memory, device access and NPU nodes; NTSync and the NPU upscaler added.
- 2026-11-27: scope corrected (the maintainer): stage6-new-phone.md's "stage 6" is UTDeck's
  numbering, and all of it is this stage's work (Parts C, D and E); the roadmap's stage 6 merged
  into stage 3.
- 2026-11-27: the order of work as proposed (the maintainer); item 1: stone's tools ported, with
  the battery added, and a baseline runner with vibration cues.
- 2026-11-27: item 1's baseline (the maintainer): the app drawer at 116 to 120 fps, System
  Settings at 40 to 47 with the GPU and the big CPU clusters at their floor; 0.4 W still, 1.5 W
  scrolling.
- 2026-11-27: item 9: UTDeck's stage 0 checks on this port (`utdeck-stage0.py`, `wlegl-probe.py`):
  fsync, `userfaultfd` (user mode), `uinput`, LSE2 and RCPC2, linear `android_wlegl` buffers; the
  three fastest cores parked at idle by `core_ctl`; item 9 done.
- 2026-11-27: item 10, step 1: UTDeck's Turnip creates a device on the Adreno 750 (Vulkan 1.4.354),
  a Wayland surface on Lomiri, DXVK 2.7.1's features 41 of 41, and the 16/8-bit storage DXVK 3 needs.
- 2026-11-27: item 10, step 2: Turnip presents through `android_wlegl` at the panel's 120 Hz, 0.6 ms of
  CPU per frame; colours right, no tearing (the maintainer).
- 2026-11-27: item 10, step 3: zink on Turnip gives OpenGL 4.6 and ES 3.2 (all checks pass); with vsync
  waiting 74 fps (zink's own wait), with UTDeck's defaults (no vsync wait, a limiter) a steady 60, 90
  and 116 to 120; step 4 moved to item 13; item 10 done.
- 2026-11-27: item 3: a live switch through the vendor's `IDisplayConfig` (`setActiveConfig`) works under
  the running Lomiri (60, 90, 120, no flicker); Mir knows only its start mode; apps' animations run at
  twice the real speed (Qt 5's fixed 16.67 ms step, no refresh rate reaching apps).
- 2026-11-27: item 3, design agreed (service, Mir, apps, UI); step 3: the rate is lost in qtubuntu's
  `ubuntumirclient` (no `refreshRate()` override, so 60; change signals never sent).
- 2026-11-27: item 3, step 3: qtubuntu patched and rebuilt (`tools/qtubuntu/`); live, an app's animations
  at their real speed (180 degrees a second, Qt's step 8.33 ms) instead of twice it.
- 2026-11-27: image `9e240d6c...`: the patched qtubuntu from boot; apps' animations at their real speed,
  and their frame counters right (120 a second).
- 2026-11-27: item 3, step 2: Mir's Android platform patched (`tools/mir-android2-platform/`): a live
  switch now reaches the system compositor, Lomiri and apps (new and running); apps render 60 frames
  at 60 Hz, animations at their real speed.
- 2026-11-27: item 3, step 1: a mode switch waits for the composer's next commit; Mir patch 0002 answers
  the composer's redraw request; the service `io.giuliac.Display1` (`giuliac-display.service`) switches
  60, 90 and 120 live within 250 ms on a still screen and keeps the choice.
- 2026-11-27: image `010d75cc...`: the service from boot (rates 60, 90, 120); a saved rate set at start; the
  rate kept through screen off and on (the maintainer); back to 120.
- 2026-11-27: item 3, step 4: the refresh rate slider in System Settings > Brightness (live: snaps to 60,
  90, 120 and switches at once, the maintainer).
- 2026-11-27: image `a3ba62ff...`: the slider from the installed files (the maintainer); item 3 done.
- 2026-11-27: item 18: Q-Sync through the vendor service (mode 3 sets the connector's `qsync_mode`) has no
  visible effect in config 0; in config 3 (`oplus_fhd_120`, OnePlus's osync timing) it changes the frame
  timing, but in pairs (8.5 / 41.5 ms for 47 fps); not understood yet.
- 2026-11-27: item 18: the pairs explained (OnePlus's osync window closed: `qsync_min_fps` 0); the minimum is
  given through the Q-Sync value itself (`0x5C` marker, `setQsyncMode(0, 0x5C00001E)`): frames then go out
  at once and the panel refreshes only per frame, but the TE stays on the 8.33 ms grid.
- 2026-11-27: item 18: 94 and 72 fps in the frame-driven mode: the TE stays on the 120 Hz grid; no rate off
  it. Even caps come from whole multiples of the panel's rates (30, 36, 40, 45, 60 between 30 and 60).
- 2026-11-27: item 17 measured: a running client follows a live switch; the panel runs 0.15 % fast
  (90.131 Hz), so caps must be the measured rate / n; with the rate exact, the limiter's phase decides,
  as Lomiri commits about 19.5 ms after the swap; the lowest panel rate the cap divides is the better one.
- 2026-11-27: item 17: the display timing interface (`io.github.alphaliu01.utdeck.DisplayTiming1`, the
  maintainer's choice of namespace) in item 3's service: measured modes, cap requests held by a process,
  the timing file for a limiter, a VRR test mode; live, 30 and 60 fps even, 45 within 2 %, 40 within 3.5 %.
- 2026-11-27: item 17: MangoHud's limiter random-walks (34 % of frames off at the exact cap); UTDeck's
  MangoHud patch 0004 and `game-run.sh`; the best phase differs per client (5.5 ms between gltest and
  vkcube), so the service searches it per game; after the search 30, 40, 45 and 60 fps within 0 to 2 %.
- 2026-11-28: item 12: UTDeck's boost refused by this kernel (uclamp needs `CAP_SYS_NICE`); with it set as
  root Stray ran 25 to 30 % faster; the Boost1 service and UTDeck's `utdeck-boost.py` use it (app 0.3.59).
- 2026-11-28: item 23: no throttling on the surface temperature (the vendor's thermal-engine has no rules,
  OnePlus's horae missing from Halium's system image and only an estimator); horae from crDroid's
  `system_ext`, and thermal-engine rules on `skin-msm-therm` at 55 and 62 °C (the maintainer's values).
- 2026-11-28: item 17: UTDeck's runtime `11.16-20261128` published (the maintainer's request; MangoHud patch 0004
  and Wine patches 0021-0027), installed on the phone with `get-runtime.sh` (checked against `runtimes.list`).
- 2026-11-28: item 23: the throttling nerfed the X4 (each rule stepped its device alike); now the GPU and the
  A720s and A520s give way at 55 °C, the X4 only at 62 °C and not below 2.5 GHz, sampled every 5 s.
- 2026-11-28: item 3: a black screen after a wake (the compositor restart of Mir patch 0002 racing the panel's
  power-on); 0002 no longer answers redraw requests within 1.5 s of a power change; 30 of 30 wakes fine.
- 2026-11-28: item 4: the top panel 128 px (Android's 140 px looked too tall) with cutouts for the camera and
  the corners, from OnePlus's framework overlay.

## Sources

- What UTDeck needs: [stage6-new-phone.md](stage6-new-phone.md)
- stone's display work: `stone-ut/docs/roadmap-hardware-2.md` item 11 (120 Hz), `roadmap-release.md`
  item 16 (cutouts)
- UTDeck's measurements and plans: `UTDeck/docs/ut-deck/stage3.3-wine-base.md` (wineserver cost),
  `stage4.10-game-round.md` (the Nothing Phone (1)'s numbers), `stage5.2-frame-limiter.md`
- Wine 10.16 with NTSync: https://www.gamingonlinux.com/2025/10/wine-10-16-released-with-fast-synchronization-support-using-ntsync/,
  https://phoronix.com/news/Wine-10.15-With-NTSYNC
- NTSync outside the kernel tree: https://aur.archlinux.org/packages/ntsync-dkms,
  https://github.com/fldlqu/ntsync-dkms
- vela: https://github.com/zrprod9-cmyk/vela (README, `npu/README.md`, `LICENSING.md`)
- UBports' Xwayland with libhybris: https://gitlab.com/ubports/development/core/hybris-support/xwayland-hybris;
  Droidian's glamor: https://github.com/droidian/glamor-hybris
