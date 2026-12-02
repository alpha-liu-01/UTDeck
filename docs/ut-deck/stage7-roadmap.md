# Stage 7: games beyond Windows x86

Started 2026-12-01. The goal and the routes are in [feasibility-and-roadmap.md](feasibility-and-roadmap.md)
(stage 7): UTDeck runs every kind of build a game ships, as Valve's Steam Frame does, and when a game has
several it runs, in this order (the maintainer): **Linux ARM64, Windows ARM64, Linux x86-64, Windows
x86-64**. Android builds are not covered (Ubuntu Touch has Waydroid for them).

Terms used here:
- *native* = a program built for the phone's own CPU (ARM64), which runs with no translator.
- *FEX* = the translator that runs x86 code on ARM64. UTDeck uses it today inside Wine (as Windows DLLs);
  a Linux x86 program needs FEX as a Linux program (`FEXInterpreter`) and a folder with the x86 Linux
  libraries the program expects (a *root filesystem*, rootfs).
- *EGL* = the interface between OpenGL and the window system. On Ubuntu Touch, Lomiri's own apps get
  OpenGL ES through the Android GPU driver via libhybris (the layer that lets Linux programs use Android
  drivers); UTDeck's runtime also brings Mesa (Turnip for Vulkan, zink for OpenGL on top of Vulkan).

## Test programs

| Program | Builds | What it shows |
| --- | --- | --- |
| **wiliwili** 1.6.0 (a video client drawn with the GPU, with gamepad controls) | Windows x86-64 (runs today, stage 4.6), Windows ARM64 (zip), Linux ARM64, Linux x86-64 | every route with the same program |
| **BeamNG.drive** (the maintainer owns it; Steam) | Windows ARM64 with Vulkan, per the maintainer; controllers supported | a real game on the Windows ARM64 route, through Steam |
| **Aperture Desk Job** (Steam, free) | Linux x86-64 (installed on the Ace 5 as that build, ends within 2 s today) | Steam's own Linux x86-64 route (its FEX tool and Steam Linux Runtime) |

wiliwili's release assets (v1.6.0, read 2026-12-01): Windows x86-64 and ARM64 as zips; Linux x86-64 as a
flatpak only; Linux ARM64 as two flatpaks (OpenGL and OpenGL ES 2) and an AppImage and `.deb` built for
Ubuntu on the Nintendo Switch ("switchroot"). Ubuntu Touch has no flatpak, and a flatpak also needs its
runtime (the freedesktop platform, hundreds of MB, for the right CPU). The switchroot `.deb` was looked at:
built for an old Ubuntu (it needs OpenSSL 1.1, libwebp 6 and FFmpeg 4's libraries, none of them in Ubuntu
24.04), drawing through GLFW (a small window library built into the program, with both X11 and Wayland)
and loading `libEGL`, `libGLESv2` or `libGL` at run time. So the flatpak builds are replaced by
**builds from wiliwili's source** for Ubuntu Touch 24.04 (Linux ARM64) and for x86-64 (Linux x86-64),
with the same design: GLFW on Lomiri's Wayland, the phone's own libraries.

## Steps (proposed order: the shortest route first)

| Step | Route | What is new | Test |
| --- | --- | --- | --- |
| **7.1 Windows ARM64** | UTDeck's runtime with no translator: its Wine is ARM64 and runs ARM64 Windows programs as they are; DXVK 3.2 and VKD3D-Proton are ARM64X (native code inside) | DXVK 2.7.1 (Adreno 6xx) as plain ARM64; how Steam's ARM64 client chooses a game's Windows ARM64 build for UTDeck's compatibility tool | wiliwili's ARM64 zip as one of the user's own games; BeamNG.drive through Steam |
| **7.2 Linux ARM64** | the program runs directly on Ubuntu Touch, on Lomiri's Wayland | a launcher for Linux programs in UTDeck (`own-run.sh` starts `.exe` files only); the graphics route: the phone's own OpenGL ES (libhybris) or UTDeck's Mesa (zink on Turnip; Vulkan through Turnip) | wiliwili built from source for 24.04 arm64 |
| **7.3 Linux x86-64** | FEX as a Linux program with an x86-64 root filesystem; for Steam games, Steam's own chain (its FEX tool, app 3127680, over Steam Linux Runtime 2.0) | FEX built as a Linux program; the root filesystem; graphics through FEX's thunks (the x86 program's Vulkan or GL calls passed to the phone's own libraries) | Aperture Desk Job through Steam; wiliwili built from source for x86-64 |
| **7.4 Choosing the build** | the app and `steam-game.sh` pick a game's build in the maintainer's order | the order above instead of stage 3.7's "the Windows build" | a game with several builds runs the first in the order |

