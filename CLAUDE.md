# Rules for Claude

## Language

- Talk to the maintainer in Romanian.
- Everything that goes into the repository is in English: documents, code comments, script
  output, commit messages.

## Writing style

1. **Never use the em dash** (U+2014). Use a comma, a colon, parentheses or a plain hyphen `-`
   instead. Avoid the en dash (U+2013) too: for ranges use a plain hyphen, e.g. `45-52 °C`.
   This applies everywhere: chat, markdown files, code comments, commit messages.

2. **No needlessly abstract or niche wording.** The maintainer has real hands-on experience
   (rooting, custom ROMs, flashing) but does not know every piece of specialist jargon. When a
   niche term appears, explain it briefly the first time.

   Examples of terms that need a short explanation:
   - *device tree / DTS* = the file that describes the hardware to the kernel
   - *zap shader* = signed firmware without which the GPU does not start
   - *pressure-vessel* = the container Steam runs games in
   - *remoteproc* = the auxiliary processors in the SoC (audio DSP, sensor DSP)

   Prefer direct wording over academic wording. "The GPU does not start without this file"
   beats "signed firmware dependency is an initialization precondition".

## Hardware safety

A software bug can be fixed; a burnt component cannot. Every change that affects the hardware
(voltages, regulators, charging, thermal limits, frequencies, audio levels, display) is checked
against the vendor sources and the real device before it is handed over, and never goes beyond
the manufacturer's values. Never write to the phone (flash, erase, set slots) without the
maintainer's explicit OK at that moment.

## Working rules (set by the maintainer, 2026-10-04)

1. **Everything that reaches GitHub is in English**: documents, code comments, script output,
   commit messages, file names.
2. **One thing at a time.** Finish the task in progress before starting another. If the
   maintainer starts something new while a task is open, say so and finish or explicitly park
   the open task first.
3. **Every problem is a lesson.** Record each problem met and how it was solved (or why it is
   still open) in [docs/lessons-learned.md](docs/lessons-learned.md), right when it happens.
4. **Goal for games:** almost every game compatible, and squeeze out every bit of performance by
   removing pointless losses (overhead, debug leftovers, bad defaults).
5. **Final goal:** a stable, efficient system where gaming is genuinely pleasant, like a Steam
   Deck, where every menu and option works.
6. **Sources are checked for news at the start of every working session** (set 2026-10-05): every
   outside project we use is listed in [docs/sources.md](docs/sources.md). At the start of each
   session run `python tools/check-sources.py`, without `--if-older-than` (a time threshold once
   skipped a check and missed a day of DroidDeck work), and tell the maintainer, briefly, what is
   relevant to UTDeck (fixes for our chip, new versions of what we patch, ideas for other
   devices). New sources the maintainer mentions go into that list.

## Project context

UTDeck runs Windows and Linux games on Ubuntu Touch phones (Halium: the vendor's Android kernel and
drivers under Ubuntu Touch), aiming at a Steam Deck-like experience on Lomiri. Its parts:
- the app (`app/`, a QML click): the library, installs, settings, controller navigation;
- the runtime (`tools/wine-build/`): Wine for ARM64 with FEX for x86 code, DXVK, VKD3D-Proton, and
  UTDeck's own Mesa (Turnip for Vulkan, zink for OpenGL, over Qualcomm's KGSL driver,
  `tools/mesa-build/`), released as a download the app installs;
- hidden Steam (Valve's ARM64 client on an invisible X screen) for Steam games, plus a compatibility
  tool that starts them through the runtime;
- the scripts on the phone (`tools/ut-probe/`).

The phones: the OnePlus Ace 5 (`giuliac`, Snapdragon 8 Gen 3, Adreno 750, panel 1264x2780) is the main
one now; its Ubuntu Touch port is the maintainer's separate `giuliac-ut` repository, and what UTDeck
asks of the port is in [docs/ut-deck/stage6-port-items-for-giuliac-ut.md](docs/ut-deck/stage6-port-items-for-giuliac-ut.md).
Earlier: `stone` (its own port, `stone-ut`; a 2400x1080 panel). UTDeck never names a phone in its code:
phone specifics go through the ports.

UTDeck's documents are in [docs/ut-deck/](docs/ut-deck/), starting with
[feasibility-and-roadmap.md](docs/ut-deck/feasibility-and-roadmap.md) and the stage roadmaps; problems
and fixes are in [docs/lessons-learned.md](docs/lessons-learned.md).

**This repository is a fork of ARMDeck**, a different project (a OnePlus 8 with mainline Linux). Its
documents are still here (every file directly in `docs/` except `docs/sources.md`, which lists
sources for both, and the newer part of `docs/lessons-learned.md`; for example
`docs/verification-log.md`, `docs/hardware-safety.md`, `docs/gaming-stack.md`), but they are not
UTDeck's and do not describe the maintainer's phones. Never take a phone fact (a panel size, a limit,
a driver) from them: read it from the phone in hand or from its port's documents.
