# GreasyCratez Platinumz 0.1.2

![Platinumz](docs/screenshots/platinumz.png)

Standalone instrument • own skin • standard MIDI

A ROM workstation for Akai MPC standalones, modelled on the silver rompler workstations of the late 1990s: a sample ROM,
filters, combinations, two arpeggiators and effects. The sounds, programs, patterns and panel are our own. Nobody has
compared it with any original.

## Status (honest)

0.1.1, tested on an MPC Key 61 (MPC OS 3.11.0.12). Not tried on other MPC models.

Levels, tuning, loops, aliasing, filters and timing were measured on a PC.

## What is in it

- 121 sounds of our own (44 MB): pianos, electric pianos, clavs, organs, mallets, bells, guitars, basses, strings,
  brass, winds, choirs, pads, synth waves, hits and 6 drum kits.
- 128 programs in 12 categories. Tap a category key or turn PROGRAM.
- 2 oscillators with velocity switch, 24 dB or LP + HP filter, envelopes, 2 LFOs.
- 4-part combinations (split, layer, velocity window), 2 arpeggiators with 32 patterns, 2 inserts, mod/delay, reverb, EQ.
- 32 voices. A two-oscillator note uses two of them.
- Drum kits play on notes 36 to 51 (the MPC's 16 pads).

## Not in it

Sequencer, sampling, user samples or ROMs, combinations of 8, more than 2 inserts, drum kit editor, your own arpeggio
patterns. The ribbon control does not spring back.

## Install

Needs MPC OS 3.10.1 or later. On the MPC: Preferences → Enhancements (Beta) → Enable Enhancements and External Plugin
Support. Copy the folder `GreasyCratez - VST - Platinumz` into `VST2 Plugins` on a drive (about 58 MB). It does not run
on the MPC Sample.

## CPU

On the PC, 32 voices with all effects took about 2 % of one core. Not measured on an MPC. Memory: about 44 MB for the
sounds (shared by all instances) and about 6 MB of effect buffers per instance.

## Build

`python tools/build_all.py`. Every sound is a render of one of our own instruments or is computed by
`tools/make_content.py`; `Content/CREDITS.txt` lists them.

## Licence

MIT (see LICENSE). Fonts: SIL OFL.

## Changes

- 0.1.2: factory preset volumes evened out, so this plugin matches the other GreasyCratez instruments. Saved projects keep their volume. Tested on the MPC Key 61 (MPC OS 3.11.0.12).
- 0.1.1: first public release.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf) ·
[Reddit u/GreasyCratez](https://www.reddit.com/user/GreasyCratez/),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).
