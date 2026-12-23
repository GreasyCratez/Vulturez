# Vulturez design notes

Modelled on the Chase Bliss Condor (the original, not the HiFi edition). GC-60, uid `Vltz`, 46 parameters.

## Our readings (everything not taken straight from the manual)

- **BASS** corners and limits: 150 / 300 / 1000 Hz for Small / Moderate / Big; boost +6 / +10 / +12 dB, cut -6 / -10 / -20 dB.
- **MIDS** Q: Wide / Focused / Narrow measure 1.55 / 0.70 / 0.28 octaves at -3 dB. Range +/-18 dB.
- **FREQ** 150 Hz at 0, 1250 Hz at 64, 4100 Hz at 127 (exponential on each side of noon).
- **LPF** 60 Hz to 20 kHz; 1-pole (6 dB/oct), 2-pole Q 1.5, 2-pole Q 5; from knob 125 up the filter is crossfaded out so it is exactly flat.
- **Rails**: a soft ceiling (knee 1.4, rail 2.8) after the bass stage and before VOLUME; GAIN up to +20 dB reaches it. The drive stage and the ceiling run at 2x oversampling as a residual (`y = delayed x + down(f(up x) - up x)`), so below the knee the path is a pure 13-sample delay.
- **Drive voicing** and the **DRIVE TONE** tilt (+/-4 dB) are guessed; the manual gives no numbers.
- **RAMP** is its own knob (20 s to 0.1 s). On the pedal the ramp time is set by tapping; no tap tempo here, and the MPC has no tap.
- **SPREAD** offsets the right channel's ramp phase (0 to a half cycle). Not on the pedal.
- **MPC sync**: with MPC SYNC on, RAMP follows the song tempo (CLOCK DIV 4 bars to 16th), phase locked from the host's beat position. Not on the pedal.
- **Dip banks** are mirrored onto two banks of eight as printed on the back: ON/OFF (Freq, Volume, Lows, Mids, LPF, Bounce, Buffer, MoToByp) and RISE/FALL (the five directions, Drive, Reset, Sweep). The images follow the back-edge diagram: up is H for Drive and Reset, and T for Sweep.
- **BUFFER** and **MOTOBYP** change nothing here.
- **DRIVE / HOLD**: with the Drive dip D the key switches the drive stage. With H it is a latching HOLD: the ramp runs only while it is held. The Reset dip H keeps the hold; R restarts the ramp on press and resets on release.
- Toggles are 0 / 1 / 2 in the plugin and 1 / 2 / 3 on the pedal and in the CC chart.
- Parameter 0 is VOLUME (the host nudges parameter 0 on load).

## Face: real and ours

| Real | Ours |
|---|---|
| White satin die-cast box | warm white box, slightly muted |
| Six black knobs with a white bar | same, black skirt, chrome ring, white bar |
| Grey print, outline box round FREQ / MIDS | same |
| Bracket lines BASS and LPF to their toggles | same |
| Three chrome hex toggles with range icons | same icons |
| Spread-wing black bird with the wordmark | black spread-wing vulture, bare neck, record crate in place of the tail; VULTUREZ in drawn flared capitals |
| Red dip banks over the top edge | same |
| Jacks MIDI / OUT, EXP/CV / IN on the sides | same |
| Two round footswitches, three LEDs, preset toggle | same |
| Their maker's mark between the footswitches | GreasyCratez crate on a line |

Could not match: the exact bird silhouette and the fine texture of the white powder coat; the wordmark is our own drawn serif, not the original lettering; the real toggle ring is more knurled.

## Q-Link layout

PEDAL: Gain / Bass / Bass Tog; Freq / Mids / Mids Tog; Volume / LPF / LPF Tog; Drive / Preset / Engage. HIDDEN: Ramp / Clock Div / MIDI Clock; Expression / Drive Tone / Exp Active; Spread. BENT: Rail, Slew, Crackle, Bleed; Drift, Bias, LPF Cap, Bend. Columns throughout.

## Measured numbers (tests/dsp_test.cpp, tools/build_all.py)

Neutral response flat to 0.00 dB from 40 Hz to 15 kHz, 13 samples latency. GAIN +20.00 dB at 127, VOLUME +12.00 dB at 127. FREQ peaks 149 Hz / 1250 Hz / 4078 Hz. MIDS +/-18.00 dB at the centre. Alias bin under a loud 7.3 kHz drive: -55.4 dB. Largest step when switching drive: 0.014. Init is -0.14 dB against bypass on warm noise. CPU 1.13 % of one core (desktop, drive and four bends).

## BENT (rev GC-60, petrol mask, vulture feather)

| Param | Bend | Effect |
|---|---|---|
| Rail | trimpot in the supply line | rails sag, the ceiling drops with the signal |
| Slew | ceramic cap across the op-amp feedback | slew limiter, loud highs become ramps |
| Crackle | worn LPF pot | cutoff drops out now and then, with wiper noise |
| Bleed | lead from the MCU clock to the output | 187.5 Hz scan pulse plus a tone following FREQ |
| Drift | hot glue on the gyrator trimmer | mids centre and bass corner wander |
| Bias | trimpot on the bias network | DC offset into the clip, one side clips first |
| LPF Cap | three caps taped above the switch | Stock / Fat (cutoff x0.2) / Tiny (x4) |
| Bend | toggle | all of it in; off is bit-identical to the stock pedal |

## Not done / doubtful

Not heard on hardware, CPU not measured on an MPC, no hardware Knob FX check. The face_compare loop ran four rounds.

## 3D face 0.2.0 (2026-12-22)

PEDAL and HIDDEN are one baked Blender picture (`tools/chassis/`), made by `tools/face3d.py` with the family kit
`tools/stomp3d/`. Positions are the old page's, nudged by up to about 16 px so nothing hides behind a knob; print is 17.5 px
or more. The bird is `tools/vulture.py`: the hand-corrected outline kept, with room above
it (its highest finger feathers were cut off before) and every feather drawn inside it. (RAMP) stands beside GAIN, on one line. The kit's LEDs glow by themselves, so `led_glow.py` is no longer
run by `build_all.py`. To change the face: edit `face3d.py`, then `python tools/stomp3d/bake.py --check`, `bake.py`, `check.py`,
`build_all.py`.
