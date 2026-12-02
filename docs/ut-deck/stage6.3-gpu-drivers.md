# Stage 6.3: per-GPU driver choices

The plan is the roadmap's row 6.3 ([stage6-roadmap.md](stage6-roadmap.md)), from findings F5, F6 and F12.
Five changes, each measured against the state before it (Stray, Tales of Arise and a Direct3D 12 game),
and stone's games still running:

1. a device profile: the GPU family, read at start;
2. DXVK 3.2 the default on Adreno 7xx, 2.7.1 a per-game fallback there; Adreno 6xx keeps 2.7.1;
3. a newer Mesa base (Turnip's changes on Mesa's main branch since 26.2.5), measured against 26.2.5;
4. Mesa patch 0002 (one KGSL submission per command buffer, for stone's frozen Lomiri) limited to the
   GPUs that need it;
5. F12: zink waits for Lomiri's frame callback before it sends a frame (stage 1.4), a patch.

Also due with this stage's runtime (stage 6.1, step 2): MangoHud's battery power with the port's udev
property `UPOWER_BATTERY_CURRENT_NOW_SCALE`.

## Terms used here

- *DXVK* = the translator from Direct3D 8-11 to Vulkan.
- *ARM64X* = a Windows DLL that carries ARM64EC code (called from x86-64 games running through FEX) and
  plain ARM64 code in one file.
- *Turnip* = Mesa's Vulkan driver for Adreno GPUs.

## Step 1: what DXVK 3.2 needs, and which GPUs have it (2026-11-29)

From DXVK 3.2's own Vulkan profile (`VP_DXVK_requirements.json`, every Direct3D level): Vulkan 1.3;
the extensions `VK_KHR_maintenance5`, `VK_KHR_maintenance6`, `VK_KHR_load_store_op_none`,
`VK_EXT_depth_clip_enable` and `VK_EXT_robustness2`; `storageBuffer8BitAccess`, `storageBuffer16BitAccess`,
`shaderInt8`, `shaderInt16`, descriptor indexing; for Direct3D 11 transform feedback, geometry and
tessellation shaders.

From Turnip (Mesa 26.2.5, `src/freedreno/common/freedreno_devices.py` and `vulkan/tu_device.cc`, the
source our runtime is built from):

| GPU | Turnip's generation | 16-bit storage | 8-bit storage | DXVK 3.2 |
| --- | --- | --- | --- | --- |
| Adreno 619 (stone) | a6xx gen1 | no | no | no |
| Adreno 650, 642L, 660 | a6xx gen3, gen4 | yes | no | no |
| Adreno 750 (the OnePlus Ace 5) | a7xx gen3 | yes | yes | yes (Vulkan 1.4; maintenance5 and 6, robustness2, depth clip, load-store-op-none all there) |

So the roadmap's reason for keeping 2.7.1 on Adreno 6xx ("no 16-bit storage") holds only for the oldest
ones; what rules out every Adreno 6xx is 8-bit storage, which Turnip gives only from the a7xx generation
on. The decision itself stands. To be confirmed on the phone with the driver's own feature report.

Building it: DXVK 3.2 builds ARM64X DLLs itself (`build-arm64x.txt`, `package-release.sh --build-arm64x`,
`-march=armv8.2-a`), so Hangover's fork (`AndreRH/dxvk`, which stops at 2.7.1, September 2025, and only
adds an ARM64EC cross file and an aarch64 package) is not needed: upstream's release, an `arm64x` folder
and an `x32` one. DXVK 2.7.1 takes 34 MB of the 1.2 GB runtime (211 MB packed); 3.2 should be about the
same.

What 3.x changes that matters here: its shader compiler is dxbc-spirv, run fully on worker threads (the
game's thread no longer translates shaders), with a disk cache of compiled shaders in each prefix's
`AppData/Local`; the D3D9 fixed-function pipeline as ubershaders; `VK_EXT_descriptor_heap` where the
driver has it; the built-in `DXVK_FRAME_RATE` limiter removed (`dxvk.maxFrameRate` in its config instead:
UTDeck limits through MangoHud, not this); in 3.2, `VK_EXT_present_timing` for even frame pacing on
Wayland, used only with the `commit-timing-v1` protocol (whether Lomiri's Mir offers it: not checked yet).

Decided (the maintainer, 2026-11-29): both DXVK versions in the one runtime (3.2 and 2.7.1, about 34 MB
more on 1.2 GB), not 2.7.1 as a separate download on Adreno 7xx as the roadmap first had it: every
Adreno 6xx phone needs 2.7.1 for any Direct3D 9-11 game, and a per-game switch back to 2.7.1 on an
Adreno 7xx then works at once and offline.

## Step 2: DXVK 3.2 in the runtime (2026-11-29)

`build-runtime.sh` has a part of its own, `dxvk3`: upstream's v3.2 (`1011dd97`, the tag's commit),
`package-release.sh v3.2 --no-package --32-only --build-arm64x` (its `arm64x` and `x32` folders; the
x86-64 build is not needed) into `lib/dxvk3/`. `lib/dxvk` keeps 2.7.1 where it was, so scripts that do
not know 3.2 work as before. Built into runtime `11.16-20261129` (that part alone, the rest as `.8`): no
warnings; 50 MB against 2.7.1's 34 MB (an ARM64X file carries the code twice), the runtime 232 MB packed
(211 before). The ARM64X DLLs checked: machine ARM64 with hybrid ARM64EC metadata in the load
configuration, as VKD3D-Proton's ARM64X DLLs, which games already use.

## Step 3: the device profile and the choice (2026-11-29)

`prefix-dlls.sh` chooses: `UTDECK_DXVK` (a game's `utdeck-env`, or the defaults) is `3`, `2` or `auto`
(the default); `auto` takes 3.2 where KGSL's model name (`/sys/class/kgsl/kgsl-3d0/gpu_model`, read by
stage 5.1 on the Nothing Phone (1)) names an Adreno of generation 7 or later, and 2.7.1 otherwise, also
where it cannot be read. The name's first digit after "Adreno" is the generation (checked on the PC with
"Adreno750v2", "Adreno642Lv1", "Adreno619v1", "Adreno 740", "adreno830", and with names without a
number). The DXVK in a prefix is recorded in `$WINEPREFIX/utdeck-dxvk` (version and runtime).
`prefix-dlls.sh --dxvk-if-changed` copies DXVK only when that differs; `game-run.sh` runs it before
every game (Steam's and the app's own) and logs `dxvk: <version> (<why>)`. So an existing prefix moves to
3.2 at its next start, and a game set to `UTDECK_DXVK=2` gets 2.7.1 back at once, without the prefix
update that a new runtime brings.

