# Diablo II: Lord of Destruction

This is the verified setup for Diablo II: Lord of Destruction 1.13c with PlugY and D2DX on
Ubuntu Touch.

## Tested setup

- OnePlus Ace 5, Ubuntu Touch 26.04.1
- UTDeck's default Wine 11.16 runtime with Box64
- Diablo II: Lord of Destruction 1.13c
- D2DX 0.99.529 as the `glide3x.dll` wrapper
- d2pad 1.2.1 for controller support
- D2DX internal game size set to 800x600
- UTDeck touch controls in the default Xbox layout

The game folder stays outside the Wine prefix, in the user's Documents folder. Keep a backup of
`Save/` before changing the renderer or controller wrapper.

## Rendering

Install D2DX's 32-bit `glide3x.dll` next to `Game.exe`, then start the game with:

```text
-w -3dfx -txt
```

An example `d2dx.cfg` for the phone is:

```ini
[window]
scale=1
position=[-1,-1]
frameless=true

[game]
size=[800,600]
filtering=0

[optouts]
noclipcursor=false
nologo=false
novsync=false
noaa=false
nomotionprediction=false
```

D2DX converts the Glide output to Direct3D 11. UTDeck's DXVK then sends it through Vulkan and
Turnip. This path also lets the MangoHud overlay draw the FPS counter and touch controls.

## Controller support

d2pad is installed as the game's `ijl11.dll` proxy. The original library is kept as
`ijl11o.dll`. d2pad 1.2.1 was verified with the 1.13c game files, D2DX, PlugY, and UTDeck's
virtual Xbox controller.

The important d2pad log lines are:

```text
d2pad 1.2.1 ... game patch 1.13c
d2pad active (412 patch values set)
XInput: using xinput1_4.dll
pad 0 connected
```

Use the default touch layout so UTDeck exposes the Xbox controls to Wine:

- Left stick: movement
- Right stick: skill aim
- A: interaction or the left skill
- X, B, Y, RB, RT: F1-F5
- LT plus X, B, Y, RB, RT: F6-F10
- LT plus A: F11
- D-pad: belt columns 1-4
- L3: character panel
- R3: inventory
- Select: automap
- Start: game menu

In panels, d2pad maps A to a left click and X to a right click. The `LT + Select` skill picker
binds skills through Diablo II's own skill list, so no mouse positioning is needed for hotkeys.

## UTDeck settings

The per-game environment can use:

```text
HODLL=wowbox64.dll
GAME_ARGS="-w -3dfx -txt"
UTDECK_TOUCH_CONTROLS=1
UTDECK_FILL=1
UTDECK_WAYLAND_LANDSCAPE=1
UTDECK_OVERLAY=fps
UTDECK_OVERLAY_POSITION=top-left
```

The default Xbox touch layout is preferable with d2pad. Custom keyboard buttons and virtual mouse
buttons are useful for games without controller support, but they are not needed for Diablo II
once d2pad is installed.

## Known limits

- d2pad supports single-player mode and uses XInput pad 0.
- d2pad's Linux documentation verifies Lutris with Proton 7. Its operation with UTDeck's
  Hangover/Wine runtime was verified separately on the phone above.
- The original game's 2D renderer does not provide a Vulkan surface, so MangoHud touch controls
  are not visible there. D2DX is the working renderer path for visible controls and the FPS overlay.
