// vulture_engine.h - Vulturez DSP: an analog-style EQ / preamp / filter, modelled on the original Chase Bliss Condor
// (2018): BASS shelf, GAIN, a switchable overdrive, a parametric MIDS peak with a sweepable FREQ, a switchable LPF and
// VOLUME, plus our own drive tone, stereo spread and BENT page.
//
// SPDX-License-Identifier: MIT
//
// Header-only and free of the plugin framework so tests/dsp_test.cpp can drive it directly. Knob values are the pedal's
// MIDI values (0..127 floats). All DSP is original.
//
// Signal path, per channel (the pedal is mono; the MPC hands us stereo, so both channels run the same circuit, the right
// one optionally with its ramp / bounce phase offset by SPREAD):
//
//   in -> BASS   low shelf (toggle: ~150 Hz +-6 dB / ~300 Hz +-10 dB / ~1 kHz +12 -20 dB), BEFORE the gain so a bass
//                boost adds break-up further on
//      -> GAIN   0 .. +20 dB
//      -> stage A (run at 2x the sample rate, only the NON-linear part: see below)
//            RAIL    the op-amp stage's soft ceiling ("power rail distortion", knee 1.4, ceiling 2.8 = about +9 dBFS)
//            DRIVE   asymmetric soft clip, mid-forward (pre hump at 900 Hz, 150 Hz high-pass, 5.5 kHz low-pass) and a
//                    gentle tilt (DRIVE TONE, ours); a smoothed blend, so the footswitch does not click
//      -> MIDS   parametric peak, FREQ 150 Hz .. ~1250 Hz (noon) .. ~4.1 kHz, +-18 dB, noon flat, Q by toggle 0.5 / 1.2 / 3.5
//      -> LPF    open (CW, out of the signal) .. 60 Hz (CCW); toggle: 1-pole / 2-pole Q 1.5 / 2-pole Q 5
//      -> RAIL 2 the same soft ceiling again (the cascade of gain, bass and mids runs the rails hot)
//      -> VOLUME unity at knob 56 (a little below noon), +12 dB at 127 -> soft ceiling at 1 (the plugin's safety)
//      -> BYPASS (10 ms fade; bypass is the input bit for bit)
//
// Stage A is computed as  y = x(delayed) + down( f(up(x)) - up(x) ): only what the clipper ADDS is oversampled, so
// below the knee, with the drive off, the stage is a pure delay (13 samples) and the neutral response is exactly
// flat, while the harmonics a hard-driven clip makes are filtered before they can fold back.
//
// All biquad coefficients are computed every 16 samples at most, and only when a knob moved. No per-sample
// transcendentals. BENT page: circuit bends (RAIL SAG, SLEW, CRACKLE, BLEED, DRIFT, BIAS, LPF CAP): each draws from its own
// random generator and every one of them is skipped while BEND is down (or its knob is at 0), so the stock output
// never changes (tests/dsp_test.cpp checks it bit for bit).

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace vul {

constexpr float kPi = 3.14159265358979f;
constexpr int kCtl = 16;                            // control-rate block (samples)
constexpr float kKnee = 1.4f, kRail = 2.8f;         // the op-amp stage's soft ceiling (amplitude, 1.0 = 0 dBFS)
constexpr int kHb = 27;                             // half-band taps (2x oversampling), centre tap at 13
constexpr int kHbC = 13;
constexpr int kHist = 32;                           // history ring (power of two)
constexpr float kVolUnity = 56.0f;                  // the VOLUME knob value of unity gain

enum BassTog { kBassSmall = 0, kBassMid = 1, kBassBig = 2 };
enum LpfTog { kLpf1Pole = 0, kLpf2Pole = 1, kLpfReso = 2 };

// ----------------------------------------------------------------------------------------------------------------
// Value maps (the manual gives few numbers; see docs/DESIGN.md "Ranges")
// ----------------------------------------------------------------------------------------------------------------
inline float clamp127(float v) { return std::clamp(v, 0.0f, 127.0f); }
inline float n127(float v) { return clamp127(v) / 127.0f; }
// -1 .. +1 around noon (64), flat at 64
inline float bipolar(float v)
{
    v = clamp127(v);
    return v <= 64.0f ? (v - 64.0f) / 64.0f : (v - 64.0f) / 63.0f;
}
// GAIN: 0 .. +20 dB (linear in dB)
inline float gainDb(float v) { return 20.0f * n127(v); }
// VOLUME: off at 0, unity at 56, +12 dB at 127
inline float volumeDb(float v)
{
    v = clamp127(v);
    if (v <= kVolUnity) return -60.0f * std::pow(1.0f - v / kVolUnity, 1.5f);
    return 12.0f * (v - kVolUnity) / (127.0f - kVolUnity);
}
inline float volumeGain(float v) { return v <= 0.0f ? 0.0f : std::pow(10.0f, volumeDb(v) / 20.0f); }
// FREQ: 150 Hz CCW, 1250 Hz at noon, 4.1 kHz CW, exponential on each side
inline float freqHz(float v)
{
    v = clamp127(v);
    if (v <= 64.0f) return 150.0f * std::pow(1250.0f / 150.0f, v / 64.0f);
    return 1250.0f * std::pow(4100.0f / 1250.0f, (v - 64.0f) / 63.0f);
}
// MIDS: +-18 dB, noon flat
inline float midsDb(float v) { return 18.0f * bipolar(v); }
inline float midsQ(int tog) { static const float q[3] = { 0.5f, 1.2f, 3.5f }; return q[std::clamp(tog, 0, 2)]; }
// BASS: the toggle picks corner, boost and cut
inline float bassCorner(int tog) { static const float f[3] = { 150.0f, 300.0f, 1000.0f }; return f[std::clamp(tog, 0, 2)]; }
inline float bassDb(float v, int tog)
{
    static const float up[3] = { 6.0f, 10.0f, 12.0f }, dn[3] = { 6.0f, 10.0f, 20.0f };
    const float b = bipolar(v);
    const int t = std::clamp(tog, 0, 2);
    return b >= 0.0f ? up[t] * b : dn[t] * b;
}
// LPF: 60 Hz at 0 .. 20 kHz at 127, exponential; from 125 up the filter leaves the signal altogether
inline float lpfHz(float v) { return 60.0f * std::pow(20000.0f / 60.0f, n127(v)); }
inline float lpfQ(int tog) { return tog == kLpfReso ? 5.0f : 1.5f; }
inline bool lpfOpen(float v) { return v >= 125.0f; }
// RAMP (GAIN's other job on the pedal): one ramp / bounce half-cycle from 20 s (0) down to 0.1 s (127), the family's way.
inline double rampSec(float v) { return 20.0 * std::pow(0.1 / 20.0, (double)n127(v)); }
// DRIVE TONE (ours): a tilt round 1.2 kHz, +-4 dB
inline float toneDb(float v) { return 4.0f * bipolar(v); }

// ----------------------------------------------------------------------------------------------------------------
// Small helpers
// ----------------------------------------------------------------------------------------------------------------
struct Rng
{
    uint32_t s = 0x9E3779B9u;
    explicit Rng(uint32_t seed = 0x9E3779B9u) : s(seed ? seed : 1u) {}
    float next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return (float)(s >> 8) * (1.0f / 8388608.0f) - 1.0f; }   // -1..1
    float uni() { return 0.5f * next() + 0.5f; }
};