Exit (from the general roadmap, with BeamNG.drive added): wiliwili in each of the three new builds,
Aperture Desk Job's Linux x86-64 build and BeamNG.drive's Windows ARM64 build started from UTDeck's
library, drawing with the GPU, with sound and a gamepad, their numbers measured with the overlay; a game
with several builds runs the one first in the order above.

## Status

- 2026-12-01: started (this file). wiliwili's builds looked at; the flatpak builds to be replaced by
  builds from source. The first alpha release (end of Thursday, 2026-12-03) comes first; stage 7 does not
  change what the alpha ships.
- 2026-12-01: 7.1 begun. wiliwili's two Windows builds (one `wiliwili.exe` each: plain ARM64, and
  x86-64 as this phone's baseline) pushed to `Documents/UTDeck/Games/wiliwili-arm64` and `wiliwili-x64`
  for the maintainer to add. BeamNG.drive in Steam's data: Windows and Linux x86-64 from one shared
  depot (52-53 GB), launch entries `BeamNG.drive.exe` (Windows) and `BinLinux/BeamNG.drive.x64` (Linux),
  none marked ARM64, so its ARM64 build is likely inside the same depot (to read once installed); it is
  also a Linux x86-64 candidate for 7.3. Its install first failed in the app: stage 4.7's dialog page
  did not handle an install with two dialogs drawn inside Steam's main window; fixed in app 0.3.73
  ([stage4.7-steam-tasks.md](stage4.7-steam-tasks.md)), and the download started.
- 2026-12-01: **wiliwili's Windows ARM64 build runs, natively.** Added from `Documents/UTDeck/Games` and
  started from the library (the default base, NTSync, the controller seen): no translator in its
  process (no FEX DLL or helper), and it draws with Direct3D 11 (`d3d11.dll`, `dxgi.dll`,
  `d3dcompiler_47.dll`), so through DXVK 3.2's ARM64X file, whose plain ARM64 half is used here for the
  first time, on Vulkan and Turnip; about 240 MB in memory. Against its x86-64 build (through FEX's
  ARM64EC, `libarm64ecfex.dll` and the new `libarm64ecfex.so`), both on the home page, no frame limit,
  the same stretch (10-60 s):

  | build | fps | median frame | 1 % from | phone CPU | phone power |
  | --- | --- | --- | --- | --- | --- |
  | Windows ARM64 | 235.3 | 4.2 ms | 7.6 ms | 49.9 % | 9.7 W |
  | Windows x86-64 (FEX) | 219.7 | 4.5 ms | 7.3 ms | 38.7 % | 7.1 W |

  The native build draws about 7 % more frames. The home page does little CPU work per frame (the GPU
  redraws an unchanged page), so the translator's cost hides in spare CPU time. The phone-wide CPU and
  power do not compare the builds here: Steam was downloading BeamNG.drive (52 GB) on the small cores
  (95 % and 74 % busy in the two runs), and its load changes from minute to minute. To repeat after the
  download, with each program's own CPU time per frame (`group-cpu.py` or `thread-load.py`).
  Seen once, to watch: the x86-64 build stopped drawing at 65 s while on the screen (no CPU at all, its
  sampler stopped the same second, no pause line, Wine's focus file still "in front"), 9 s after a
  UTDeck game scope for BeamNG.drive ended (Steam runs a game's install scripts through UTDeck's
  compatibility tool during the download, so a second `game-run.sh` ran beside wiliwili's). Quit from
  wiliwili itself afterwards (exit 0).
- 2026-12-01: **7.2: wiliwili built from source for Linux ARM64, and running.** New `tools/native-build/`:
  an image (`utdeck-native-cross`, on top of the Mesa image: Ubuntu noble's arm64 libraries with UBports
  24.04-2.x pinned, the archives the phone uses), a CMake cross file, `phone-libs.sh` (the phone's
  library names, read over adb) and `build-wiliwili.sh [gles3|gl3]` (v1.6.0 pinned by commit; the
  choices of wiliwili's own flatpak recipe: the desktop platform, GLFW with Wayland and X11, EGL, the
  system's curl; output `bin/`, `resources/`, `lib/` and `run.sh`). The phone has FFmpeg 6.1, curl,
  WebP, OpenSSL 3, Wayland, EGL and libass, but not mpv or libplacebo: 39 libraries bundled (mpv, the
  FFmpeg parts and what they pull in; none that talks to the GPU), 46 MB of the 66 MB. Three faults on
  the way, each fixed: `libmpv-dev:arm64` pulls GLib's and Vulkan's development packages, which want an
  arm64 Python beside the host's (only its files unpacked); wiliwili's video code includes GLFW's X11
  header with the Wayland one (GLFW built with both, as in its recipe; GLFW picks Wayland on the phone);
  the program's search path for `lib/` came out as `/../lib` (Ninja runs the link in a shell, which
  expanded `$ORIGIN`; set with `patchelf` after the link).
  On the Ace 5 (a test folder, `utdeck-probe/native/wiliwili-gles3`, started over adb in the user's
  systemd): with the phone's default EGL driver, libhybris (the Android Adreno driver, the first of the
  two EGL drivers the phone registers), it crashes at start (SIGSEGV after libhybris's note on the old
  allocator, which the port hides behind `/dev/null`), also with Ubuntu Touch's `libtls-padding.so`
  preload that its apps get; to look into. With UTDeck's own Mesa (the variables `wine-env.sh` sets:
  its EGL vendor file, zink, Turnip) it runs: zink on Turnip (`libEGL_mesa`, `libgallium-26.3.1`,
  `libvulkan_freedreno`), 180 MB, the settings page drawn (screenshot), landscape under Lomiri's top bar.
