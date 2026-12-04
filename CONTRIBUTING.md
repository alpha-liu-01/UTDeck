# Contributing to UTDeck

UTDeck grows through the people who use it: someone with a different phone, a game nobody has tried, a fix for
something that annoyed them. Thank you for being one of them.

## The short version

1. **Be honest about what you tested.** Say what you ran it on and what happened, including what failed.
2. **Keep hardware within the manufacturer's limits.** A software bug can be fixed. A burnt component cannot.
3. **Credit other people's work** and respect its license.
4. **Say when AI helped you,** and stand behind the result yourself.
5. **Respect the projects we build on,** including their rules.
6. **Protect privacy:** yours and other people's.
7. **Be kind.** The [Code of Conduct](CODE_OF_CONDUCT.md) applies everywhere in this project.

## 1. Honest reports

- Name the phone (model and codename), its Ubuntu Touch version and channel, and the UTDeck version.
- Use these words with these meanings:
  - **Verified:** tested on a real phone. Say by whom, on which phone, and when.
  - **Builds:** it compiles or packages, but has not run on a phone.
  - **Untested:** written, not yet built or run.
- Failures and partial results are welcome. "This game does not start, here is the log" helps the next person as
  much as a success does.
- Do not repeat a claim from another project, forum or AI answer as fact without checking it. Link the source so
  others can check it too.

## 2. Hardware safety

UTDeck itself changes no voltages, charging or display timings: what a phone needs beyond the stock system (a CPU
boost while a game runs, thermal levels) comes from its Ubuntu Touch port. Some changes still act on the hardware:
CPU and GPU frequency requests, thermal limits, audio levels. For these:

- **Stay within the manufacturer's values.** The reference is the phone's vendor kernel and configuration. Equal
  or more conservative is fine; beyond it is not accepted as a default.
- **Show your source and your test.** Link the vendor file the value comes from, describe how you tested it on
  the phone, and say how to undo it.
- **Never ask users to switch off a protection** (a thermal limit, a volume limit) to make something work. Fix
  the cause instead.

## 3. Credit and licenses

- Keep the authorship of work you bring in: the `From:` line of a patch, `Signed-off-by` lines, SPDX headers,
  copyright notices. Link where it came from.
- Your contribution is licensed like the file it goes into: MIT for UTDeck's own files, GPL-3.0 for `artwork/`,
  and the upstream project's license for patches to Wine, Mesa, MangoHud and the others.
- Sign off your commits (`git commit -s`). The `Signed-off-by` line means you agree to the
  [Developer Certificate of Origin](https://developercertificate.org/).
- Do not add files you have no right to share: proprietary firmware or drivers, Steam or game files, keys,
  someone else's work without permission.

## 4. AI assistance

AI-assisted contributions are welcome here, on the same terms as any other contribution:

- **Disclose it.** Add an `Assisted-by:` line to the commit message naming the tool, for example
  `Assisted-by: Claude`, and mention it in the pull request.
- **You are the author.** Understand every line, test it on a real phone where it matters, and answer review
  questions yourself.
- UTDeck itself is built with AI assistance, and says so in the README.

**Other projects have other rules, and we follow them in their spaces.** UTDeck's Mesa patches, for example, are
marked `Generated-by: LLM` and are not sent to Mesa. Before you send anything upstream, read that project's policy
on AI-assisted work.

## 5. Respect the projects we build on

UTDeck exists because of the projects listed under Thanks in the [README](README.md).

- Report a bug to the project that owns it (Valve, Wine, Mesa, FEX, UBports, a phone's port) with a reproduction
  that does not depend on UTDeck. Do not file UTDeck problems on their trackers.
- When a problem is not UTDeck's, say so: "this is a Steam bug", with a link to their issue, is a good answer.
- Do not imply endorsement. UTDeck is not affiliated with Valve, Canonical, UBports or any phone maker.

## 6. Privacy

Logs and screenshots can identify a person or a phone. Before you post them, remove:

- IMEI, serial numbers, MAC and Bluetooth addresses
- Wi-Fi names, IP addresses, account and user names, Steam account names and numbers
- anything from other people (messages, names, faces)

Never post passwords, tokens or keys, and never post Steam's `config.vdf`, `loginusers.vdf` or
`localconfig.vdf`. If you posted something by mistake, ask in the issue and it will be removed.

## 7. How to contribute

- **Report a game:** open a **Game report** issue.
- **Report a phone:** open a **Phone report** issue: whether UTDeck sets up and runs a game on it.
- **Report a bug:** open a **Bug report** issue: what you did, what you expected, what happened, and the logs.
- **Send a pull request:** one topic per pull request, with what it changes and how you tested it. Comments and
  documents in English. Scripts in POSIX `sh` where possible, in the style of the files around them. Do not name
  a phone in UTDeck's code: phone specifics belong in the phone's port.

UTDeck's game logs are in `~/utdeck-probe/wine/games/` on the phone (one `.log` per run, named after the game and
the time). Read them for private data before you attach them.

## Decisions

The maintainer reviews contributions and explains every decision. Anyone can be wrong, including the maintainer:
if you disagree, say why, with sources, and the decision will be reconsidered. UTDeck is a volunteer project, so
answers can take a few days.
