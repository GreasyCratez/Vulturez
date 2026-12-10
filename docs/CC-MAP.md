# Vulturez MIDI CC map

Default MIDI channel is 2 (the MIDI CH knob). Knob CCs are 0..127.

| CC | Function |
|---|---|
| 14 | GAIN |
| 15 | FREQ |
| 16 | VOLUME |
| 17 | BASS |
| 18 | MIDS |
| 19 | LPF |
| 20 | RAMP time (ours, not on the pedal) |
| 21 | BASS toggle, 1 to 3 |
| 22 | MIDS toggle, 1 to 3 |
| 23 | LPF toggle, 1 to 3 |
| 100 | EXPRESSION |
| 102 | BYPASS |
| 103 | BYPASS + DRIVE (127 / 85 / 45 / 0) |

Off-by-ones: the toggles are 1, 2, 3 on the wire and 0, 1, 2 in the plugin's parameters. EXPRESSION is CC 100 on the plugin side too. Effects get no MIDI on the MPC itself; these CCs are the pedal's chart, kept for the desktop builds and for hosts that route them.
Ours, not on the pedal: CC 20 (RAMP). Everything else on the hidden page has no CC.
