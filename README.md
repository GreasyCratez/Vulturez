# Vulturez

![Vulturez](docs/screenshots/vulturez.png)

Analog-style EQ / preamp / filter effect for Akai MPC standalones, modelled on the Chase Bliss Condor. GreasyCratez, version 0.2.0, uid `Vltz`.

**Status:** 0.2.0 (2026-12-22): 3D face, skin only; tested on the MPC Key 61 (MPC OS 3.11.0.12), 2026-12-22. 0.1.3 (2026-12-20): BENT page only: the Greasy.wtf mark replaces the old crate logo. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-20: the content is the same as 0.1.2 (skin art on the BENT page only), which was tested on the Key 61 on 2026-12-12. Earlier, 0.1.2 (2026-12-12): picking a preset now moves the on-screen knobs. Earlier, 0.1.1 (2026-12-10). Tested on the MPC Key 61 (MPC OS 3.10.1.12), 2026-12-10. `python tools/build_all.py` is clean (validator 0 errors / 0 warnings, host_sim PASS, DSP tests pass) and the Knob FX check has 0 errors. This version is a skin change: the status LEDs glow when on and stay dark when off (`tools/led_glow.py`).

## What it does

Signal flow, in order: BASS low shelf, GAIN (0 to +20 dB) into the power rails, the optional DRIVE stage, MIDS peak (sweepable FREQ, three widths), LPF (three characters), the second rail, VOLUME. With every knob neutral the effect is exactly flat (13 samples of latency from the 2x oversampling in the drive stage, no level change).

| Control | What it does |
|---|---|
| GAIN | 0 to +20 dB, breaks up against the rails at the top |
| FREQ | centre of the MIDS peak, 150 Hz to 4.1 kHz (1.25 kHz at noon) |
| VOLUME | off at 0, unity at 56, +12 dB at 127 |
| BASS | low shelf, boost and cut; the toggle picks Small, Moderate or Big range |
| MIDS | peak, +/-18 dB; the toggle picks Wide, Focused or Narrow |
| LPF | low-pass, 60 Hz to 20 kHz (fully open at the top); the toggle picks 1-Pole, 2-Pole or Resonant |
| DRIVE | the drive stage on or off (a latching HOLD when the DRIVE dip is H) |
| PRESET | the pedal's three-way preset toggle: Left slot, Live, Right slot |
| BYPASS | engage |

Hidden options (right half of the first screen): RAMP time (20 s to 0.1 s), CLOCK DIV, MPC SYNC, EXPRESSION, DRIVE TONE (a +/-4 dB tilt on the drive stage), EXP PEDAL on/off, SPREAD (offsets the right channel's ramp phase), SAVE LEFT / SAVE RIGHT.
The 16 dip switches (ramp targets, direction, BOUNCE, BUFFER, MOTOBYP, DRIVE, RESET, SWEEP) are on the DIPS page, the MIDI channel and the CC chart on the MIDI page, eight circuit bends on the BENT page.

## Pages and Q-Links

Q-Links are in columns of four, read top to bottom.

| Page | Column 1 | Column 2 | Column 3 | Column 4 |
|---|---|---|---|---|
| PEDAL | Gain, Bass, Bass Tog | Freq, Mids, Mids Tog | Volume, LPF, LPF Tog | Drive, Preset, Engage |
| HIDDEN | Ramp, Clock Div, MIDI Clock | Expression, Drive Tone, Exp Active | Spread | |
| DIPS | Ramp Freq..Ramp Mids (first 4 of the left bank) | Ramp LPF..MoToByp | Dir Freq..Dir Mids | Dir LPF..Drive Mode etc. (right bank) |
| MIDI | Expression, Clock Div, MIDI Ch | | | |
| BENT | Rail, Slew, Crackle, Bleed | Drift, Bias, LPF Cap, Bend | | |

## Programs

23 programs: Init, Mid Scoop, Honk Bump, Telephone, Small Radio, Resonant Squelch, Swirl Vibe, Lilting Tremolo, Held Filter Fall, Bass Thump, Dark Jazz, Edge Of Breakup, Stacked Push, Vocal Formant, Expression Wah, Sync Wobble (Sync), and seven Bent programs (Sagging Rails, Slew Fuzz, Dirty Pot, Brain Leak, Drunk Gyrator, Off Centre, Fat Cap).
Level-matched against bypass with `level_check`: Init is -1.4 / -0.3 dB, every program within -4.2 .. +1.6 dB, no peak above 0.89. No program is exempted.

## MPC Sample (Knob FX)

Runs on the MPC Sample as a Knob FX (firmware 1.4.0 or later; MIDI Config, Dev Enhancements (Beta), Custom Plug-In Support; installed through the microSD card, see the SDK's `docs/knob-fx.md`).

| | Knob 1 | Knob 2 | Knob 3 |
|---|---|---|---|
| Knobs | Freq | Mids | LPF |
| Shift | Gain | Bass | Drive |

Init plays as a mid push (FREQ about 800 Hz, MIDS +7 dB) on the six knobs alone, with the LPF fully open and everything else neutral.

## CPU and memory

About 1.1 % of one core on a desktop CPU with the drive stage and four bends running (0.4 % average for the host_sim test); the MPC's ARM cores are slower, so expect several times that; it is not measured on an MPC. Memory is a few KB per instance (two channels of small filter state, no delay lines or sample buffers; estimated from the code, not measured).

## What is not implemented, or is our reading

See `docs/DESIGN.md` for every value we guessed. In short: BASS ranges, the Q values, the LPF map, the rail level, the drive voicing, and the split of RAMP into its own knob are our readings of the manual. BUFFER and MOTOBYP exist as dips but change nothing (no buffered bypass, and the touch screen latches). Everything on the hidden page that the pedal does not have (DRIVE TONE, SPREAD, MPC SYNC, CLOCK DIV, the RAMP knob) is ours. The original Condor is modelled, not the HiFi variant. Plugins cannot send MIDI, so the pedal's MIDI out has no equivalent.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Montserrat and Sedgwick Ave (OFL) are used
for the skin art (licences in tools/fonts).

## Changes

- **0.2.0** (2026-12-22): 3D face. The pedal and its hidden panel are two real boxes on the wooden desk: ivory enamel, black knobs with a chrome ring, the vulture with every feather drawn, sunk EQ BREAKDOWN and BOUNCE PHASE screens (the left channel's trace is visible now), larger print and value windows. Same controls, order, pages and Q-Links; sound and parameters unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
- 0.1.3 (2026-12-20): BENT page: the Greasy.wtf mark replaces the old crate logo. Sound, parameters, Q-Links unchanged.
- 0.1.2 (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
- 0.1.1 (2026-12-10): first public release (status LEDs glow when on).