- See [wiliwili-ubuntu-touch.md](wiliwili-ubuntu-touch.md) for the native build as a program of its own (it becomes an Ubuntu Touch click later).
- 2026-12-01: **7.2: native Linux ARM64 programs start from UTDeck's library** (app 0.3.74, which also
  brings the scripts). `gamecheck.py --programs` lists Linux programs (64-bit ELF executables, by their
  header; shared libraries left out) under "Linux programs:"; the app offers the ARM64 ones as "Linux
  ARM64" and puts a folder's programs in the maintainer's build order (Linux ARM64, Windows ARM64,
  Windows x86-64, x86), the largest first within each. `own-run.sh` skips the Wine prefix, Wine Mono and
  the desktop mode for one; `game-run.sh` recognises an ELF program (`UTDECK_NATIVE=1`), runs it as it
  is in its folder, with `env.sh`'s graphics settings (UTDeck's Mesa: zink on Turnip), and keeps the
  overlay and frame limit (MangoHud, a Vulkan layer, which zink draws through), the sampler (the program's
  memory by its path), the boost, keep-awake and the pause (the program's process and the ones it
  starts; no focus file, so while locked only); Wine's parts (prefix, DXVK, NTSync, its controller
  registry, the restart follow-up, `wineserver -k`) are skipped; an x86-64 Linux program is refused
  with a line in its log (stage 7.3). Checked with wiliwili (added from `Documents/UTDeck/Games/
  wiliwili-linux-arm64`): the log's native line, MangoHud loaded into it, the pause froze it on locking.
  It ran at about 75 fps, against about 180 when started by hand without the display wait: with no frame
  limit, an OpenGL program keeps its own vsync (stage 6.3's rule, F12: Mesa's EGL waits for Lomiri's
  late frame callback; an OpenGL game asking for vsync ran at 85 fps on this 120 Hz panel then too); a
  frame limit on its page turns the wait off and paces it. Not there yet for native programs: the
  frame statistics files (Wine's patches 0007 and 0031), so their log has no frame summary; "another app
  in front" (Wine's focus file).
- 2026-12-01: a native run always ended with "The game stopped right after starting" on the app's page
  (the maintainer: wiliwili ran a long while and quit normally): the page needs the game seen in front,
  read from Wine's focus file, which no native program writes. `game-run.sh` now writes "1" there for a
  native program as it starts. The maintainer also found that a frame cap of 120 (instead of the
  display's vsync) gives the native wiliwili a steady 120 fps.
- 2026-12-01: **7.1: BeamNG.drive runs its Windows ARM64 build.** The install holds three builds: `Bin64`
  (Windows x86-64, 865 MB), `BinArm64` (Windows ARM64, 474 MB) and `BinLinux` (Linux x86-64, 532 MB).
  Steam starts `BeamNG.drive.exe`, a 32-bit x86 launcher (under FEX), which chose `BinArm64` by itself:
  Wine on the phone reports an ARM64 machine, as Windows on Arm does. The game (`BeamNG.drive.arm64.exe`,
  native, no translator) draws with Vulkan (the maintainer's setting), on NTSync, with the scope's boost;
  720p at 60 % render scale, low: 49.6 fps on average over 430 s (median 18.9 ms, 1 % from 31.6 ms,
  9.9 hitches a minute), the GPU 77-81 % at 578 MHz (thermal level 1, cpu-max), the X4 at 3.2 GHz 57-60 %
  busy; 7-8 W; the hottest CPU zone 90-95 °C and the skin 59 °C (the vendor's thermal service manages
  the limits; a cooler level and a frame cap are for its recommendation later).
  **Memory: the most seen on UTDeck.** The phone had 1.5 GB available of 11 GB, with 2.3 GB in swap. The
  game's scope held 7.7 GB (5.5 GB anonymous, 1.5 GB shared memory): the game 2.2 GB of its own (PSS),
  and seven Chromium (CEF) helper processes for BeamNG's menus 3.6 GB together, 430-790 MB each, where
  such helpers take tens of MB on Windows. Each holds a private, anonymous 217 MB copy of `libcef.dll`'s
  code (and about 34 MB of its read-only data): the DLL's sections are 512-byte aligned in the file
  (FileAlignment 0x200, SectionAlignment 0x1000, normal for Windows), Linux maps files only at 4 KB
  positions, so Wine reads such sections into each process's own memory instead of sharing one mapping
  as Windows does. Upstream Wine and Proton do the same; on a phone it costs about 2 GB here (eight
  copies of about 250 MB). A lead for later (a Wine change, not for the alpha): keep one page-aligned
  copy of such an image and map it shared into every process, which would help every game with
  Chromium inside (launchers, menus) and every game of several processes.
- 2026-12-01: BeamNG.drive's first run, closed by the maintainer after 494 s: 49.1 fps on average,
  median 19.3 ms, 1 % from 31.3 ms, 9.0 hitches a minute, exit 0; the lowest available memory 1.29 GB,
  the game's memory up to 6.4 GB, swap up to 2.3 GB.
- 2026-12-01: **the memory fix: Wine patch 0033 (Proton's base: 0029), "map an image's unaligned
  sections from one page-aligned copy".** An image of at least 1 MB gets one copy in its prefix
  (`image-cache/<dev>-<inode>-<size>-<mtime>.img`, each section's file data at its virtual address, so
  every section is page-aligned there); the sections the image file itself cannot be mapped for are
  mapped from that copy, private and copy-on-write, so the game's processes share its pages until one
  writes to a page, and the kernel can drop them under pressure instead of swapping them. Made once,
  renamed into place when complete; an older copy of the same file is removed then; any failure leaves
  the image to Wine's read() as before; `WINE_UTDECK_IMAGE_CACHE=0` turns it off. Runtime
  `11.16-20261201.2` (the Wine part rebuilt; also the first with FEX's Linux-side helpers in it) pushed
  to the Ace 5 (the maintainer's OK). BeamNG.drive, the same place and settings, first start with it:

  | | without 0033 | with 0033 |
  | --- | --- | --- |
  | the game's scope | 7.7 GB (5.5 GB anonymous) | 4.6 GB (2.5 GB anonymous) |
  | the phone's available memory | 1.5 GB | 4.6 GB |
  | the game process (PSS) | 2.2 GB | 1.5 GB |
  | the seven CEF helpers (PSS) | 430-790 MB each, 3.6 GB | 124-506 MB each |
  | fps, GPU, power | about 47, 77-81 %, 7-8 W | about 47, 78 %, 8.1 W |

  The copies: 9 files, 351 MB on disk in BeamNG's prefix (the largest 268 MB, libcef.dll). No mapping
  errors; the log's only `err:virtual` lines are the same failed reservations of 1.3 TB, 512 GB and
  256 GB as without the patch (more address space than this kernel gives a process; the game goes on).
- 2026-12-01: 0033 checked on the other kinds of Windows programs (runtime `11.16-20261201.2`, the Ace 5):
  Stray (x86-64 through FEX's ARM64EC): 126 MB of copies made (the largest 88 MB, the game's own
  program), a steady 30 fps (its cap), no mapping error, 1.52 GB of its own memory of which 109 MB now
  file-backed; Goat Simulator (32-bit x86 through FEX's WoW64): 86 MB of copies, 12 of them mapped in the
  game's process, 58.8 fps in Goatville, no mapping error, 76 MB file-backed. A single-process game
  shares nothing, but its code can now be dropped and read again under memory pressure instead of going
  to swap. With BeamNG.drive (ARM64, eight processes) the three kinds pass. Not yet: Proton's base
  (patch 0029 there, not built yet); the time the first start spends making the copies was not
  measured.
- 2026-12-01: Proton's runtime rebuilt with patch 0029 (`proton11.0-20261201.2`, the Wine part; FEX's
  helpers in it too). Both runtimes released by the maintainer's decision as pre-releases on commit
  1db5a54 (which holds both patches): `runtime-11.16-20261201.2` (SHA-256 `3cbd858b...098403468`) and
  `runtime-proton11.0-20261201.2` (`1d7eeef1...dd90c8c27b`), and `runtimes.list` names both, so the next
  click offers them. Patch 0029 has not yet run on Proton's base on a phone (Need for Speed: Most Wanted
  is the test).
- 2026-12-01: **patch 0029 checked on Proton's base** (Need for Speed: Most Wanted, the 2012 game, on the
  Ace 5). The phone's Proton runtime was still `proton11.0-20261129.2`: the new `runtimes.list` pushed (the
  maintainer's OK), and the app's Update in Settings > Wine fetched `proton11.0-20261201.2` from its GitHub
  release, its SHA-256 checked by `get-runtime.sh` (so the alpha's update route, list to install, ran once
  with a real release). The game on Proton's base and prefix (`pfx-proton`), at the usual spot:
  - 28 copies made in `pfx-proton/image-cache`, 393 MB on disk, nearly all the EA app's (its own CEF,
    `libcef.dll`, 225 MB; `EADesktop.exe`, 33 MB; its services and launchers) and Steam's
    `steamclient64.dll` (27 MB). No mapping error, no `err:virtual` line.
  - The copies are mapped into six processes, 408 MB of mappings in all, of which 114 MB is in memory
    (`EADesktop.exe`: 271 MB mapped, 48 MB in memory). Without the patch each process holds its own full
    read of these sections, so up to about 290 MB is saved here; less than BeamNG.drive's 3 GB, since the
    EA app runs one CEF process, not seven.
  - The game itself: a steady 40.1 fps (its limit) over 40 s, the worst frame 33.8 ms; `NFS13.exe` 970 MB
    of its own (PSS); the phone 5.3 GB available of 11 GB, 2.2 GB in swap.
  - Disk: each prefix keeps its own copies, so this game, run on both bases, has two sets (389 MB in `pfx`
    from the default base's run the same evening, 393 MB in `pfx-proton`). Worth a cleanup rule later
    (a prefix's copies go with the prefix, but nothing trims them while it stays).
- 2026-12-01: **7.3 started.** What Steam's own route needs (read on the Ace 5): Steam's FEX tool (app
  3127680, FEX `FEX-2607-76-g37265b1`) starts the game's Steam Linux Runtime container under FEX, with an
  ARM64 pressure-vessel (`SteamLinuxRuntime_soldier/pressure-vessel-arm64`, shipped by Valve) and a
  *graphics provider*: an x86 system with an x86 Mesa, `/usr/share/guestos/fex-mesa` on SteamOS, or the
  folder `STEAM_COMPAT_GRAPHICS_PROVIDER` names. FEX uses that folder as its root filesystem outside the
  container; inside, the container's x86 `/usr` is the root and pressure-vessel brings the graphics
  drivers in from the provider. FEX's thunks (bridges to the phone's ARM64 libraries) are off by
  default: on the Steam Frame the x86 Mesa runs under FEX. So what UTDeck supplies, for Steam's Linux
  games and for the user's own x86-64 Linux programs alike, is **one x86 system with an x86-64 Mesa that
  drives this phone's GPU**: UTDeck's Mesa (Turnip over KGSL, zink, EGL, all eight patches) built for
  x86-64. Its Lomiri presenting patch needs no Android library in the program (the Wayland protocol and
  dma-buf handles only), and the KGSL commands are the same on 64-bit x86 and ARM, so FEX passes both
  through unchanged.
  - Done on the PC: `TARGET=x86_64 tools/mesa-build/build-zink.sh` (new option; the image gained the
    x86-64 development packages; the ARM64 build is unchanged), and `tools/fex-rootfs/build-x86-system.sh`
    (new): FEX's Ubuntu 24.04 image (checked by its XXH3 hash), its x86-64 Mesa (26.1.6 from a PPA, for
    desktop GPUs) replaced by UTDeck's, the other GPUs' Vulkan drivers removed (Turnip is the only one the
    loader finds, so a failure shows instead of a software fallback); `graphics_provider.json` kept for
    Steam's tool. 425 MB packed, 1.6 GB unpacked.
  - Soldier's runtime on the phone cannot stand in for it: its `files/` is stored by content (folders
    `00`, `01`...) and rebuilt by pressure-vessel from `mtree.txt.gz`; FEX called `/bin/sh` there "Invalid
    or Unsupported elf file".
  - Aperture Desk Job's Vulkan requirement (subgroup operations in every shader stage, stage 3.9) should be
    met here: Turnip gives them to every Adreno 7xx (`has_getfiberid` in `a7xx_base`), and the Ace 5 has
    an Adreno 750. To confirm with `vulkaninfo` under FEX.
  - Next: the x86 system on the phone, then FEX alone (a shell), `vulkaninfo` through FEX on Turnip, a
    Wayland window (`vkcube-wayland`, `es2gears_wayland`), then wiliwili built for x86-64 from the user's
    library, then Steam's route with Desk Job.
- 2026-12-01: **7.3: an x86-64 program draws on the Ace 5's GPU through FEX, and shows on Lomiri.** The x86
  system pushed (425 MB, SHA-256 checked on the phone; no adb drop) and unpacked to
  `utdeck-probe/fex-rootfs/Ubuntu_24_04`. With Steam's FEX (`FEX_ROOTFS` at that folder, started in the
  user's systemd with `WAYLAND_DISPLAY=wayland-0`):
  1. an x86-64 shell: runs (Ubuntu 24.04.4, glibc 2.39). Stage 3.7's failure on stone (the x86 loader
     could not open `libc.so.6` from a folder root filesystem) does not happen here;
  2. x86-64 `vulkaninfo`: `Turnip Adreno (TM) 750`, Mesa 26.3.1 (our x86-64 build), Vulkan 1.4; subgroup
     operations in all six shader stages (vertex, tessellation, geometry, fragment, compute), which
     Aperture Desk Job's Vulkan renderer requires;
  3. x86-64 `vkcube-wayland` (Vulkan): the cube drawn and shown on Lomiri (screenshot), through the
     android_wlegl presenting of our x86-64 Mesa;
  4. x86-64 `es2gears_wayland` (OpenGL ES through EGL and zink): drawn and shown (screenshot).
  The session's `LD_PRELOAD` (Ubuntu Touch's ARM64 `libtls-padding.so`) cannot load into an x86 program
  ("cannot be preloaded ... ignored"): harmless, and UTDeck's launcher is to clear it for FEX.