// tanh-like saturation, rational: exact 0, slope 1 at 0, never above 1.
inline float satR(float x)
{
    x = std::clamp(x, -3.0f, 3.0f);
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}

// Linear up to `knee`, then rounds off towards `ceil` (never above it); smooth in value and slope.
inline float softCeil(float x, float knee, float ceil)
{
    const float a = std::fabs(x);
    if (a <= knee) return x;
    const float span = ceil - knee;
    const float y = knee + span * satR((a - knee) / span);
    return x < 0.0f ? -y : y;
}

// Linear below 0.8, then rounds off to a ceiling of 1 (the output's safety; transparent at normal levels).
inline float ceilClip(float x)
{
    const float a = std::fabs(x);
    if (a <= 0.8f) return x;
    const float y = 0.8f + 0.2f * satR((a - 0.8f) * 5.0f);
    return x < 0.0f ? -y : y;
}

struct BqC { float b0 = 1.0f, b1 = 0.0f, b2 = 0.0f, a1 = 0.0f, a2 = 0.0f; };
struct Bq
{
    float z1 = 0.0f, z2 = 0.0f;
    float run(float x, const BqC& c)
    {
        const float y = c.b0 * x + z1;
        z1 = c.b1 * x - c.a1 * y + z2;
        z2 = c.b2 * x - c.a2 * y;
        return y;
    }
    void reset() { z1 = z2 = 0.0f; }
};

