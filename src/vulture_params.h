// vulture_params.h - Vulturez parameter list and its map onto the analog EQ / pre / filter pedal's MIDI CCs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// Every knob parameter holds the pedal's own value range (0..127). Three-way toggles count 0 / 1 / 2 here, the pedal's
// MIDI chart counts them 1 / 2 / 3 (docs/CC-MAP.md). The CC numbers are the pedal's own chart, except RAMP (20),
// which the chart does not have (ours; the family's number for the ramp time).

#pragma once

namespace vup {

enum P
{
    // --- param 0: VOLUME (the host nudges parameter 0 on every load: an output level is harmless) -------------------
    kVolume,
    // --- the pedal face, row by row as the MIDI chart lists them ---------------------------------------------------
    kGain, kFreq,                              // row 1: GAIN (RAMP), FREQ   (VOLUME is parameter 0)
    kBass, kMids, kLpf,                        // row 2: BASS, MIDS, LPF
    kBassTog, kMidsTog, kLpfTog,               // row 3: the three toggles under them
    kDrive, kPreset, kEngage,                  // bottom: left footswitch DRIVE / HOLD, the preset toggle, BYPASS
    // --- the pedal's hidden layer and what we added -------------------------------------------------------------------
    kRamp,                                     // GAIN's other job: ramp / bounce time (ours as its own knob; CC 20 ours)
    kClockDiv, kMidiClock,                     // ramp / bounce locked to the MPC's tempo (ours)
    kExpression, kExpActive,                   // the virtual expression pedal (CC 100); plugged in or not
    kDriveTone,                                // the drive's voicing, a gentle tilt (ours)
    kSpread,                                   // the right channel's ramp / bounce phase offset (ours)
    // --- dip switches: left bank (on / off + bounce, buffer, motobyp), right bank (rise / fall + drive, reset, sweep)
    kDipFreq, kDipVolume, kDipBass, kDipMids, kDipLpf, kDipBounce, kDipBuffer, kDipMoToByp,
    kDirFreq, kDirVolume, kDirBass, kDirMids, kDirLpf, kDipDrive, kDipReset, kDipSweep,
    // --- MIDI / misc --------------------------------------------------------------------------------------------
    kMidiCh, kSaveL, kSaveR,
    // --- BENT page: circuit bends, all inert while Bend is down -----------------------------------------------------
    kBRail, kBSlew, kBCrackle, kBBleed, kBDrift, kBBias, kBCap, kBend,
    kNumParams
};

// CC number per parameter (-1 = plugin only, no pedal CC).
constexpr int kCC[kNumParams] = {
    16,                 // Volume
    14, 15,             // Gain, Freq
    17, 18, 19,         // Bass, Mids, Lpf
    21, 22, 23,         // toggles (pedal values 1 / 2 / 3)
    103, -1, 102,       // Drive (CC 103 sets pedal + drive together), Preset (program change), Engage
    20,                 // Ramp (ours)
    -1, -1,
    100, -1,
    -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

}  // namespace vup