- 2026-12-01: **7.3: Aperture Desk Job through Steam's route, prepared.** Steam started it before as
  `fex-compat-tool waitforexitandrun -- SteamLinuxRuntime_soldier/_v2-entry-point --verb=waitforexitandrun
  -- <game>`, and it ended within 2 s (no graphics provider). Three things stand between it and the
  screen: the graphics provider; hidden Steam's environment, which every game inherits (`SDL_VIDEODRIVER=x11`
  and the invisible X screen `:50`, ARM64 driver paths); and the game's own SDL2, built with X11 only, no
  Wayland driver (read from `libSDL2-2.0.so.0`). SDL2 can hand all its calls to another SDL2 build
  (`SDL_DYNAMIC_API`, which this one supports), and soldier has SDL2 2.32.10 with Wayland. So:
  - `steam-run.sh`: `STEAM_COMPAT_GRAPHICS_PROVIDER` at the x86 system's `graphics_provider.json`, only
    when that folder is on the phone;
  - a second compatibility tool, `utdeck-linux` (`tools/ut-probe/steam-compat-linux/`, pushed by
    `steam-push.sh` into `compatibilitytools.d/utdeck-linux`): Linux to Linux, soldier required (which
    brings Steam's FEX layer), chosen per game; its script sets `SDL_VIDEODRIVER=wayland` and
    `SDL_DYNAMIC_API` at the container's SDL2, clears `LD_PRELOAD`, logs (account-safe names only) and
    runs the rest of Steam's command line. Where Steam places it in the chain (before FEX's tool, or
    inside the container) is not known yet; the log says.