// RBJ cookbook
inline BqC bqPeak(float f, float q, float db, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float A = std::pow(10.0f, db / 40.0f), w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q);
    const float a0 = 1.0f + al / A;
    BqC r; r.b0 = (1.0f + al * A) / a0; r.b1 = -2.0f * c / a0; r.b2 = (1.0f - al * A) / a0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al / A) / a0;
    return r;
}
inline BqC bqLowShelf(float f, float db, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float A = std::pow(10.0f, db / 40.0f), w = 2.0f * kPi * f / fs, c = std::cos(w), s = std::sin(w);
    const float S = 0.8f;
    const float al = s / 2.0f * std::sqrt((A + 1.0f / A) * (1.0f / S - 1.0f) + 2.0f), sa = 2.0f * std::sqrt(A) * al;
    const float a0 = (A + 1.0f) + (A - 1.0f) * c + sa;
    BqC r;
    r.b0 = A * ((A + 1.0f) - (A - 1.0f) * c + sa) / a0;
    r.b1 = 2.0f * A * ((A - 1.0f) - (A + 1.0f) * c) / a0;
    r.b2 = A * ((A + 1.0f) - (A - 1.0f) * c - sa) / a0;
    r.a1 = -2.0f * ((A - 1.0f) + (A + 1.0f) * c) / a0;
    r.a2 = ((A + 1.0f) + (A - 1.0f) * c - sa) / a0;
    return r;
}
inline BqC bqLowpass(float f, float q, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float w = 2.0f * kPi * f / fs, c = std::cos(w), al = std::sin(w) / (2.0f * q), a0 = 1.0f + al;
    BqC r; r.b0 = 0.5f * (1.0f - c) / a0; r.b1 = (1.0f - c) / a0; r.b2 = r.b0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al) / a0;
    return r;
}
// one pole (bilinear): the gentle "tone knob" low-pass
inline BqC bqOnePole(float f, float fs)
{
    f = std::clamp(f, 10.0f, 0.45f * fs);
    const float K = std::tan(kPi * f / fs);
    BqC r; r.b0 = K / (1.0f + K); r.b1 = r.b0; r.b2 = 0.0f; r.a1 = (K - 1.0f) / (1.0f + K); r.a2 = 0.0f;
    return r;
}

// Smooth random: smoothstep glides between random points at random intervals. -1..1
struct SmoothRnd
{
    float a = 0.0f, b = 0.0f, ph = 1.0f, inc = 0.0f;
    float step(Rng& r, float lenMin, float lenMax, float rate)
    {
        ph += inc;
        if (ph >= 1.0f)
        {
            ph = std::min(ph - 1.0f, 0.999f);
            a = b; b = r.next();
            inc = 1.0f / (std::max(0.001f, lenMin + (lenMax - lenMin) * r.uni()) * rate);
        }
        const float t = ph;
        return a + (b - a) * t * t * (3.0f - 2.0f * t);
    }
    void reset() { a = b = 0.0f; ph = 1.0f; inc = 0.0f; }
};

// Quadrature sine oscillator (no sin() per sample): the BLEED's tone.
struct QuadOsc
{
    float c = 1.0f, s = 0.0f, k1 = 1.0f, k2 = 0.0f;
    void setHz(float hz, float fs) { const float w = 2.0f * kPi * hz / fs; k1 = std::cos(w); k2 = std::sin(w); }
    float run()
    {
        const float nc = c * k1 - s * k2, ns = c * k2 + s * k1;
        const float g = 1.5f - 0.5f * (nc * nc + ns * ns);   // keep the amplitude at 1
        c = nc * g; s = ns * g;
        return s;
    }
};

// ----------------------------------------------------------------------------------------------------------------
// Settings for one block (host rate). Knobs are 0..127 pedal values, after ramping / expression. The five targets
// of ramping and expression (FREQ, VOLUME, BASS, MIDS, LPF) are per channel (SPREAD offsets the right one).
// ----------------------------------------------------------------------------------------------------------------
struct Settings
{
    float volume[2] = { kVolUnity, kVolUnity };
    float freq[2] = { 64, 64 }, bass[2] = { 64, 64 }, mids[2] = { 64, 64 }, lpf[2] = { 127, 127 };
    float gain = 0, driveTone = 64;
    int bassTog = kBassMid, midsTog = 1, lpfTog = kLpf1Pole;
    bool drive = false;                                     // the overdrive is in
    bool engage = true;
    // BENT page
    bool bend = false;
    float bRail = 0, bSlew = 0, bCrackle = 0, bBleed = 0, bDrift = 0, bBias = 0;
    int bCap = 0;                                           // 0 Stock, 1 Fat (cutoff / 5), 2 Tiny (cutoff x 4)
};