To check on the phones: the text of `gpu_model` on each (the OnePlus Ace 5, stone, the Nothing Phone
(1)).

## Step 4: DXVK 3.2 on the OnePlus Ace 5, Stray (2026-11-29)

Installed with the maintainer's OK: runtime `11.16-20261129` and the two scripts. `gpu_model` reads
`Adreno750v2`, so `auto` gives "3.2 (auto: Adreno750v2)". Stray's first start on it: the prefix brought up
to the new runtime by `utdeck-compat`, DXVK 3.2 put in (`utdeck-dxvk`: "3.2 UTDeck runtime
11.16-20261129"); DXVK's own log: "DXVK: 3.2.0", "Binding model: Legacy" (neither the descriptor heap nor
the descriptor buffer path on this Turnip), "Using 8 compiler threads".

The run against stage 6.2's three Stray runs on 2.7.1 (the same spot, 1280x720, overlay Full, on the
charger, from skin 39-41 °C, the boost as the scope's floor in A, A2 and here, per thread in B):

| Minute | 2.7.1, A | 2.7.1, A2 | 2.7.1, B | 3.2 |
| --- | --- | --- | --- | --- |
| 2 | 17.7 fps | 22.9 | 17.6 | 23.4 |
| 3 | 16.1 | 18.1 | 15.0 | 19.1 |
| 4 | 14.3 | 15.7 | 13.6 | 16.6 |
| 5 | 13.4 | | 13.3 | 15.3 |
| the 1 % longest from | 77.5 ms | 77.0 | 79.0 | 78.7 |
| hitches after the first minute | 0 | 0 | 0 | 0 |

Per 30 s on 3.2: 33 (loading), 41, 29, 29, 26, 21, 21, 17, 18, 16, 16, 15. `threads.py` at 5.5 minutes: the
game's threads 124 % of one core (131-148 % on 2.7.1), `dxvk-cs` 13.1 % (85 % on the A720s), the X4 69 %
busy, the GPU 92 % at 258 MHz; skin 55 °C from 2 minutes, the GPU's allowed clock 231-422 MHz from 3.

