# Custom performance settings for a game

Some games run badly on every preset: Balanced is too slow for them, and Full speed makes the phone hot until it
slows itself down. For these, a game's settings page has a **Custom** performance choice where you write your own
limits for the CPU and GPU. This guide explains what to write there and how to find good values.

## Where it is

Open the game's page in UTDeck, then its settings, then **Performance**. The choices are:

| Choice | What it does |
|---|---|
| Recommended (...) | Shown only for a game that has a measured recommendation. These are values tested for that game on phones like yours. |
| Full speed | No limits: every part runs at its top until the phone's temperature limits step in. This is the default for a game without a recommendation. |
| Balanced | The `auto` profile described below: middle clocks that keep the phone cool. |
| Custom | Your own text, in the field that appears below the choice. |

The Performance choice appears only on a phone whose Ubuntu Touch port offers clock profiles (UTDeck's
performance service, version 2). If you do not see it, your phone's port does not offer this yet, and there is
nothing to set.

## What the field does

A **clock** is how fast a part of the chip runs, in steps the chip supports. The field sets **ceilings**: the
highest step each part may use while the game runs. It never makes a part run faster than its top step:

- Each value is rounded down to the nearest step the chip supports.
- A value above a part's top step means the top step.
- The phone's own temperature limits stay in force at every setting. A ceiling can only lower a clock, never
  remove a protection.

Why lower clocks can make a game smoother: a phone at its top clocks heats up within minutes, and then its
temperature limits cut the clocks hard, often in the middle of a fight. A game held at a middle clock, together
with a frame rate limit the game can always reach, stays cool and keeps the same frame rate for a long session.

While a profile is in use, the CPU boost is off. The boost would only keep each core at its ceiling while the
game waits for the next frame, which costs power and gains nothing.

## How the chip is described

A phone's CPU has several **clusters**: groups of cores of the same kind. UTDeck does not need to know your
phone's model. It sorts the clusters by core size, as the kernel reports it, and gives them **roles**:

| Role | Which cores |
|---|---|
| `big` | the cluster with the biggest cores (often a single core) |
| `mid` | the next largest cluster (only on chips with 3 or more clusters) |
| `other` | any cluster between `mid` and `little` (only on chips with 4 clusters) |
| `little` | the cluster with the smallest cores |
| `gpu` | the graphics processor |

Each part also has a **device name**: `policy0`, `policy2` and so on for the CPU clusters (named after the first
core in each), and `gpu`. Clocks are written in **kHz**: 1000 kHz is 1 MHz, so 1939200 is 1939.2 MHz, about
1.94 GHz.

## What you can write

Write one or more items, separated by commas. Spaces and capital letters are removed when the page saves the
text. Only letters, digits, `:` and `,` are accepted, at most 200 characters.

| Item | Meaning | Example |
|---|---|---|
| `auto` | The Balanced profile (the rules in the next table). | `auto` |
| `ROLE:PERCENT` | After `auto`: that role at this share of its top clock, 1-100, instead of `auto`'s rule. It only works together with `auto`. | `auto,big:70` |
| `DEVICE:KHZ` | That device at most at this clock, in kHz. It replaces `auto`'s value for that device. | `auto,gpu:680000` |
| `gpu:KHZ` | For the GPU, a number above 100 is read as kHz, not as a percentage. | `gpu:770000` |
| `off` | No ceilings. The same as Full speed. | `off` |

If the same part is named twice, the last value wins. A device value always wins over `auto`'s value for that
device.

`auto` works out its ceilings from your phone's own clock steps, by role:

| Role | `auto`'s ceiling |
|---|---|
| `big` | 60 % of its top clock |
| `mid` | the same clock as `big` |
| `other` | 37 % of its top clock |
| `little` | 30 % of its top clock |
| `gpu` | 70 % of its top clock |

A percentage you give for a role is always a share of that role's own top clock. For example, `mid:70` means
70 % of the `mid` cores' top clock, not of the `big` core's.

### Example: the OnePlus Ace 5

This is what the roles and `auto` mean on the OnePlus Ace 5 (Snapdragon 8 Gen 3), from its port's clock tables:

| Role | Device | Cores | Top clock (kHz) | `auto` (kHz) |
|---|---|---|---|---|
| `big` | `policy7` | 1 (Cortex-X4) | 3302400 | 1939200 |
| `mid` | `policy2` | 3 (Cortex-A720) | 3148800 | 1920000 |
| `other` | `policy5` | 2 (Cortex-A720) | 2956800 | 1075200 |
| `little` | `policy0` | 2 (Cortex-A520) | 2265600 | 672000 |
| `gpu` | `gpu` | Adreno 750 | 903000 | 629000 |