// ----------------------------------------------------------------------------------------------------------------
// Engine
// ----------------------------------------------------------------------------------------------------------------
class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 1000.0f ? fs : 48000.0f;
        fs2_ = 2.0f * fs_;
        designHalfband();
        knobA_ = 1.0f - std::exp(-(float)kCtl / (0.012f * fs_));
        smpA_ = 1.0f - std::exp(-1.0f / (0.008f * fs_));
        driveA_ = 1.0f - std::exp(-1.0f / (0.006f * fs_));
        engageCoef_ = 1.0f - std::exp(-1.0f / (0.010f * fs_));
        // stage A's fixed filters (at the doubled rate)
        hp150_ = 1.0f - std::exp(-2.0f * kPi * 150.0f / fs2_);
        lp55_ = 1.0f - std::exp(-2.0f * kPi * 5500.0f / fs2_);
        lp12_ = 1.0f - std::exp(-2.0f * kPi * 1200.0f / fs2_);
        dcA_ = 1.0f - std::exp(-2.0f * kPi * 25.0f / fs2_);
        humpC_ = bqPeak(900.0f, 0.8f, 8.0f, fs2_);
        dc1A_ = 1.0f - std::exp(-2.0f * kPi * 14.0f / fs_);
        envAtt_ = 1.0f - std::exp(-1.0f / (0.020f * fs_));
        envRel_ = 1.0f - std::exp(-1.0f / (0.250f * fs_));
        pulseA_ = 1.0f - std::exp(-2.0f * kPi * 1800.0f / fs_);
        reset();
    }

    void reset()
    {
        for (Ch& c : ch_) c.resetState();
        engageG_ = s_.engage ? 1.0f : 0.0f;
        for (int c = 0; c < 2; ++c)
        {
            kFreq_[c] = s_.freq[c]; kMids_[c] = s_.mids[c]; kBass_[c] = s_.bass[c]; kLpf_[c] = s_.lpf[c]; kVol_[c] = s_.volume[c];
            volG_[c] = volumeGain(kVol_[c]);
            ch_[c].key[0] = -1.0f;   // force the coefficients
        }
        gainG_ = std::pow(10.0f, gainDb(s_.gain) / 20.0f);
        driveMix_ = s_.drive ? 1.0f : 0.0f;
        lpfMix_ = lpfOpen(s_.lpf[0]) ? 0.0f : 1.0f;
        toneKey_ = -1.0f;
        brng_ = Rng(0xB0BB1E5u);
        for (int c = 0; c < 2; ++c) { driftRnd_[c].reset(); driftRnd_[c + 2].reset(); }
        crackLeft_ = 0; crackWait_ = 0; crackDepth_ = 0.0f; crackKnob_ = 0.0f;
        sagEnv_ = 0.0f;
        bleedOsc_ = QuadOsc{}; pulseCnt_ = 0; pulseLp_[0] = pulseLp_[1] = 0.0f;
    }

    void set(const Settings& s) { s_ = s; }

    // For tests
    int latencySamples() const { return kHbC; }
    float midsHzNow(int c) const { return midsHz_[c]; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        int i = 0;
        while (i < n)
        {
            const int m = std::min(kCtl, n - i);
            control();
            for (int k = 0; k < m; ++k, ++i)
            {
                const float xl = inL[i], xr = inR[i];
                gainG_ += (gainT_ - gainG_) * smpA_;
                driveMix_ += (driveT_ - driveMix_) * driveA_;
                lpfMix_ += (lpfT_ - lpfMix_) * driveA_;
                if (std::fabs(driveT_ - driveMix_) < 1e-6f) driveMix_ = driveT_;
                if (std::fabs(lpfT_ - lpfMix_) < 1e-6f) lpfMix_ = lpfT_;
                const float yl = channel(0, xl);
                const float yr = channel(1, xr);
                engageG_ += (engageT_ - engageG_) * engageCoef_;
                if (engageT_ == 0.0f && engageG_ < 1e-5f) engageG_ = 0.0f;   // bypass is the input, bit for bit
                if (engageT_ == 1.0f && engageG_ > 0.99999f) engageG_ = 1.0f;
                outL[i] = engageG_ == 0.0f ? xl : xl + engageG_ * (yl - xl);
                outR[i] = engageG_ == 0.0f ? xr : xr + engageG_ * (yr - xr);
            }
        }
    }