- 2026-12-01: **Desk Job's first start through `utdeck-linux`: "Failed to initialize Vulkan".** The chain ran
  as FEX's tool, soldier's container, then `utdeck-linux` inside it (`machine x86_64`), then the game,
  which reached Steam's API and showed its error through `zenity` (on Lomiri, so the container reaches
  Wayland). pressure-vessel had taken the drivers from hidden Steam's ARM64 `VK_DRIVER_FILES` and
  `__EGL_VENDOR_LIBRARY_FILENAMES`, looked for those paths inside the graphics provider, found nothing,
  and gave the game no Vulkan driver (lessons-learned). `utdeck-linux` now runs first (no
  `require_tool_appid`), as ARM64 code: it clears those variables and starts Steam's FEX tool with the
  runtime's entry point itself, as Steam does. Also in the game's environment: `VK_INSTANCE_LAYERS=
  VK_LAYER_VALVE_rpo:VK_LAYER_VALVE_fdm_injection` from Steam (Valve layers not on this phone; to watch
  whether the Vulkan loader skips them).
- 2026-12-01: **Desk Job's Vulkan renderer is X11-only; Vulkan itself works in the container.** After
  `utdeck-linux` was moved first (no `require_tool_appid`), pressure-vessel took our x86-64 Turnip from
  the provider (`/run/gfx/main/usr/lib/x86_64-linux-gnu/libvulkan_freedreno.so`), and the same chain
  run by hand gave, inside soldier's container under FEX: `vulkaninfo` with Turnip on the Adreno 750
  (also with Steam's two missing Valve layers requested), and soldier's SDL2 2.32.10 (through Python's
  `ctypes`) with the Wayland driver, `SDL_Vulkan_LoadLibrary` and a Vulkan window, all without errors.
  The game still failed: `SDL_DYNAMIC_API` did hand its SDL to soldier's (the x86 loader's trace), but
  its renderer, `librendersystemvulkan.so`, links `libxcb` itself and creates its surface with
  `vkCreateXcbSurfaceKHR` (no Wayland surface function in it), and our x86 Mesa offers no X11 surface
  (built for Wayland only). So Desk Job needs X11 to present. Mesa can present to X11 without DRI3 (the
  X11 extension for sharing GPU buffers, which Xwayland here cannot use with KGSL buffers):
  `MESA_VK_WSI_DEBUG=sw` copies each frame through the CPU, by shared memory (MIT-SHM). Lomiri's
  Xwayland runs as `:0` (rootless, `-shm`, started on demand, `-terminate`).
  Also found: the x86 system's `ld.so.cache` does not list `libgallium-26.3.1.so` (copied in after the
  image was made), so pressure-vessel cannot follow `libEGL_mesa.so.0`'s needs ("Could not find
  libgallium-26.3.1.so ... ignoring"): OpenGL games would get no EGL driver. `build-x86-system.sh` must
  rebuild the cache.
