<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="artwork/utdeck-banner-dark.svg">
    <img alt="UTDeck" src="artwork/utdeck-banner-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <b>Windows and Linux games on an Ubuntu Touch phone, like on a Steam Deck.</b><br>
  Your Steam library and your own games, with a controller or touch, on a phone that stays a phone.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/status-alpha-E95420" alt="Status: alpha">
  <img src="https://img.shields.io/badge/Ubuntu%20Touch-24.04--2.x-E95420" alt="Ubuntu Touch 24.04-2.x">
  <img src="https://img.shields.io/badge/GPU-Adreno%20(Turnip)-informational" alt="GPU: Adreno, through Turnip">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="License: MIT"></a>
</p>

> [!WARNING]
> UTDeck is an **alpha**. It is tested on few phones and few games, and things will break. Nothing in UTDeck
> flashes the phone or changes the system: it is an app plus files in your home folder, and it can remove
> itself (Settings, "Uninstall UTDeck").

## What it is

UTDeck is an Ubuntu Touch app that runs games:

- **Windows games** through Wine for ARM64, with **FEX** translating x86 code to ARM64, **DXVK** and
  **VKD3D-Proton** turning Direct3D 8-12 into Vulkan, and **Turnip** (Mesa's open driver for Adreno GPUs)
  drawing it.
- **Linux games** built for x86 or x86-64, through FEX and an x86 system that the app downloads.
- **Steam games**: Steam's own ARM64 client runs hidden in the background and does the downloads, the sign-in
  and the DRM; UTDeck's app is the interface. You can also add **your own games** (a folder with an `.exe`, or
  an installer), each in its own Wine prefix.

It is a normal Lomiri app: calls, messages and the rest of the phone keep working, and a game is one card in
the app switcher.

## What works

- **Library**: Steam games and your own games together, with cover art; installing and uninstalling Steam
  games from the app; signing in to Steam with its QR code.
- **The best build of each Steam game**, chosen automatically (Windows ARM64 over Linux x86-64 over Windows
  x86-64, and so on), with a per-game override.
- **Controllers** over USB and Bluetooth (Xbox-style pads and others), and the whole app usable with
  a controller.
- **In-game menu** (the controller's Home button, or a tap on the small button that shows after a touch): frame rate
  limit, performance overlay, performance level, touch controls, quit.
- **Touch controls** for Windows games and Steam's Linux games (for Linux games the phone's port must support them): on-screen sticks and buttons you can move and resize. They step aside
  when a real controller connects and come back when it leaves.
- **Per-game settings**: Wine base (Wine 11 or Proton 11's Wine), resolution (lower resolutions are scaled to
  the full screen), launch options, frame limit, overlay, performance level, and CPU and GPU clock limits for
  games that run badly on every preset ([how to write them](docs/custom-performance.md)).
- **Performance overlay and frame limiter** (MangoHud), and performance levels that keep the phone within its
  temperature limits.
- **Game icons in the app drawer**: start a game straight from Lomiri.
- **Updates from the app**: the game runtimes and the x86 system are downloads from this repository's releases,
  installed and updated in Settings.

Games played on the main test phone include Celeste, Need for Speed: Most Wanted (2012), Stardew Valley,
BeamNG.drive, Stray and Tales of Arise (Windows builds), and Aperture Desk Job and Goat Simulator (Linux builds).
The notes for each are in [docs/ut-deck/](docs/ut-deck/).

## Not yet

- Linux ARM64 builds of games are not used yet.
- Steam's own interface (store, friends, Big Picture) is not shown: UTDeck's app replaces it.
- Games with kernel-level anti-cheat do not run (as on any Wine-based setup).
- UTDeck is not in the OpenStore: it needs an unconfined app (it starts Steam, Wine and its own services),
  which the OpenStore does not accept.

## Phones

UTDeck needs **Ubuntu Touch 24.04-2.x** and an **Adreno GPU that Turnip supports**. It never names a phone in its
code: what a phone needs beyond that (a CPU boost while a game runs, X11 drawn on the GPU, the vendor's thermal
values) comes from the phone's Ubuntu Touch port, through interfaces UTDeck defines.

| Phone | SoC / GPU | Ubuntu Touch | Status |
|---|---|---|---|
| OnePlus Ace 5 (`giuliac`) | Snapdragon 8 Gen 3 / Adreno 750 | 24.04-2.x, the `giuliac-ut` port| main test phone, everything above |
| Nothing Phone (1) (`Spacewar`) | Snapdragon 778G+ / Adreno 642L | 24.04-2.x | tested through stage 5 (the app, Steam, the first games) |
| Redmi Note 12 5G (`stone`) | Snapdragon 4 Gen 1 / Adreno 619 | 24.04-2.x | the first development phone; low end |

What UTDeck asks of a port is listed in
[stage6-port-items-for-giuliac-ut.md](docs/ut-deck/stage6-port-items-for-giuliac-ut.md).

## Install