private:
    // ---- the half-band (2x oversampling for stage A's non-linear part) -------------------------------------------
    void designHalfband()
    {
        // Kaiser-windowed sinc, cut at a quarter of the doubled rate; every other tap (away from the centre) is 0
        const float beta = 6.5f;
        auto i0 = [](float x) { float s = 1.0f, t = 1.0f; for (int k = 1; k < 30; ++k) { t *= (x / (2.0f * k)) * (x / (2.0f * k)); s += t; } return s; };
        double sum = 0.0;
        for (int m = 0; m < kHb; ++m)
        {
            const float d = (float)(m - kHbC);
            float v;
            if (m == kHbC) v = 0.5f;
            else if ((std::abs(m - kHbC) & 1) == 0) v = 0.0f;
            else v = std::sin(kPi * d * 0.5f) / (kPi * d);
            const float r = d / (float)kHbC;
            v *= i0(beta * std::sqrt(std::max(0.0f, 1.0f - r * r))) / i0(beta);
            hb_[m] = v; sum += v;
        }
        for (int m = 0; m < kHb; ++m) hb_[m] = (float)(hb_[m] / sum);
        nUp0_ = nUp1_ = nDn_ = 0;
        for (int m = 0; m < kHb; ++m)
        {
            if (hb_[m] == 0.0f) continue;
            if ((m & 1) == 0) { up0m_[nUp0_] = m / 2; up0h_[nUp0_++] = 2.0f * hb_[m]; }
            else { up1m_[nUp1_] = (m - 1) / 2; up1h_[nUp1_++] = 2.0f * hb_[m]; }
            dnm_[nDn_] = m; dnh_[nDn_++] = hb_[m];
        }
    }

    struct Ch
    {
        Bq bass, mids, lpf;
        BqC cb, cm, cl;
        float key[8] = { -1.0f, 0, 0, 0, 0, 0, 0, 0 };         // what the coefficients were computed for
        float upH[kHist] = {}; float dnH[kHist] = {}; float dryH[kHist] = {};
        int upI = 0, dnI = 0, dryI = 0;
        // drive filters (doubled rate)
        float lpHp = 0.0f, lpPost = 0.0f, lpTone = 0.0f, dcD = 0.0f;
        Bq hump;
        float slewY = 0.0f;
        float dc1 = 0.0f;                                       // DC blocker after stage A (BIAS bend only)
        float noiseLp = 0.0f;
        void resetState()
        {
            bass.reset(); mids.reset(); lpf.reset(); hump.reset();
            std::memset(upH, 0, sizeof upH); std::memset(dnH, 0, sizeof dnH); std::memset(dryH, 0, sizeof dryH);
            upI = dnI = dryI = 0;
            lpHp = lpPost = lpTone = dcD = 0.0f; slewY = 0.0f; dc1 = 0.0f; noiseLp = 0.0f;
            key[0] = -1.0f;
        }
    };

    // ---- control rate: knob smoothing, bends, coefficients ---------------------------------------------------------
    void control()
    {
        const Settings& s = s_;
        const bool b = s.bend;
        engageT_ = s.engage ? 1.0f : 0.0f;
        gainT_ = std::pow(10.0f, gainDb(s.gain) / 20.0f);
        driveT_ = s.drive ? 1.0f : 0.0f;
        rail_ = b && s.bRail > 0.0f ? n127(s.bRail) : 0.0f;
        slew_ = b && s.bSlew > 0.0f ? n127(s.bSlew) : 0.0f;
        crack_ = b && s.bCrackle > 0.0f ? n127(s.bCrackle) : 0.0f;
        bleed_ = b && s.bBleed > 0.0f ? n127(s.bBleed) : 0.0f;
        drift_ = b && s.bDrift > 0.0f ? n127(s.bDrift) : 0.0f;
        bias_ = b && s.bBias > 0.0f ? n127(s.bBias) : 0.0f;
        const int cap = b ? s.bCap : 0;
        if (drift_ > 0.0f)
            for (int c = 0; c < 2; ++c)
            {
                driftNow_[c] = driftRnd_[c].step(brng_, 1.5f, 6.0f, fs_ / (float)kCtl);
                driftNow_[c + 2] = driftRnd_[c + 2].step(brng_, 2.0f, 8.0f, fs_ / (float)kCtl);
            }
        crackKnob_ = 0.0f;
        if (crack_ > 0.0f) crackleStep();
        // DRIVE TONE: the tilt around 1.2 kHz
        if (s.driveTone != toneKey_)
        {
            toneKey_ = s.driveTone;
            const float db = toneDb(s.driveTone);
            toneLo_ = std::pow(10.0f, -db / 20.0f);
            toneHi_ = std::pow(10.0f, db / 20.0f);
        }
        for (int c = 0; c < 2; ++c)
        {
            Ch& h = ch_[c];
            auto sm = [&](float& cur, float target) { cur += (target - cur) * knobA_; if (std::fabs(target - cur) < 1e-3f) cur = target; };
            sm(kFreq_[c], s.freq[c]); sm(kMids_[c], s.mids[c]); sm(kBass_[c], s.bass[c]); sm(kVol_[c], s.volume[c]);
            const float lpfIn = crack_ > 0.0f ? std::max(0.0f, s.lpf[c] - crackKnob_) : s.lpf[c];
            sm(kLpf_[c], lpfIn);
            volG_[c] = volumeGain(kVol_[c]);
            // mids: FREQ (+ the gyrator's drift) and its peak
            float mf = freqHz(kFreq_[c]);
            if (drift_ > 0.0f) mf *= std::exp2(0.9f * drift_ * driftNow_[c]);
            midsHz_[c] = mf;
            const float mdb = midsDb(kMids_[c]);
            float bf = bassCorner(s.bassTog);
            if (drift_ > 0.0f) bf *= std::exp2(0.35f * drift_ * driftNow_[c + 2]);
            const float bdb = bassDb(kBass_[c], s.bassTog);
            // lpf
            float lf = lpfHz(kLpf_[c]);
            if (cap == 1) lf *= 0.2f; else if (cap == 2) lf *= 4.0f;
            const bool open = lpfOpen(kLpf_[c]) && cap != 1;
            if (c == 0) lpfT_ = open ? 0.0f : 1.0f;
            const float keyNow[8] = { bdb, bf, mdb, mf, lf, (float)s.midsTog, (float)s.lpfTog, (float)s.bassTog };
            if (std::memcmp(keyNow, h.key, sizeof keyNow) != 0)
            {
                std::memcpy(h.key, keyNow, sizeof keyNow);
                h.cb = bqLowShelf(bf, bdb, fs_);
                h.cm = bqPeak(mf, midsQ(s.midsTog), mdb, fs_);
                h.cl = s.lpfTog == kLpf1Pole ? bqOnePole(lf, fs_) : bqLowpass(lf, lpfQ(s.lpfTog), fs_);
            }
        }
        // BLEED tone follows the FREQ knob (the brain's scan)
        if (bleed_ > 0.0f) bleedOsc_.setHz(std::clamp(midsHz_[0] * 2.5f, 300.0f, 9000.0f), fs_);
    }

    // BENT CRACKLE: the LPF pot goes dirty: now and then its cutoff drops for a few tens of milliseconds
    void crackleStep()
    {
        const float blocksPerSec = fs_ / (float)kCtl;
        if (crackLeft_ > 0)
        {
            --crackLeft_;
            crackKnob_ = crackDepth_;
            return;
        }
        if (crackWait_ > 0) { --crackWait_; return; }
        crackLeft_ = std::max(1, (int)((0.012f + 0.09f * brng_.uni()) * blocksPerSec));
        crackDepth_ = (20.0f + 100.0f * brng_.uni()) * crack_;
        crackWait_ = (int)((0.03f + (0.7f - 0.6f * crack_) * brng_.uni()) * blocksPerSec);
        crackTick_ = crack_;
    }

    // ---- stage A: the non-linear part at 2x ------------------------------------------------------------------------
    // one sample at the doubled rate: returns what the stage adds to its input (out - in)
    float stageA(Ch& h, float xo, float ceil, float knee)
    {
        float r = softCeil(xo + biasOff_, knee, ceil);
        float out = r;
        if (driveMix_ > 0.0f)
        {
            h.lpHp += (r - h.lpHp) * hp150_;
            float z = h.hump.run(r - h.lpHp, humpC_) * 6.0f;
            z = z >= 0.0f ? satR(z) : -0.88f * satR(-1.15f * z);
            h.lpPost += (z - h.lpPost) * lp55_;
            h.lpTone += (h.lpPost - h.lpTone) * lp12_;
            float d = toneLo_ * h.lpTone + toneHi_ * (h.lpPost - h.lpTone);
            h.dcD += (d - h.dcD) * dcA_;
            d = (d - h.dcD) * 0.30f;
            out = r + driveMix_ * (d - r);
        }
        if (slew_ > 0.0f)
        {
            const float lim = 0.4f * std::pow(0.05f, slew_);
            h.slewY += std::clamp(out - h.slewY, -lim, lim);
            out = h.slewY;
        }
        return out - xo;
    }

    // ---- one channel, one sample -----------------------------------------------------------------------------------
    float channel(int c, float x)
    {
        Ch& h = ch_[c];
        float u = h.bass.run(x, h.cb) * gainG_;
        // oversampling: up (two samples), non-linear residual, down
        h.upI = (h.upI + 1) & (kHist - 1);
        h.upH[h.upI] = u;
        h.dryI = (h.dryI + 1) & (kHist - 1);
        h.dryH[h.dryI] = u;
        // the stage's ceiling: sags with the signal under the RAIL bend
        float ceil = kRail, knee = kKnee;
        if (rail_ > 0.0f)
        {
            const float a = std::fabs(u);
            sagEnv_ += (std::min(a, 4.0f) - sagEnv_) * (a > sagEnv_ ? envAtt_ : envRel_);
            const float f = 1.0f - 0.55f * rail_ * std::min(1.0f, sagEnv_ * 0.7f);
            ceil *= f; knee *= f;
        }
        biasOff_ = bias_ > 0.0f ? 0.6f * bias_ : 0.0f;
        float v0 = 0.0f, v1 = 0.0f;
        {
            float y0 = 0.0f;
            for (int k = 0; k < nUp0_; ++k) y0 += up0h_[k] * h.upH[(h.upI - up0m_[k]) & (kHist - 1)];
            v0 = stageA(h, y0, ceil, knee);
            h.dnI = (h.dnI + 1) & (kHist - 1);
            h.dnH[h.dnI] = v0;
        }
        float resid = 0.0f;
        for (int k = 0; k < nDn_; ++k) resid += dnh_[k] * h.dnH[(h.dnI - dnm_[k]) & (kHist - 1)];
        {
            float y1 = 0.0f;
            for (int k = 0; k < nUp1_; ++k) y1 += up1h_[k] * h.upH[(h.upI - up1m_[k]) & (kHist - 1)];
            v1 = stageA(h, y1, ceil, knee);
            h.dnI = (h.dnI + 1) & (kHist - 1);
            h.dnH[h.dnI] = v1;
        }
        float a = h.dryH[(h.dryI - kHbC) & (kHist - 1)] + resid;
        if (bias_ > 0.0f) { h.dc1 += (a - h.dc1) * dc1A_; a -= h.dc1; }
        // MIDS, LPF
        a = h.mids.run(a, h.cm);
        if (lpfMix_ > 0.0f || lpfT_ > 0.0f)
        {
            const float lp = h.lpf.run(a, h.cl);
            a += lpfMix_ * (lp - a);
        }
        else h.lpf.reset();
        a = softCeil(a, kKnee, kRail);
        float y = a * volG_[c];
        if (crack_ > 0.0f && crackLeft_ > 0)                                       // CRACKLE: wiper noise while it drops
        {
            h.noiseLp += (brng_.next() - h.noiseLp) * 0.6f;
            y += 0.05f * crackTick_ * h.noiseLp;
        }
        if (bleed_ > 0.0f)                                                         // BLEED: the brain's scan into the audio
        {
            if (c == 0)
            {
                if (--pulseCnt_ <= 0) { pulseCnt_ = std::max(1, (int)(fs_ / 187.5f)); pulseLp_[0] = 1.0f; }
                pulseLp_[0] -= pulseLp_[0] * (1.0f - pulseA_) * 0.5f;
                bleedOutL_ = bleed_ * (0.05f * pulseLp_[0] + 0.012f * bleedOsc_.run());
            }
            y += bleedOutL_;
        }
        return ceilClip(y);
    }

    float fs_ = 48000.0f, fs2_ = 96000.0f;
    Settings s_;
    Ch ch_[2];
    // half-band
    float hb_[kHb] = {};
    int up0m_[kHb] = {}, up1m_[kHb] = {}, dnm_[kHb] = {};
    float up0h_[kHb] = {}, up1h_[kHb] = {}, dnh_[kHb] = {};
    int nUp0_ = 0, nUp1_ = 0, nDn_ = 0;
    // smoothing and levels
    float knobA_ = 0.05f, smpA_ = 0.002f, driveA_ = 0.003f, engageCoef_ = 0.002f;
    float kFreq_[2] = { 64, 64 }, kMids_[2] = { 64, 64 }, kBass_[2] = { 64, 64 }, kLpf_[2] = { 127, 127 }, kVol_[2] = { 56, 56 };
    float volG_[2] = { 1.0f, 1.0f }, midsHz_[2] = { 1250.0f, 1250.0f };
    float gainG_ = 1.0f, gainT_ = 1.0f, driveMix_ = 0.0f, driveT_ = 0.0f, lpfMix_ = 0.0f, lpfT_ = 0.0f;
    float engageG_ = 1.0f, engageT_ = 1.0f;
    // stage A constants
    float hp150_ = 0.01f, lp55_ = 0.3f, lp12_ = 0.07f, dcA_ = 0.0016f, dc1A_ = 0.002f, toneLo_ = 1.0f, toneHi_ = 1.0f, toneKey_ = -1.0f;
    BqC humpC_;
    // BENT
    Rng brng_{ 0xB0BB1E5u };
    SmoothRnd driftRnd_[4];
    float driftNow_[4] = { 0, 0, 0, 0 };
    float rail_ = 0.0f, slew_ = 0.0f, crack_ = 0.0f, bleed_ = 0.0f, drift_ = 0.0f, bias_ = 0.0f, biasOff_ = 0.0f;
    float envAtt_ = 0.002f, envRel_ = 0.0001f, sagEnv_ = 0.0f;
    int crackLeft_ = 0, crackWait_ = 0;
    float crackDepth_ = 0.0f, crackKnob_ = 0.0f, crackTick_ = 0.0f;
    QuadOsc bleedOsc_;
    int pulseCnt_ = 0;
    float pulseLp_[2] = { 0, 0 }, pulseA_ = 0.2f, bleedOutL_ = 0.0f;
};