On that phone:
- `auto,big:70` puts the big core at 2304000 kHz (70 % of 3302400 is 2311680, rounded down to a step);
- `auto,gpu:80` puts the GPU at 720000 kHz;
- `auto,gpu:834000` puts the GPU at 834000 kHz.

On another phone, the same text gives that phone's own values. Percentages therefore travel better than kHz
values when you share a setting.

To see your own phone's device names and clock steps, run this in the Terminal app:

```sh
busctl --system get-property io.github.alphaliu01.utdeck.Performance1 \
    /io/github/alphaliu01/utdeck/Performance1 io.github.alphaliu01.utdeck.Performance1 Tables
```

It prints each device, how many steps it has, and the steps in kHz.

## Finding good values

1. **Choose a frame rate limit the game can hold** in its heaviest scenes: 30, 40, 45 or 60, from the game's
   Frame rate limit choice. A steady 40 feels better than a frame rate that swings between 40 and 60.
2. **Start with Balanced.** Turn the performance overlay on at **Full** (it shows the CPU and GPU load, their
   clocks and the temperatures).
3. **Play for at least 10 minutes in a heavy scene.** Short tests mislead: the phone only gets hot after a few
   minutes.
4. **If the frame rate stays below the limit,** see what holds it back:
   - The GPU load is near 100 %: raise the GPU, for example `auto,gpu:80`, then `auto,gpu:90`.
   - The GPU is not busy, but the game is still slow: usually one game thread fills a whole core. Raise the big
     core, for example `auto,big:70`, then `auto,big:80`. This was the case in Ys IX.
   - Several cores are busy: raise `mid`, for example `auto,big:70,mid:70`.
5. **Raise one thing at a time, by about 10 points,** and test again. Change the thing that is holding the game
   back, not everything at once.
6. **If the phone gets hot and the frame rate drops after some minutes,** you went too high. Go one step back,
   or lower the frame rate limit.
7. **If the game holds its limit easily,** try lower values. It will run just as smoothly, cooler, and with less
   battery used.

If no setting holds the frame rate you want without heating up, use a lower frame rate limit. A lower
resolution (the game's own setting, or Resolution on its UTDeck page) also takes load off the GPU.

## Checking what was applied

Each run writes a log in `~/utdeck-probe/wine/games/` (one `.log` per run, named after the game and the time).
The game's page in UTDeck also shows the last run's summary. These are the lines from a Ys IX run with
`auto,big:70` on the OnePlus Ace 5:

```
performance: clock profile auto (kHz) policy7 2304000, policy2 1920000, policy5 1075200, policy0 672000, gpu 629000
performance: held (hold 1), thermal level 4 gpu, the clock caps lifted
performance: clock ceilings (kHz) policy0 672000, policy2 1920000, policy5 1075200, policy7 2304000, gpu 629000
performance: the CPU boost off under the clock profile (a game's UTDECK_BOOST would keep it)
```

The first line is what `auto` worked out, with your roles already applied. The third line shows the ceilings
the phone actually set, after rounding down to its steps.

An item UTDeck could not read is logged and left out, and the rest still applies. For example, `auto,gpu:fast`
and `big:70` (a role without `auto`) give:

```
performance: clock ceiling "gpu:fast" not understood (role:percent), left out
performance: clock ceilings by role ( big=70 ) need auto in UTDECK_CLOCKS, left out
```

## The performance level

The in-game menu (the controller's Home button) also has a **Performance level**. It decides which part gives
way first when the phone is hot: the CPU or the GPU. The temperature limits themselves are the same at every
level. On the OnePlus Ace 5 the levels are 1 cpu-max, 2 cpu, 3 balanced, 4 gpu and 5 gpu-max, and 0 is the
port's default. The level you choose in the menu is kept for that game.

The level works under the clock ceilings, as a safety net: if the phone still gets hot, it decides what slows
down first. Choose a level toward whatever your game needs most. For example, the recommendations use level 4
(gpu) for Stray and Ys IX and level 2 (cpu) for Tales of Arise.

## Share what works

If you found values that hold a game's frame rate for a long session, please open a **Game report** issue with
the frame rate limit, the Performance text, the level, your phone and how long you played. Good results become
**recommendations** that UTDeck applies to that game by default (in
[game-defaults.env](../tools/ut-probe/game-defaults.env)). The measurements behind the current recommendations
are in [stage6.9-thermal-levels.md](ut-deck/stage6.9-thermal-levels.md).