- 2026-12-02: **Desk Job waits for the port's P7 (X11 with the GPU), the maintainer's choice**, instead of
  UTDeck's CPU path (our Mesa with X11 and `MESA_VK_WSI_DEBUG=sw`, a few copies per frame). Read for it:
  Lomiri's Xwayland `:0` offers MIT-SHM, Present and GLX but no DRI3, and Mesa uses MIT-SHM for its CPU
  path only with DRI3, so today each frame would cross the X socket. What the port needs to know is in
  [stage6-port-items-for-giuliac-ut.md](stage6-port-items-for-giuliac-ut.md), P7's update of 2026-12-02
  (who needs X11, DRI3 and the buffer import through libhybris, starting Xwayland for a game, the test
  clients UTDeck can build). Left on the Ace 5 meanwhile: the x86 system, `steam-run.sh` with the
  graphics provider, `utdeck-linux` with Desk Job mapped to it (it shows Vulkan's error until X11
  works), and the scratch folders `/tmp/pvtest` and `utdeck-probe/pvdbg` (traces, safe to remove).
- 2026-12-02: **The port's P7 is done: Lomiri's Xwayland draws on the GPU and offers DRI3** (giuliac-ut
  `c761e81`, image `612d5204...`, read on the Ace 5 the same day: the image's Xwayland on `:0` without
  `-shm`). It takes Turnip's buffers from `/dev/dma_heap/system` with no copy, and a fullscreen window
  may even reach Lomiri with none at all (a flip, expected from the code, not measured). What UTDeck
  needs for Desk Job, OpenGL (GLX) games and possibly Steam's own interface is in
  [x11-with-the-gpu.md](x11-with-the-gpu.md): Mesa built with X11 for both CPUs, a patch so its X11
  swapchain waits for each frame (on Xwayland Mesa 26.3 never does, and KGSL gives no implicit sync),
  `DISPLAY=:0` in `utdeck-linux`, and the `ld.so.cache` fix. The rest waits until after the alpha
  release and stage 8.2, unless the maintainer decides otherwise.