// ----------------------------------------------------------------------------------------------------------------
// Ramping (BOUNCE) and expression: moves the knobs whose left-bank dip switches are on, in the direction their
// right-bank dip says, over the range SWEEP picks.
// ----------------------------------------------------------------------------------------------------------------
class Ramper
{
public:
    void trigger() { rampPos_ = 0.0; phase_ = 0.0; }     // the pedal was engaged: ramp again from the start
    void reset() { phase_ = 0.0; rampPos_ = 0.0; }

    // Advances by dt seconds and returns the modulation position 0..1. Bounce: back and forth (a second, slow LFO);
    // otherwise one ramp from 0 to 1 that then holds. halfOverride > 0: that many seconds per half cycle (the MPC's
    // tempo); lockPhase >= 0: the bounce cycle's phase 0..1 comes from the song position.
    float advance(double dt, float rampKnob, bool bounce, bool running, double halfOverride = 0.0, double lockPhase = -1.0)
    {
        const double half = halfOverride > 0.0 ? halfOverride : rampSec(rampKnob);
        if (!bounce)
        {
            if (running && rampPos_ < 1.0) rampPos_ = std::min(1.0, rampPos_ + dt / half);
            return (float)rampPos_;
        }
        if (lockPhase >= 0.0) phase_ = lockPhase - std::floor(lockPhase);
        else if (running)
        {
            phase_ += dt / (2.0 * half);
            phase_ -= std::floor(phase_);
        }
        return tri((float)phase_);
    }

    // The same position for the right channel: the bounce phase later by off (0 .. 0.5 of a cycle); a ramp starts later.
    float offset(float off, bool bounce) const
    {
        if (bounce) { double p = phase_ - (double)off; p -= std::floor(p); return tri((float)p); }
        return (float)std::max(0.0, rampPos_ - 2.0 * (double)off * 0.5);
    }

    // Where a knob sits for position w. SWEEP T: the range is knob..127, SWEEP B: 0..knob. RISE moves clockwise
    // through it as w goes 0 -> 1, FALL counter-clockwise. The knob is where the ramp starts or stops.
    static float apply(float knob, float w, bool sweepTop, bool rise)
    {
        const float lo = sweepTop ? knob : 0.0f, hi = sweepTop ? 127.0f : knob;
        return rise ? lo + (hi - lo) * w : hi - (hi - lo) * w;
    }

private:
    static float tri(float ph) { return ph < 0.5f ? 2.0f * ph : 2.0f - 2.0f * ph; }
    double phase_ = 0.0, rampPos_ = 0.0;
};

}  // namespace vul
