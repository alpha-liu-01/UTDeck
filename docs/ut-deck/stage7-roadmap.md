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