- 2026-12-02: **Mesa patch 0009, the wait for each frame on X11, done** (the maintainer asked for it
  first). On KGSL, Mesa's X11 swapchain now waits for each frame's fence on its own present thread
  before handing the frame to Xwayland, in every present mode; `UTDECK_X11_WAIT_FOR_FRAMES=0` turns it
  off for measuring. Checked on the PC: the set applies, Turnip with X11 compiles with it (a throwaway
  build), and the shipped ARM64 build still builds. It has no effect until Mesa is built with X11
  ([x11-with-the-gpu.md](x11-with-the-gpu.md), step 1).
- 2026-12-02: **Mesa built with X11 for both CPUs** (the maintainer: X11 first, then Desk Job; stage 8
  waits). Vulkan's X11 surfaces, EGL's X11 platform and GLX, all through zink and Turnip; GLX kept in
  the runtime's own `lib/gpu/glx/` so hidden Steam on Xvfb never loads it; the x86 system gets our GLX.
  Every library the new files need is on the Ace 5 and in the x86 system. Details and what changes for
  what already runs: [x11-with-the-gpu.md](x11-with-the-gpu.md), "Mesa built with X11". Next: the
  x86-64 libraries into the phone's x86 system, then `vkcube`, `glxgears` and `es2gears_x11` under FEX on
  `:0` (with the maintainer's OK).
- 2026-12-02: **X11 tests on the Ace 5, steps 1 and 2** (the maintainer's OK; windows not yet): the x86-64
  Mesa in the phone's x86 system; under FEX on `:0`, Vulkan offers X11 surfaces, EGL on X11 runs zink on
  Turnip, and after three fixes GLX does too (OpenGL 4.6, accelerated): Mesa patch 0010 (GLX's DRI3 path
  in Mesa's build without libdrm), the old Mesa's Vulkan layers removed from the x86 system, and Mesa
  patch 0011 (Vulkan's dma-buf images for X11 in that build; without it every X11 swapchain crashed,
  Desk Job's included). No GPU fault. Details: [x11-with-the-gpu.md](x11-with-the-gpu.md).
- 2026-12-02: **X11 step 3: windows on the Ace 5.** x86-64 `vkcube` (Vulkan), `glxgears` (GLX, 120 fps in
  step with the panel) and `es2gears_x11` (EGL) under FEX on `:0` drew on the GPU and showed on Lomiri;
  no fault. One problem, asked from the port: an opaque X11 window is handed to Lomiri as `BGRA_8888`
  and blended with the wallpaper (`vkcube`'s background, alpha 0.2, showed it through). Next: Desk Job.
- 2026-12-02: **The port fixed opaque X11 windows** (giuliac-ut `f64d8ee`, image `3f6be1ed...`, installed):
  depth-24 windows reach Lomiri as opaque `RGBX_8888` buffers. UTDeck's check: the right fix now; it costs
  an opaque game two GPU copies per frame (one more than Wayland), to measure with Desk Job; two ways to
  cut it are noted for the port. Also from the port: Lomiri aborts when an X11 client dies at its first
  window and comes back on `:1`, so UTDeck takes the X display from the session and checks its socket.
  Details: [x11-with-the-gpu.md](x11-with-the-gpu.md).
- 2026-12-02: **`vkcube` solid with the port's fix**: on image `3f6be1ed...`, x86-64 `vkcube` under FEX on
  `:0` showed a solid background (the maintainer looked); no fault. **X11 with the GPU works for x86-64
  programs: Vulkan, GLX and EGL.** Next: Aperture Desk Job.
- 2026-12-02: **Graphics paths and their copies written down** ([graphics-paths.md](graphics-paths.md)): every
  way a picture reaches Lomiri (Windows and Linux games, Wayland and X11), with copies per frame (1 GPU
  copy on Wayland, 2 on X11 for an opaque window after the port's fix, 0 for a transparent one), and
  the ways to cut them: zero copies on Wayland by Turnip drawing into Lomiri's buffers (UTDeck's
  Mesa), one or zero on X11 (the port), each to be measured on a real game first.
- 2026-12-02: **Desk Job parked** (the maintainer started optimization A of
  [graphics-paths.md](graphics-paths.md) first). Where it stopped, nothing of it on the phone yet:
  `utdeck-linux` picks X11 when the session's X server offers DRI3 (display read from the session, its
  socket checked; a DRI3 check through Python's ctypes, tried on the PC), else Wayland as before;
  `build-x86-system.sh` also takes our GLX, removes the old Mesa's Vulkan layers and rebuilds
  `ld.so.cache` (checked: our libraries listed). Open before pushing: `tar` could not read
  `var/cache/ldconfig/aux-cache` (left root's by the cache step), so the tarball lacks that file, and the
  script did not notice (`tar`'s error is lost in the pipe into `zstd`).
- 2026-12-02: **Optimization A built** (Mesa patch 0012: on Wayland, Turnip draws straight into Lomiri's
  gralloc buffers; off unless `UTDECK_WLEGL_DIRECT=1`). Both builds pass; not on the phone yet.
- 2026-12-02: **Optimization A measured and made the default** (Mesa patch 0012): correct in `vkcube`, Ys IX,
  Stray and Celeste, never measurably slower, 54-70 MB less GPU memory per game; `UTDECK_WLEGL_DIRECT=0`
  keeps the copy. Also corrected: the games' 2780x1264 swapchain is the Ace 5's own 1264x2780 panel
  sideways, not larger than the screen ([graphics-paths.md](graphics-paths.md)).