1. Download the app (`utdeck.alphaliu01_*_arm64.click`) from [Releases](https://github.com/alpha-liu-01/UTDeck/releases).
2. Install it on the phone with the **OpenStore** app or **UT Tweak Tool** (both install a downloaded click), or
   from a PC over adb with this repository's script:
   ```sh
   tools/app-build/install-click.sh utdeck.alphaliu01_VERSION_arm64.click
   ```
3. Open UTDeck. Its setup page downloads the game runtime (about 230 MB) and, if you want Steam, installs
   Steam's client and signs you in with Steam's QR code (scan it with the Steam app on another phone).
4. For Linux games, download the x86 system in **Settings, Wine** (about 430 MB, 1.6 GB unpacked).

Building from source: [tools/app-build/](tools/app-build/) (the app), [tools/wine-build/](tools/wine-build/)
(the runtime), [tools/mesa-build/](tools/mesa-build/) (UTDeck's Mesa).

## How it works

```mermaid
flowchart TB
    app["UTDeck app (QML)<br/>library, settings, controller navigation"]
    steam["Steam ARM64 client<br/>hidden, on a virtual X screen"]
    run["game-run.sh<br/>input helper, overlay, menu, performance levels"]
    subgraph rt["UTDeck runtime"]
        wine["Wine ARM64 + FEX<br/>DXVK, VKD3D-Proton"]
        linux["x86 system + FEX<br/>for Linux games"]
        mesa["UTDeck's Mesa<br/>Turnip, zink"]
    end
    lomiri["Lomiri (Mir), Xwayland"]
    gpu["Adreno GPU (KGSL, the vendor kernel's driver)"]
    app --> steam --> run
    app --> run
    run --> wine --> mesa
    run --> linux --> mesa
    mesa --> gpu
    wine --> lomiri
    linux --> lomiri
```

The full story, stage by stage, starts at [feasibility-and-roadmap.md](docs/ut-deck/feasibility-and-roadmap.md).

Game setup notes include the verified [Diablo II setup](docs/games/diablo-ii.md), using D2DX and
d2pad for a Vulkan rendering path and controller support on Ubuntu Touch.
Every problem met so far and how it was solved is in [lessons-learned.md](docs/lessons-learned.md).

## How this is built

The maintainer develops UTDeck with AI assistance (Claude models): research, code, builds and documentation.
Every change that touches the hardware is checked against the vendor's values and the real phone, and every
claim in the notes is traced to a source or a measurement. UTDeck's Mesa patches carry a `Generated-by: LLM`
line and are not sent upstream. If AI involvement rules a project out for you, that is a fair choice.

## Origin

This repository is a fork of [ARMDeck](https://github.com/GabrielCRadu/ARMDeck), a project that runs Steam on a
OnePlus 8 with mainline Linux instead of Android. ARMDeck's own files (its phone's packages, scripts and
documents) were removed here; they are in ARMDeck's repository, and UTDeck's notes link to them where UTDeck
built on them.

## Thanks

- [DroidDeck](https://github.com/Droid-Deck/DroidDeck): Steam on Android handhelds, the model for the
  experience, and the source of UTDeck's logo (see [artwork/](artwork/)).
- [Hangover](https://github.com/AndreRH/hangover) and [Wine](https://www.winehq.org); Valve's
  [Proton](https://github.com/ValveSoftware/Proton) and the Steam client.
- [FEX](https://github.com/FEX-Emu/FEX), [DXVK](https://github.com/doitsujin/dxvk),
  [VKD3D-Proton](https://github.com/HansKristian-Work/vkd3d-proton),
  [Mesa](https://gitlab.freedesktop.org/mesa/mesa) (Turnip and zink),
  [MangoHud](https://github.com/flightlessmango/MangoHud).
- [UBports](https://ubports.com) and Ubuntu Touch, [Halium](https://github.com/Halium) and
  [libhybris](https://github.com/libhybris/libhybris).
- [panxiao81/debian-mesa](https://github.com/panxiao81/debian-mesa) (Turnip on libhybris) and
  [varmd/wine-wayland](https://github.com/varmd/wine-wayland); [Winebox](https://github.com/fredldotme/Box64AndWine),
  the first Wine on Ubuntu Touch.
- [ARMDeck](https://github.com/GabrielCRadu/ARMDeck), which this started from.

The full list of projects UTDeck follows is in [docs/sources.md](docs/sources.md).

## License

UTDeck's own files are MIT licensed, see [LICENSE](LICENSE). The logo and the app icon are GPL-3.0, as they come
from DroidDeck's artwork ([artwork/LICENSE](artwork/LICENSE)). Patches to other projects (Wine, Mesa, MangoHud)
follow those projects' licenses.

## Disclaimer

UTDeck is an independent project, not affiliated with, endorsed or sponsored by Valve, Canonical, UBports,
OnePlus, Nothing, Xiaomi, Qualcomm or DroidDeck. Steam and Steam Deck are trademarks of Valve Corporation;
Ubuntu is a trademark of Canonical; all trademarks belong to their owners.

Everything here is provided as is, without warranty of any kind. Games push a phone hard: it gets warm and the
battery drains fast. The authors accept no liability for any damage or loss from using this project.