What it says: at least as fast as 2.7.1, perhaps a little faster (the best of the four runs each minute,
2-3 fps above A and B, 0.5-1 above A2, which is within A and A2's own spread), as smooth (the same longest
frames, no hitches after loading; the loading minute's 46 hitches within 2.7.1's 32-56 although every
shader was compiled anew for 3.2's cache), and with less CPU work on the game's side. The end is the
same: held by the GPU at its lowest steps once the skin is at 55 °C. Stray is GPU-bound, so Tales of Arise
(CPU-bound) is the test where DXVK 3's threaded shader compiler should matter more.

### Tales of Arise on DXVK 3.2 (2026-11-29, 02:57-03:03)

The same spot and settings as stage 6.1 (1576x720, render scale 50 %, the lowest preset), the boost as the
scope's floor. It started warmer than either of 6.1's runs on 2.7.1: skin 47 °C (6.1: 41 cool, 45 warm).

| Per 30 s | 2.7.1, 6.1 cool (41 °C) | 2.7.1, 6.1 warm (45 °C) | 3.2 (47 °C) |
| --- | --- | --- | --- |
| 0-1 min | 60, 59 | 60, 54 | 59, 52 |
| 1-3.5 min | 52, 53, 54, 54, 54 | 48, 45, 43, 42 | 49, 54, 54, 53, 50 |
| 3.5-6.5 min | 52, 48, 44, 42, 39 | 38, 37, 36 | 46, 40, 40, 40, 40, 39 |
| seconds with a hitch a minute, after loading (6.1's rough count) | 6-12 | 3-10 | 4-6 |

`frametimes.py`, the whole run (377 s): 47.7 fps, median 19.1 ms, the 1 % longest from 40.7 ms (24.6 fps),
109 hitches (73 in the loading minute, then 4-7 a minute, 13 in the sixth). `threads.py` at 6 minutes: the
X4 98 % busy at 3244 MHz, the A720s 44 % and 23 % at 499, the A520s 82 % at 364, the GPU 56 % at 231; the
game's threads 195 % of one core (190 % on 2.7.1), `dxvk-cs` 23.8 %.

What it says: from a start 2-6 °C warmer, which favours 2.7.1, 3.2 held 49-54 fps until 3.5 minutes as
2.7.1 did only from a cool start, far above 2.7.1's warm start, and reached the same end (39-40 fps, the
X4 alone at its top); fewer seconds with a hitch (4-6 a minute against 6-12), the worst frames after
loading about the same (64-97 ms against 59-74). So DXVK 3.2 is at least as good in the CPU-bound game
too, probably a little better. A Direct3D 12 game does not go through DXVK, so this change does not touch
it; it is due with the Mesa steps.

## Step 5: Mesa patch 0002 per GPU (2026-11-29)

Patch 0002 sends each command buffer of a `vkQueueSubmit` to KGSL as a submission of its own, as the vendor
driver does: on the Adreno 619 (stone) several long command buffers merged into one submission ran past
KGSL's hang detection (2 s, restarted each time a submission retires): GPU timeouts and a frozen Lomiri.
F6's cost on the Adreno 750 had been assumed, not measured.

Counted first, in Stray on the OnePlus Ace 5 (runtime `11.16-20261129`, DXVK 3.2, standing in the usual
spot), `strace` on `dxvk-submit` and `dxvk-queue` for 10 s: 3430 `IOCTL_KGSL_GPU_COMMAND` (all on
`dxvk-submit`, 0.079 ms each under `strace`) for about 254 frames, so about 13.5 KGSL submissions a frame;
the rest were waits for a timestamp (`0x7`, 4409, which is DXVK waiting for the GPU, not work) and
property reads (`0x2`). The CPU side is harmless (about 1 ms of a 40 ms frame, on a thread that is not
the game's); how many of the 13.5 the split adds, and what each costs the GPU under the hardware scheduler
(`kgsl_hwsched`), cannot be seen from the kernel calls.

So the split is now switchable in the driver (the new 0002): on by default for the GPUs before the
Adreno 7xx generation (Turnip's `info->chip < 7`), off on the Adreno 7xx, where a `vkQueueSubmit` goes to
KGSL in one submission as in Turnip without the patch; `UTDECK_KGSL_SPLIT=1` or `0` forces it (a game's
`utdeck-env`: the way back on an Adreno 7xx if a game ever hits a GPU timeout, and the A/B test). Built
into runtime `11.16-20261129.2` (the `gpu` part only), no warnings.

### Stray with the split off (2026-11-29)

Runtime `11.16-20261129.2` on the OnePlus Ace 5, DXVK 3.2, the usual spot, overlay Full, on the charger,
collected at about 5.5 minutes, against the DXVK 3.2 run of step 4 (split on, `steam-1332010-024215`).

Counted again with `strace` for 10 s: 1125 `IOCTL_KGSL_GPU_COMMAND` for about 130 frames, about 8.7 a
frame. So the split adds about 5 KGSL submissions a frame in Stray.

| Run | Split | Skin at the start | Minute 1 | 2 | 3 | 4 | 5 | 1 % longest from |
|---|---|---|---|---|---|---|---|---|
| `024215` (step 4) | on | 39 °C | 29.1 fps | 23.4 | 19.1 | 16.6 | 15.3 | 78.7 ms |
| `032533` | off | 48 °C | 23.2 | 17.2 | 15.8 | 14.4 | 13.0 | 80.3 ms |
| `095006` | off | 36 °C | 30.1 | 29.0 | 23.2 | 20.3 | 18.2 | 64.9 ms |

No hitches after the first minute in any of the three.

The two split-off runs point in opposite directions, and what separates them is the start temperature,
not the split. The GPU's allowed clock, sampled every 30 s, tells the story:

- `032533` (48 °C start): the cap fell to 578 MHz at 1.5 minutes and to the lowest step (231 MHz) at 2.
- `024215` (39 °C): 720 MHz until 2 minutes, then 366 MHz and lower.
- `095006` (36 °C): 770 MHz until 2.5 minutes, then 629, 500 and 366 MHz from 4 minutes.

At the same clock the frame rate is about the same with the split on and off: at 366 MHz, 17-21 fps
with it on and 17-21 fps with it off. (Within a 30 s sample the clock can move between steps, so these
are rough.) So in Stray, a GPU-bound game, the split costs nothing measurable on the Adreno 750, and
turning it off gains nothing measurable. The frame rate follows the GPU clock, and the clock follows how
warm the phone was at the start: a few degrees there are worth more than the whole split.

Decision: the split stays on for every GPU, as before stage 6.3. Turning it off gains nothing
measurable, and it keeps KGSL's hang detection from firing on long command buffers on any GPU, as the
vendor driver does. The switch stays, simplified: `UTDECK_KGSL_SPLIT=0` turns it off (for tests), and
anything else keeps it on. Built into runtime `11.16-20261129.3` (the `gpu` part only).

What this also teaches about the method: a "cool phone" has to be read from the sampler's first line,
not by touch. `032533` felt cool and started at 48 °C. A run that starts more than 3-4 °C away from the
run it is compared with is not comparable.

## Step 6: what Direct3D 12 offers on the Adreno 750 (2026-11-29)

On stone (Adreno 619) VKD3D-Proton offers feature level 11_1 and shader model 5.1 (stage 3.1), so the
Direct3D 12 games that ask for 12_0 refuse to start there. A *feature level* is the set of hardware
features a D3D12 game can count on; most D3D12 games ask for 12_0, and "DirectX 12 Ultimate" is 12_2.

[`d3d12test.c`](../../tools/ut-probe/win/d3d12test.c) now also prints what levels 12_0-12_2 ask for,
and `UTDECK_D3D12_CAPS_ONLY=1` stops it after that (no window). Run on the OnePlus Ace 5 in a test prefix
of its own (`prefix-utdeck-gfx`, created for this, with the runtime's DXVK 3.2 and VKD3D-Proton 3.1),
runtime `11.16-20261129.3`:

| | Adreno 750 | Adreno 619 (stage 3.1) | What needs it |
|---|---|---|---|
| Max feature level | **12_0** | 11_1 | |
| Shader model | **6.6** | 5.1 | many newer games ask for 6.x |
| Tiled resources (sparse memory) | tier 2 | none | 12_0 |
| Resource binding / heap tier | 3 / 2 | 3 / 2 | 12_0 |
| Typed UAV loads | yes | | 12_0 |
| ROVs (pixel shader ordering) | **no** | | 12_1 |
| Conservative rasterization | tier 2 | | 12_1 (tier 1) |
| Wave operations | yes, 64-128 lanes | | shader model 6.0 |
| Ray tracing | **none** | | 12_2 (tier 1.1) |
| Variable rate shading | tier 2 | | 12_2 |
| Mesh shaders | **none** | | 12_2 |
| Sampler feedback | 0.9 | | 12_2 (1.0) |

So the Adreno 750 takes the D3D12 games that stone could not: those that ask for 12_0 and shader model
up to 6.6. What stands in the way of more, all on the driver's side (Turnip in Mesa 26.2.5, read from
its source):

- **12_1** needs ROVs only: VKD3D-Proton maps them to `VK_EXT_fragment_shader_interlock`, which Turnip
  does not offer, not on Mesa's main branch either.
- **Shader model 6.7** needs `VK_KHR_shader_maximal_reconvergence` and `VK_KHR_shader_quad_control`. Not
  in 26.2.5; Mesa's main branch offers both on every Adreno 7xx (`has_getfiberid` in `a7xx_base`). One
  more reason for 6.3's newer Mesa base.
- **12_2** would need ray tracing pipelines and mesh shaders as well. The Adreno 750 has ray
  intersection in hardware, but Turnip builds only `VK_KHR_ray_query` on it (not
  `VK_KHR_ray_tracing_pipeline`, which DXR needs), and has no `VK_EXT_mesh_shader`, not on main either.
  Games that require 12_2 (mesh shaders, for example) stay out of reach.

## Step 7: Stray in Direct3D 12 (2026-11-29)

Stray (Unreal Engine 4.27) runs Direct3D 11 unless started with `-dx12`; Steam has no launch entry
for it. Set through UTDeck's per-game arguments, not Steam's launch options:
`GAME_ARGS=-dx12` in `compatdata/1332010/utdeck-env` (the old file kept as `utdeck-env.before-dx12`).
VKD3D-Proton in Stray's prefix is the runtime's (the same checksums).

The first start stopped at once: "Out of video memory trying to allocate a rendering resource".
Not memory: VKD3D-Proton logged `GetClockCalibration: Querying calibrated timestamps failed, vr -1`.

- Turnip 26.2.5 offers calibrated timestamps (`VK_KHR_calibrated_timestamps`: the GPU's and the CPU's
  clock read at the same moment) on every GPU with a persistent counter, the Adreno 7xx among them.
- Its KGSL back end cannot read the GPU's clock: `kgsl_device_get_gpu_timestamp` is a stub. Mesa's
  common code reports the failure as `VK_ERROR_OUT_OF_HOST_MEMORY`, VKD3D-Proton passes it on as
  `E_OUTOFMEMORY`, and Unreal shows its out-of-memory message for that.
- The Adreno 619 has no persistent counter, so stone never offered the extension and never hit it.
- Mesa's main branch reads the clock with `IOCTL_KGSL_READ_CALIBRATED_TIMESTAMPS` and offers the
  extension only where that works. The OnePlus Ace 5's KGSL answers it (called once from Python, a
  read-only call): the counter runs at 19.2 MHz, the GPU and CPU samples less than 1 us apart.

Fix: Mesa patch
[`0007-tu-kgsl-read-the-gpu-timestamp-for-calibrated-timestamps.patch`](../../tools/mesa-build/patches/0007-tu-kgsl-read-the-gpu-timestamp-for-calibrated-timestamps.patch),
main's change carried back to 26.2.5. Runtime `11.16-20261129.4` (the `gpu` part only).

### The black and green spots (2026-11-29)

With Direct3D 12 running, Stray showed glitches the maintainer caught on a photo: bright green blobs
(bloom gone far too bright), blocky black patches on the cat and the barrel, black dots over the whole
picture. The look of invalid values (NaN or infinity) spreading through Unreal's temporal effects. On
Direct3D 11 (DXVK) the same place is clean. Tested one change at a time, each a Stray start in the
usual spot with a line in its `utdeck-env`:

| Start | Change | Spots |
|---|---|---|
| 1 | none (first start, shaders compiled) | yes, then gone after about 5 minutes |
| 2 | none (shader caches warm) | yes, also at the GPU's lowest clock (231 MHz, 12 fps) |
| 3 | `VKD3D_CONFIG=adreno_7xx_extra_compat` (VKD3D-Proton's spec-exact paths for Adreno 7xx: fp16 denormals and conversions, wave128) | yes |
| 4 | `IR3_SHADER_DEBUG=nofp16` and `TU_DEBUG=noubwc` (Turnip: all shader math in 32 bits, no texture compression) | **gone** |
| 5 | `IR3_SHADER_DEBUG=nofp16` only | yes: so it is the texture compression (UBWC), not the 16-bit math |
| 6 | `FD_DEV_FEATURES=ubwc_all_formats_compatible=0` (compression off only on images read in several formats) | yes: not the format-cast claim |

So it is Turnip's texture compression (UBWC: the Adreno's lossless compression of images in memory).
Turning it off for the whole game costs memory bandwidth on every image, so the next step narrows it
down. On the Adreno 750 (`a7xx_gen3` in Turnip's device list) Turnip claims
`ubwc_all_formats_compatible`: an image that will be read in several formats (D3D12 casts formats far
more than D3D11) keeps its compression, on the assumption that the hardware reads it right in any of
them. Freedreno's `FD_DEV_FEATURES` overrides such a claim for a test (a wrong name makes the driver
exit, so the name was checked in the built driver first): start 6 runs with
`FD_DEV_FEATURES=ubwc_all_formats_compatible=0`, which turns compression off only for those images.

**Parked by the maintainer (2026-11-29)**, for items that affect playability more. Where it stands:

- The spots come from UBWC on some image that is not a format-cast one. The likely next suspect is
  compression metadata left uninitialized: D3D12 games reuse ("alias") memory between images inside
  a frame, and only render targets and depth buffers must be cleared or discarded on first use.
  Next tests: VKD3D-Proton's `disable_color_compression`, `disable_depth_compression`,
  `disable_uav_compression` and `force_initial_transition`, one start each, then Turnip's
  `TU_DEBUG=perf` (it logs each image it compresses or not) to name the image.
- A newer Mesa base (the next 6.3 item) may already fix it: test the spots on it first.
- Stray is back on Direct3D 11 (`utdeck-env` restored from `utdeck-env.before-dx12`); the DX12 settings
  are kept as `utdeck-env.dx12-parked` in `compatdata/1332010`. `TU_DEBUG=noubwc` is the known
  workaround (clean picture, more memory traffic), not measured.
- Patch 0007 stays: without it no Direct3D 12 game using `GetClockCalibration` starts on the Adreno 7xx.
- Checked on Mesa 26.3.1 (runtime `.5`, 2026-11-29, `-dx12` without test switches): the same spots.
  So the newer base does not fix it. Debugging stopped there by the maintainer; Stray back on
  Direct3D 11. If it is picked up again: the per-image-type tests above, then a report to Mesa
  (Turnip, KGSL, UBWC, VKD3D-Proton, Unreal Engine 4.27) with the photo and the six starts. Start 1's spots stopping matched the end of compiling and the GPU dropping to
its lowest clock, which looked like a cause; start 2 ruled both out.

## Step 8: a newer Mesa base, 26.3.1 (2026-11-29)

Our Mesa so far is Droidian's Debian Mesa (`panxiao81/debian-mesa`, `adb4b85`): upstream 26.2.5 plus one
patch of theirs, "vulkan/wsi/wayland: present through android_wlegl gralloc buffers", without which
Turnip cannot show a frame on Lomiri. Outside its packaging and CI files the tree is upstream 26.2.5
exactly (checked with `git diff mesa-26.2.5 adb4b85^`). Droidian has published nothing newer.

Mesa's releases now: 26.2.8 (fixes only), **26.3.1** (2026-11-18, the newest stable), main. 26.3.1
is the base: a release rather than main for what we ship. What it brings for the Adreno 7xx, among
others: `VK_KHR_shader_maximal_reconvergence` and `VK_KHR_shader_quad_control` (`has_getfiberid` in
`a7xx_base`), so shader model 6.7 for Direct3D 12. It still has the KGSL clock stub, so patch 0007 is
still needed.

The new set, [`tools/mesa-build/patches-26.3/`](../../tools/mesa-build/patches-26.3/):

| Patch | On 26.3.1 |
|---|---|
| 0000 Droidian's android_wlegl presenting | applies as is (their commit, author kept) |
| 0001 queue global priority | as is |
| 0002 one KGSL submission per command buffer | rebased: 26.3 reworked the submit (one profiling object, a failed submission handled in place); the profiling object and the error handling go with the last submission |
| 0003, 0004 zink's EGL without a DRM device | as is |
| 0005 wlegl: only RGBA formats | as is |
| 0006 no reserved descriptor set for VKD3D-Proton | as is |
| 0007 the KGSL clock | rebased: only the msm line moved |
| 0009 X11: wait for each frame under Xwayland on KGSL | new, 2026-12-02 ([x11-with-the-gpu.md](x11-with-the-gpu.md)); no effect until Mesa is built with X11 (0008 is the experimental one, kept aside) |
| 0010 GLX: DRI3 and zink detection in pseudo-drm builds | new, 2026-12-02: Mesa builds a KGSL-only Turnip without libdrm ("pseudo-drm") and left GLX's DRI3 and zink path out |
| 0011 Vulkan WSI: dma-buf (DRM) images in pseudo-drm builds | new, 2026-12-02: without it every Vulkan X11 swapchain crashed (DRM image settings read as CPU ones); the dma-buf implicit sync parts stay off, so Wayland is unchanged |
| 0012 Wayland (android_wlegl): draw straight into Lomiri's gralloc buffers | new, 2026-12-02: [graphics-paths.md](graphics-paths.md), optimization A; measured the same day and made the default (`UTDECK_WLEGL_DIRECT=0` keeps the copy) |

Made in a separate worktree (`build/mesa-src-26.3`), one commit per patch; the set applied to a clean
26.3.1 gives the same tree. `build-zink.sh` takes `MESA_BASE=26.3.1` (the default stays 26.2.5) and
fetches the tag from upstream when it is missing. Runtime `11.16-20261129.5`: runtime `.4` with only
the `gpu` part rebuilt on 26.3.1, so the two differ only in Mesa.

The first build stopped at configuration: Mesa 26.3 asks for `wayland-protocols` 1.49 or later (the
XML descriptions of Wayland's protocols, turned into code while building), and the build image has
UBports' 1.45. The image now also carries upstream 1.50 (checksum as published with the release) in
`/opt/wayland-protocols-1.50`, and only the 26.3 build puts it first (`cross-aarch64-wlp150.ini`), so
the 26.2.5 build is unchanged. Nothing of it reaches the phone.

Installed on the OnePlus Ace 5 (runtime `.4` stays beside it). First check, the D3D12 capabilities
(`UTDECK_D3D12_CAPS_ONLY=1 d3d12test.exe`): "turnip Mesa driver 26.3.1", feature level 12_0 as before,
**shader model 6.7** (6.6 on 26.2.5; 6.7 is also the highest our test program's headers can ask for),
the rest unchanged.

### Stray on 26.3.1 against 26.2.5 (2026-11-29)

Stray (Direct3D 11, DXVK 3.2), the usual spot, overlay Full, on the charger: a warm-up start first (the
new driver compiles its shaders again), then a measuring start from skin 34 °C (`steam-1332010-120436`),
collected at about 5.5 minutes. Against the two 26.2.5 runs of step 5 (split on, as now):

| Run | Mesa | Start | Minute 2 | 3 | 4 | 5 | 180-330 s: fps at mean GPU clock | fps per 100 MHz |
|---|---|---|---|---|---|---|---|---|
| `024215` | 26.2.5 | 39 °C | 23.4 | 19.1 | 16.6 | 16.0 | 17.5 at 320 MHz (92 % busy) | 5.5 |
| `095006` (split off) | 26.2.5 | 36 °C | 29.0 | 23.2 | 20.3 | 18.2 | 21.1 at 404 MHz (90 %) | 5.2 |
| `120436` | **26.3.1** | 34 °C | 28.3 | 21.7 | 19.9 | 18.8 | 20.5 at 353 MHz (95 %) | **5.8** |

The frame rate follows the GPU clock again (the cooler start held it up longer), so the fair figure is
frames per GPU clock over minutes 3-5.5, when all three runs sit at skin 55 °C: 5.8 fps per 100 MHz
on 26.3.1, where the 26.2.5 runs at the clocks around it give 5.2-5.5. Roughly 5-10 % more frames per
clock, from a single run, so a direction rather than a figure. The GPU is busier (95 % against
90-92 %): less idle time between its work. Smoothness the same or better: the 1 % longest frames from
72-73 ms in minutes 3-5 (26.2.5: 78-80 and 59-79 ms), and no hitches once in the spot. The 70 hitches
the run counts in minute 1 are the load into the level (40-80 s, after the menu at about 100 fps),
which fell into minute 0 in the other runs; from 80 s on there are none.

So 26.3.1 is at least as good as 26.2.5 on the Adreno 750, likely a little faster, and gives shader
model 6.7 for Direct3D 12. Before it becomes the base for every phone it has to run on stone
(Adreno 619, an older KGSL that may lack the calibrated-timestamp call: patch 0007 then leaves the
extension off, as it was) and the Nothing Phone (1).

### 26.3.1 on stone (2026-11-29)

stone (kernel 5.4) reports `Adreno619v2`, so `prefix-dlls.sh` picks DXVK 2.7.1 there (checked). Its KGSL
does not know `IOCTL_KGSL_READ_CALIBRATED_TIMESTAMPS` (the same read-only call from Python: "Inappropriate
ioctl for device"), so patch 0007 leaves calibrated timestamps off, as they always were on the Adreno
619 (no persistent counter). Runtime `11.16-20261129.5` installed (`11.16-20261128.8` stays beside it);
the app there is still 0.3.66 with its older `utdeck-compat` (no game scope), which does not matter for
this test. To run: Ys: Memories of Celceta (Turnip and DXVK under load, and the reworked patch 0002
against KGSL's hang detection) and an OpenGL check through zink.

Results on stone:

- **Ys: Memories of Celceta** (DXVK 2.7.1, chosen automatically): 59-60 fps in a 3D area, GPU at 700 MHz
  and 87 % busy. The log's only errors were there on the old runtime too (the game's Vulkan
  `apiVersion` 0, GStreamer `qos` lines from its intro video).
- **wiliwili** turned out to use Direct3D 11 (DXVK), not OpenGL: about 75 fps, no driver errors.
- **No GPU hang**: KGSL's `snapshot/faultcount` is 0 and no snapshot was taken since boot. (KGSL's
  `reset_count` rose by 18 between the two apps, but on this kernel it counts every GPU power-up,
  `_adreno_start` after each slumber, not only recoveries: it stayed still while each app ran.)
- **OpenGL through zink** (`gltest`, stage 1.3): desktop OpenGL 4.6 and OpenGL ES 3.2, the triangle and the
  compute shader exact (0 wrong), "Mesa 26.3.1"; a window on Lomiri with vsync, 300 frames presented, no
  GL errors, 39.5 fps against 40.6 on the old runtime (the same F12 limit, unchanged).

A cosmetic slip found here: `prefix-dlls.sh` labelled the choice "2.7.1 (auto: Adreno 6xx6)" (a
shell default expansion printed the generation twice); it now prints the model, "2.7.1 (auto:
Adreno619v2)". It reaches stone with the next install.

So 26.3.1 works on stone as 26.2.5 did. The Nothing Phone (1) (Adreno 642L, `a6xx_gen4`) is left.

### 26.3.1 on the Nothing Phone (1) (2026-11-29)

`Adreno642Lv1` (Turnip calls it "Adreno 7c+ Gen 3", the same GPU): DXVK 2.7.1 chosen automatically, the
new label reads "2.7.1 (auto: Adreno642Lv1)". Its KGSL lacks the calibrated-timestamp call too, and
only `a7xx_gen3` has the persistent counter, so nothing changes there. Runtime `.5` installed beside
`.8` (app 0.3.67, game scope in use); `gltest` copied over for the zink check.

- **OpenGL through zink**: exact on both runtimes; the window on Lomiri with vsync, 300 frames: 50.6 fps on
  26.2.5, **54.3 fps** on 26.3.1, steadier (240 of 269 frames in the 60 Hz band, against 154).
- **Ys IX** in a 3D area: runs, no new errors, no GPU fault (`snapshot/faultcount` 0). The game's
  memory was 2.84-2.95 GB against 2.70 GB at the same point of an earlier run on 26.2.5, and the phone
  had 366-447 MB available against about 1,000 MB; steady over a minute (no leak), so a one-off
  difference (another point in the game, other programs), not a growth. To watch on this 8 GB phone.

So 26.3.1 runs on all three phones. It can become the base: `MESA_BASE` defaults to 26.3.1 from the
next runtime build, and 26.2.5 stays buildable with `MESA_BASE=26.2.5`.

## Step 9: F12, OpenGL games with vsync on (2026-11-29)

Stage 1.4 found two waits when an OpenGL game keeps vsync on through zink: Lomiri answers each frame's
callback late, and Mesa's EGL for zink (`dri2_wl_kopper_swap_buffers_with_damage`) waits for that answer
before it hands the frame's GPU work to zink, so the two add up. Its conclusion was "no vsync wait, a
frame limiter" for games: `MESA_VK_WSI_PRESENT_MODE=mailbox` for Vulkan and `vblank_mode=0` for OpenGL.
The first is in `defaults.env`; **the second never was** (not in the history either), so every OpenGL
game that asks for vsync still pays both waits. The port's item 10 measured it on the OnePlus Ace 5:
74.7 fps with vsync through zink, 117.5 with the vendor driver.

`vblank_mode` is a driconf option, and our Mesa is built with `-Dxmlconfig=disabled`; the environment
override (`src/util/xmlconfig.c`) is outside the `WITH_XMLCONFIG` parts, and on the phone Mesa
confirms it ("default value of option vblank_mode overridden by environment"). `gltest wayland 600` on
the OnePlus Ace 5 (runtime `.5`, Mesa 26.3.1, the app asking for swap interval 1):

| | Frame rate (median) | Frames per band (<6 / 6-10.5 / 10.5-14 / 14-20 ms) |
|---|---|---|
| as now | 84.9 fps (11.57 ms) | 2 / 10 / 530 / 27 |
| `vblank_mode=0` | 263.6 fps (3.48 ms) | 560 / 9 / 0 / 0 |

26.3.1 waits less than 26.2.5 did (84.9 against 74.7 fps), but still well under the panel's 120.

Two ways out: `vblank_mode=0` as a default (stage 1.4's plan: no vsync wait at all, as Vulkan games run
already), or a Mesa change that keeps vsync. **The maintainer chose to keep vsync** (2026-11-29): a game
that asks for vsync stays paced by the compositor, with no runaway frame rate and no extra heat, and old
games that time themselves by vsync keep their speed.

Mesa patch [`0008-egl-wayland-zink-two-frames-in-flight-with-vsync.patch`](../../tools/mesa-build/patches-26.3/0008-egl-wayland-zink-two-frames-in-flight-with-vsync.patch):
zink's EGL path (`dri2_wl_kopper_swap_buffers`) gets two frame callbacks of its own, used in turn, and
a swap waits for the one asked for two frames ago instead of the previous one. So zink draws a frame
while Lomiri answers for the one before, and the game is never more than two frames ahead of the
compositor. `UTDECK_EGL_FRAMES_IN_FLIGHT=1` is the old behaviour (for the A/B test, and the way back for
a game). The other EGL paths are unchanged. Runtime `11.16-20261129.6` (the `gpu` part only).

Measured on the OnePlus Ace 5 without installing the runtime (only its `lib/gpu/gl` copied to a test
folder, the rest from runtime `.5`), `gltest wayland 600`, the app asking for vsync:

| EGL | Frames in flight | Frame rate (median) | Frames per band (<6 / 6-10.5 / 10.5-14 / 14-20 ms) |
|---|---|---|---|
| runtime `.5` | 1 | 84.1 and 85.5 fps (11.6 ms) | 0 / 2 / 542 / 25 |
| patched | 1 (`UTDECK_EGL_FRAMES_IN_FLIGHT=1`) | 85.4 fps (11.56 ms) | 0 / 3 / 548 / 18 |
| patched | 2 | **179.4 fps** (4.80 ms) | 336 / 222 / 8 / 3 |
| patched, zink's swapchain FIFO (no `MESA_VK_WSI_PRESENT_MODE=mailbox`) | 2 | 182.0 fps (4.77 ms) | 346 / 217 / 5 / 1 |

With two in flight the game runs faster than the 120 Hz panel: Lomiri answers a frame callback for a
frame it never showed too (two commits within one refresh, both answered at the next composite), so on
Lomiri a callback means "composited or replaced", not "shown". The frame callbacks are the only pacing
on this path (the swapchain under EGL does not wait, FIFO or not), so the simple form of the patch gives
up vsync, which is what the maintainer wanted kept. Taken out of the build set: kept in
`tools/mesa-build/patches-26.3/experimental/` (the build reads only the folder's own `*.patch`), runtime
`.6` not installed anywhere.

**The fix chosen (the maintainer, 2026-11-29): no vsync wait for OpenGL games only when a frame limit
is set.** `game-run.sh` exports `vblank_mode=0` when `UTDECK_FPS_LIMIT` is on (a game's own `vblank_mode`
wins), so the limit, already placed on the panel's grid through the display service (stage 5.2), paces
the game alone. Without a limit the game's vsync stays (about 85 fps on the OnePlus Ace 5): never faster
than the panel either way. Measured with `gltest wayland` set up as `game-run.sh` sets a game up (the
service's cap and timing file, MangoHud hidden with `fps_limit_method=early`), on the OnePlus Ace 5:

| Limit (panel mode) | vsync on (as before) | `vblank_mode=0` |
|---|---|---|
| 40 (120 Hz) | 40.0 fps, 448 of 449 frames at 20-30 ms | 40.0 fps, 449 of 449 |
| 60 (60 Hz) | 60.0 fps, 446 of 449 at 14-20 ms | 60.0 fps, 439 of 449 |
| 90 (90 Hz) | 82.1 fps, 62 frames at 14-20 ms, one at 32 ms | **90.1 fps**, max 14 ms |
| 120 (120 Hz) | 84.7 fps | **120.1 fps**, max 11.3 ms |

Up to 60, the app's list today, vsync's wait (about 11.7 ms) fits inside the limit's period, so nothing
changes there; the change matters from about 85 up, so its use comes with 6.7 (90 and 120 in the app's
list where the panel offers them). F12 is closed by it, as far as UTDeck can go: a game with vsync and
no limit stays at about 85 fps on this panel (Lomiri's late frame callbacks, which also answer for frames
never shown, so they cannot pace more than one frame in flight).

## Status

- 2026-11-29: started; DXVK 3.2's requirements read, Turnip's support per GPU read from the source.
- 2026-11-29: DXVK 3.2 built into runtime `11.16-20261129`; the choice per GPU in `prefix-dlls.sh` and
  `game-run.sh`. Not installed yet.
- 2026-11-29: runtime `11.16-20261129` on the OnePlus Ace 5; Stray on DXVK 3.2: at least as fast as 2.7.1.
- 2026-11-29: Tales of Arise on DXVK 3.2: at least as good as 2.7.1, from a warmer start. DXVK 3.2 stays the
  default on Adreno 7xx.
- 2026-11-29: patch 0002 made switchable per GPU (off on Adreno 7xx), runtime `11.16-20261129.2`; not installed.
- 2026-11-29: runtime `11.16-20261129.2` on the OnePlus Ace 5; Stray with the split off twice (48 °C and
  36 °C starts): about 8.7 submissions a frame instead of 13.5, and the same frame rate at the same GPU
  clock. No measurable cost or gain from the split on the Adreno 750.
- 2026-11-29: patch 0002 back on for every GPU (`UTDECK_KGSL_SPLIT=0` only for tests), runtime
  `11.16-20261129.3`, installed on the OnePlus Ace 5.
- 2026-11-29: D3D12 on the Adreno 750: feature level 12_0, shader model 6.6 (stone: 11_1, 5.1); 12_1 needs
  ROVs, 6.7 a newer Mesa, 12_2 ray tracing pipelines and mesh shaders Turnip does not have.
- 2026-11-29: Stray set to Direct3D 12 (`GAME_ARGS=-dx12`); its "out of video memory" stop traced to
  Turnip's calibrated timestamps on KGSL, fixed with Mesa patch 0007; runtime `11.16-20261129.4`
  installed on the OnePlus Ace 5.
- 2026-11-29: Stray's DX12 spots narrowed to Turnip's UBWC (six starts); parked by the maintainer. Stray
  back on Direct3D 11.
- 2026-11-29: Mesa 26.3.1 base (patches-26.3), runtime `11.16-20261129.5` installed on the OnePlus Ace 5;
  D3D12 shader model 6.7. Stray to be measured against 26.2.5.
- 2026-11-29: Stray on 26.3.1: about 5-10 % more frames per GPU clock than 26.2.5, as smooth; stone and the
  Nothing Phone (1) still to run before it becomes the base for all.
- 2026-11-29: Stray's DX12 spots also on 26.3.1; debugging stopped (the maintainer), Stray on Direct3D 11.
- 2026-11-29: 26.3.1 on stone: Ys, wiliwili and zink's GL test fine, no GPU fault; the Nothing Phone (1) left.
- 2026-11-29: 26.3.1 on the Nothing Phone (1): zink faster (54.3 against 50.6 fps), Ys IX fine; 26.3.1 runs on
  all three phones.
- 2026-11-29: F12: OpenGL games get no vsync wait when a frame limit is set (`game-run.sh`); 90 and 120 then
  reached exactly (85 with vsync). The two-frames Mesa patch kept aside. 6.3's items done.
- 2026-11-29: the new `game-run.sh` (F12) and `prefix-dlls.sh` (the DXVK label) on the OnePlus Ace 5.
