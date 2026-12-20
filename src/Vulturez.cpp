// Vulturez.cpp - Vulturez: an analog-style EQ / preamp / filter for standalone MPCs, modelled on the original Chase Bliss
// Condor (2018), with every face knob on the pedal's own 0..127 values, plus our own ramp-time knob, drive tone, stereo
// spread and MPC tempo sync.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/vulture_engine.h, the parameter list and CC map in src/vulture_params.h (both shared with the
// tests). This file feeds the engine and runs what the pedal's microcontroller does: ramping / bounce on the knobs
// whose left-bank dips are on, expression, the DRIVE / HOLD footswitch (with the DRIVE and RESET dips), MPC tempo sync,
// and the two preset slots of the preset toggle.
//
// Threads: built the MoodRing 0.1.3 / Wobblez / Ghostz way. Vulturez never calls the host (the one exception: after a preset pick, see gc_preset_report.h), never writes its own
// parameters and starts no threads:
//   * LEDs are drawn by the skin straight from the footswitch and preset parameters.
//   * SAVE L/R act on any change of their parameter (each touch flips it), so nothing has to reset them.
//   * The preset toggle works like the pedal's: recalling a slot changes the sound, not the knobs. Each stored value
//     plays until its control is moved, then the control takes over (updatePresetHold, audio thread only).
//   * prepare()/reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag
//     and the engine is reset at the start of the next block, on the audio thread.
//
// MIDI: the MPC gives effects no MIDI and drops plugin MIDI output (SDK host contract), so there is no MIDI code. The
// knob values are the pedal's 0..127 positions; docs/CC-MAP.md shows the pedal's CC chart.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "vulture_engine.h"
#include "vulture_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>   // std::this_thread::yield only: Vulturez starts no threads
#include <vector>

using namespace vup;

namespace {
// CLOCK DIV: beats per full ramp / bounce cycle (from four bars down to a 16th)
const double kDivBeats[9] = { 16.0, 8.0, 4.0, 2.0, 1.0, 2.0 / 3.0, 0.5, 1.0 / 3.0, 0.25 };
}

class Vulturez : public mpc::Plugin
{
public:
    Vulturez() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, float def) { addParam(floatParam(id, name, 0.0f, 127.0f, def, "", 0)); };
        auto tri = [&](const char* id, const char* name, std::vector<std::string> c, int def) { addParam(choiceParam(id, name, std::move(c), def)); };
        // param 0: VOLUME (the pedal's output knob; the host nudges parameter 0 on every load: a level knob is harmless)
        knob("volume", "Volume", 51);       // unity at 56 (a little below noon), +12 dB at 127 (CC 16); Init is level-matched
        // pedal face, row by row as the MIDI chart lists them
        knob("gain", "Gain", 0);            // 0 .. +20 dB before the drive (CC 14); also RAMP on the pedal
        knob("freq", "Freq", 51);           // the mids' centre: 150 Hz .. 1250 Hz at noon .. 4.1 kHz (CC 15)
        knob("bass", "Bass", 52);           // low shelf, boost / cut by the toggle (CC 17)
        knob("mids", "Mids", 88);           // parametric peak, +-18 dB, noon flat (CC 18)
        knob("lpf", "LPF", 96);             // low-pass cutoff, open at 125+ (CC 19)
        tri("bass_tog", "Bass Tog", { "Small", "Moderate", "Big" }, 1);        // CC 21 (pedal 1 / 2 / 3)
        tri("mids_tog", "Mids Tog", { "Wide", "Focused", "Narrow" }, 1);       // CC 22
        tri("lpf_tog", "LPF Tog", { "1-Pole", "2-Pole", "Resonant" }, 0);      // CC 23
        addParam(boolParam("drive", "Drive", false));                          // the left footswitch (DRIVE / HOLD), CC 103
        tri("preset", "Preset", { "Left", "Live", "Right" }, 1);
        addParam(boolParam("engage", "Engage", true));                         // BYPASS footswitch (CC 102)
        // the pedal's hidden layer and what we added
        knob("ramp", "Ramp", 64);           // ramp / bounce time: 20 s .. 0.1 s (GAIN's other job on the pedal; CC 20 is ours)
        tri("clockdiv", "Clock Div", { "4 Bars", "2 Bars", "1 Bar", "Half", "Quarter", "Q Trip", "Eighth", "8th Trip", "16th" }, 2);
        tri("midiclock", "MIDI Clock", { "Ignore", "Follow" }, 0);             // ramp / bounce locked to the MPC's tempo
        knob("expr", "Expression", 0);      // the virtual expression pedal (CC 100)
        addParam(boolParam("expactive", "Exp Active", false));                 // an expression pedal is plugged in
        knob("tone", "Drive Tone", 64);     // the drive's tilt, +-4 dB round 1.2 kHz (ours)
        knob("spread", "Spread", 0);        // the right channel's ramp / bounce phase, up to half a cycle behind (ours)
        // dip switches: left bank (on / off + bounce, buffer, motobyp), right bank (rise / fall + drive, reset, sweep)
        addParam(boolParam("dip_freq", "Ramp Freq", false));
        addParam(boolParam("dip_volume", "Ramp Volume", false));
        addParam(boolParam("dip_bass", "Ramp Bass", false));
        addParam(boolParam("dip_mids", "Ramp Mids", false));
        addParam(boolParam("dip_lpf", "Ramp LPF", false));
        addParam(boolParam("dip_bounce", "Bounce", false));
        addParam(boolParam("dip_buffer", "Buffer", false));            // saved, does nothing: bypass is exact
        addParam(boolParam("dip_motobyp", "MoToByp", false));          // saved, does nothing: touch keys latch
        tri("dir_freq", "Dir Freq", { "Rise", "Fall" }, 0);
        tri("dir_volume", "Dir Volume", { "Rise", "Fall" }, 0);
        tri("dir_bass", "Dir Bass", { "Rise", "Fall" }, 0);
        tri("dir_mids", "Dir Mids", { "Rise", "Fall" }, 0);
        tri("dir_lpf", "Dir LPF", { "Rise", "Fall" }, 0);
        tri("dip_drive", "Drive Mode", { "Drive", "Hold" }, 0);        // D / H
        tri("dip_reset", "Reset Mode", { "Hold", "Reset" }, 0);        // H / R
        tri("dip_sweep", "Sweep", { "Bottom", "Top" }, 0);
        // MIDI / misc
        addParam(intParam("midich", "MIDI Ch", 1, 16, 2));
        { Param p = boolParam("savel", "Save Left", false); p.automatable = false; addParam(p); }
        { Param p = boolParam("saver", "Save Right", false); p.automatable = false; addParam(p); }
        // BENT page: circuit bends on the analog board. Plugin-only (no pedal CC); every one is inert while Bend is
        // down (the stock pedal, bit for bit).
        knob("b_rail", "Rail", 0);          // the voltage doubler sags under load: the ceiling drops with the signal
        knob("b_slew", "Slew", 0);          // the op-amp cannot keep up: loud highs turn into ramps
        knob("b_crackle", "Crackle", 0);    // a dirty LPF pot: the cutoff drops out now and then, wiper noise
        knob("b_bleed", "Bleed", 0);        // the digital brain's clock leaks into the audio
        knob("b_drift", "Drift", 0);        // the mids' gyrator and the bass corner wander with the temperature
        knob("b_bias", "Bias", 0);          // the op-amp's bias off centre: one side clips first
        tri("b_cap", "LPF Cap", { "Stock", "Fat", "Tiny" }, 0);        // the LPF's cap: cutoff / 5, or x 4
        addParam(boolParam("b_bend", "Bend", false));                  // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Vulturez: parameter count mismatch");

        addPrograms();
        for (int i = 0; i < kNumParams; ++i) { eff_[i].store(getNormalised(i)); held_[i].store(false); }
        for (auto& sl : slots_) { sl.valid.store(false); for (auto& v : sl.v) v.store(0.0f); }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) audioReset();
        int ready = kStageReady;
        if (stage_.compare_exchange_strong(ready, kStageReading, std::memory_order_acq_rel))
        {
            applyStaged();
            stage_.store(kStageIdle, std::memory_order_release);
        }
        updatePresetHold();

        const int n = ctx.numFrames;
        const double dt = (double)n / fs_;
        vul::Settings s;
        s.bassTog = std::clamp(effInt(kBassTog), 0, 2);
        s.midsTog = std::clamp(effInt(kMidsTog), 0, 2);
        s.lpfTog = std::clamp(effInt(kLpfTog), 0, 2);
        s.engage = getBool(kEngage);
        s.gain = eff(kGain);
        s.driveTone = eff(kDriveTone);
        s.bend = effBool(kBend);
        s.bRail = eff(kBRail); s.bSlew = eff(kBSlew); s.bCrackle = eff(kBCrackle); s.bBleed = eff(kBBleed);
        s.bDrift = eff(kBDrift); s.bBias = eff(kBBias); s.bCap = std::clamp(effInt(kBCap), 0, 2);

        // --- the DRIVE / HOLD footswitch: the DRIVE dip picks which it is ---
        const bool key = effBool(kDrive);
        const bool holdMode = effInt(kDipDrive) == 1;
        const bool resetMode = effInt(kDipReset) == 1;
        s.drive = !holdMode && key;
        if (holdMode != prevHoldMode_) { prevHoldMode_ = holdMode; ramper_.reset(); }
        if (holdMode && resetMode)
        {
            if (key && !prevKey_) ramper_.trigger();                    // R: each press restarts the ramp ...
            if (!key && prevKey_) ramper_.reset();                      // ... and letting go puts everything back
        }
        prevKey_ = key;

        // --- ramping / expression on the knobs whose left-bank dips are on ---
        // With any target on, the pedal's GAIN knob is the ramp time, which here is its own RAMP knob (ours), so GAIN
        // keeps working as gain.
        float freq = eff(kFreq), volume = eff(kVolume), bass = eff(kBass), mids = eff(kMids), lpf = eff(kLpf);
        const bool bounce = effBool(kDipBounce);
        if (s.engage && !prevEngage_) ramper_.trigger();               // engaging starts the ramp again
        if (!s.engage && prevEngage_) ramper_.reset();                 // bypass always resets ramping
        prevEngage_ = s.engage;
        const bool targets = effBool(kDipFreq) || effBool(kDipVolume) || effBool(kDipBass) || effBool(kDipMids) || effBool(kDipLpf);
        const bool top = effInt(kDipSweep) == 1;
        float w = 0.0f, wR = 0.0f;
        const float spread = std::clamp(eff(kSpread) / 127.0f, 0.0f, 1.0f) * 0.5f;
        if (effBool(kExpActive))
        {
            w = wR = eff(kExpression) / 127.0f;
        }
        else if (targets)
        {
            double half = 0.0, lock = -1.0;
            const mpc::Transport& tr = ctx.transport;
            if (effInt(kMidiClock) == 1 && tr.valid && tr.tempoValid && tr.bpm > 20.0 && tr.bpm < 1000.0)
            {
                const double beats = kDivBeats[std::clamp(effInt(kClockDiv), 0, 8)];
                half = 0.5 * beats * 60.0 / tr.bpm;
                if (tr.playing && tr.ppqValid && tr.ppqPos >= 0.0) lock = tr.ppqPos / beats;
            }
            const bool running = s.engage && (!holdMode || key);
            w = ramper_.advance(dt, eff(kRamp), bounce, running, half, lock);
            wR = spread > 0.0f ? ramper_.offset(spread, bounce) : w;
        }
        float fr[2] = { freq, freq }, vo[2] = { volume, volume }, ba[2] = { bass, bass }, mi[2] = { mids, mids }, lp[2] = { lpf, lpf };
        if (targets)
            for (int c = 0; c < 2; ++c)
            {
                const float x = c == 0 ? w : wR;
                if (effBool(kDipFreq)) fr[c] = vul::Ramper::apply(freq, x, top, effInt(kDirFreq) == 0);
                if (effBool(kDipVolume)) vo[c] = vul::Ramper::apply(volume, x, top, effInt(kDirVolume) == 0);
                if (effBool(kDipBass)) ba[c] = vul::Ramper::apply(bass, x, top, effInt(kDirBass) == 0);
                if (effBool(kDipMids)) mi[c] = vul::Ramper::apply(mids, x, top, effInt(kDirMids) == 0);
                if (effBool(kDipLpf)) lp[c] = vul::Ramper::apply(lpf, x, top, effInt(kDirLpf) == 0);
            }
        for (int c = 0; c < 2; ++c) { s.freq[c] = fr[c]; s.volume[c] = vo[c]; s.bass[c] = ba[c]; s.mids[c] = mi[c]; s.lpf[c] = lp[c]; }

        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        auto db = [&](float x) { std::snprintf(buf, sizeof buf, "%+.1f dB", (double)x); out = buf; };
        switch (index)
        {
            case kVolume:
                if (v <= 0.0f) { out = "Off"; return true; }
                db(vul::volumeDb(v)); return true;
            case kGain: db(vul::gainDb(v)); return true;
            case kFreq:
            {
                const float f = vul::freqHz(v);
                if (f >= 1000.0f) std::snprintf(buf, sizeof buf, "%.2f kHz", (double)f / 1000.0); else std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(f));
                out = buf; return true;
            }
            case kBass:
                db(vul::bassDb(v, std::clamp(effInt(kBassTog), 0, 2))); return true;
            case kMids: db(vul::midsDb(v)); return true;
            case kLpf:
            {
                if (vul::lpfOpen(v)) { out = "Open"; return true; }
                const float f = vul::lpfHz(v);
                if (f >= 1000.0f) std::snprintf(buf, sizeof buf, "%.1f kHz", (double)f / 1000.0); else std::snprintf(buf, sizeof buf, "%d Hz", (int)std::lround(f));
                out = buf; return true;
            }
            case kRamp:
            {
                const double sec = vul::rampSec(v);
                std::snprintf(buf, sizeof buf, sec < 1.0 ? "%.2f s" : "%.1f s", sec);
                out = buf; return true;
            }
            case kDriveTone: db(vul::toneDb(v)); return true;
            case kSpread: out = iv <= 0 ? "Off" : pct(v); return true;
            case kBRail: case kBSlew: case kBCrackle: case kBBleed: case kBDrift: case kBBias:
                out = iv <= 0 ? "Off" : pct(v); return true;
            case kSaveL: case kSaveR: out = ""; return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

    // ----- preset slots: saved with the project ---------------------------------------------------------------
    // "VUL1" | u32 nParams | slot L {u8 valid, f32 x n} | slot R {...} | held {u8 x n} | held values {f32 x n}
    void saveExtraState(std::vector<uint8_t>& out) override
    {
        out.clear();
        auto put = [&](const void* p, size_t n) { const uint8_t* b = (const uint8_t*)p; out.insert(out.end(), b, b + n); };
        const uint32_t magic = kMagic, np = kNumParams;
        put(&magic, 4); put(&np, 4);
        for (const SlotA& sl : slots_)
        {
            const uint8_t valid = sl.valid.load() ? 1 : 0;
            put(&valid, 1);
            for (const auto& v : sl.v) { const float f = v.load(); put(&f, 4); }
        }
        for (const auto& h : held_) { const uint8_t b = h.load() ? 1 : 0; put(&b, 1); }
        for (const auto& e : eff_) { const float f = e.load(); put(&f, 4); }
    }

    void loadExtraState(const uint8_t* data, size_t size) override
    {
        uint32_t magic = 0, np = 0;
        if (data == nullptr || size < 8) return;
        std::memcpy(&magic, data, 4); std::memcpy(&np, data + 4, 4);
        // A state from an older version holds fewer parameters (they are only ever appended): the rest keep theirs.
        if (magic != kMagic || np == 0 || np > (uint32_t)kNumParams) return;
        const size_t slotBytes = 1 + sizeof(float) * np;
        if (size < 8 + 2 * slotBytes + np * (1 + sizeof(float))) return;
        // Take the staging buffer: wait (UI thread, microseconds) while the audio thread is reading a previous one.
        for (;;)
        {
            int st = stage_.load(std::memory_order_acquire);
            if (st != kStageReading && stage_.compare_exchange_weak(st, kStageWriting, std::memory_order_acq_rel)) break;
            std::this_thread::yield();
        }
        size_t pos = 8;
        for (int k = 0; k < 2; ++k)
        {
            staged_.valid[k] = data[pos] != 0; pos += 1;
            for (int i = (int)np; i < kNumParams; ++i) staged_.v[k][i] = getNormalised(i);
            std::memcpy(staged_.v[k], data + pos, sizeof(float) * np); pos += sizeof(float) * np;
        }
        for (int i = 0; i < kNumParams; ++i) staged_.held[i] = i < (int)np && data[pos + i] != 0;
        pos += np;
        for (int i = (int)np; i < kNumParams; ++i) staged_.heldV[i] = getNormalised(i);
        std::memcpy(staged_.heldV, data + pos, sizeof(float) * np);
        stage_.store(kStageReady, std::memory_order_release);   // taken over by the audio thread (applyStaged)
    }

private:
    static constexpr uint32_t kMagic = 0x314C5556;   // "VUL1"
    struct SlotA { std::atomic<bool> valid; std::atomic<float> v[kNumParams]; };
    struct Staged { bool valid[2]; float v[2][kNumParams]; bool held[kNumParams]; float heldV[kNumParams]; };

    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Vulturez";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('V', 'l', 't', 'z');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;   // the MPC drops plugin MIDI output and gives effects no MIDI (host contract)
        i.wantsMidi = false;
        i.tailSamples = 2400;  // the resonant LPF rings on a little after bypass is pressed (the fade is 10 ms)
        return i;
    }

    // Parameters that a preset slot stores: everything that shapes the sound, not the footswitches, the toggle itself,
    // the save buttons or the MIDI channel.
    static bool inPreset(int i)
    {
        return i != kEngage && i != kPreset && i != kMidiCh && i != kSaveL && i != kSaveR;
    }

    // ----- effective values: the parameters, except where a recalled preset slot still holds them -------------
    float eff(int i) const { return param(i).toPlain(eff_[i].load(std::memory_order_relaxed)); }
    int effInt(int i) const { return (int)std::lround(eff(i)); }
    bool effBool(int i) const { return eff(i) >= 0.5f; }

    // Audio thread only. The preset toggle, the pedal's way: moving it to L or R plays that slot's values without
    // moving any control; each held value is released as soon as its own control is touched. LIVE releases them all.
    void updatePresetHold()
    {
        for (int k = 0; k < 2; ++k)
        {
            const int p = k == 0 ? kSaveL : kSaveR;
            const float sv = getNormalised(p);
            if (sv == lastSave_[k]) continue;
            lastSave_[k] = sv;
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(inPreset(i) ? eff_[i].load() : 0.0f);
            slots_[k].valid.store(true);
        }
        const int pr = getInt(kPreset);
        if (pr != lastPreset_)
        {
            lastPreset_ = pr;
            const bool recall = pr != 1 && slots_[pr == 0 ? 0 : 1].valid.load();
            for (int i = 0; i < kNumParams; ++i)
            {
                const bool hold = recall && inPreset(i);
                held_[i].store(hold);
                if (hold) { eff_[i].store(slots_[pr == 0 ? 0 : 1].v[i].load()); heldAt_[i] = getNormalised(i); }
            }
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const float cur = getNormalised(i);
            if (held_[i].load(std::memory_order_relaxed))
            {
                if (cur == heldAt_[i]) continue;          // control untouched: the slot keeps playing
                held_[i].store(false, std::memory_order_relaxed);
            }
            eff_[i].store(cur, std::memory_order_relaxed);
        }
    }

    void audioReset()
    {
        engine_.reset();
        ramper_.reset();
        prevEngage_ = getBool(kEngage);
        if (prevEngage_) ramper_.trigger();
        prevKey_ = getBool(kDrive);
        prevHoldMode_ = getInt(kDipDrive) == 1;
        lastSave_[0] = getNormalised(kSaveL); lastSave_[1] = getNormalised(kSaveR);
        lastPreset_ = getInt(kPreset);           // a loaded or restored toggle position recalls nothing by itself
        for (int i = 0; i < kNumParams; ++i) { held_[i].store(false); eff_[i].store(getNormalised(i)); }
    }

    void applyStaged()
    {
        for (int k = 0; k < 2; ++k)
        {
            for (int i = 0; i < kNumParams; ++i) slots_[k].v[i].store(staged_.v[k][i]);
            slots_[k].valid.store(staged_.valid[k]);
        }
        for (int i = 0; i < kNumParams; ++i)
        {
            const bool hold = staged_.held[i] && inPreset(i);
            held_[i].store(hold);
            if (hold) { eff_[i].store(staged_.heldV[i]); heldAt_[i] = getNormalised(i); }
        }
    }

    // ----- factory programs ------------------------------------------------------------------------------------
    // Knob values: FREQ 51 = 800 Hz, 64 = 1.25 kHz, 89 = 2 kHz, 110 = 3 kHz; LPF 61 = 1 kHz, 84 = 3 kHz, 97 = 5 kHz.
    // Toggles: Bass Small / Moderate / Big (0 / 1 / 2), Mids Wide / Focused / Narrow, LPF 1-Pole / 2-Pole / Resonant.
    void addPrograms()
    {
        std::vector<float> def((size_t)numParams());
        for (int i = 0; i < numParams(); ++i) def[(size_t)i] = param(i).def;
        struct KV { int p; float v; };
        auto prog = [&](const char* name, std::initializer_list<KV> kv) {
            std::vector<float> v = def;
            for (const KV& x : kv) v[(size_t)x.p] = x.v;
            addProgram(name, v);
        };
        prog("Init", {});                                                       // a mid push at 800 Hz: plays with 6 knobs
        prog("Mid Scoop", { { kFreq, 56 }, { kMids, 22 }, { kMidsTog, 0 }, { kBass, 80 }, { kBassTog, 0 }, { kLpf, 127 }, { kVolume, 67 } });
        prog("Honk Bump", { { kGain, 48 }, { kFreq, 64 }, { kMids, 100 }, { kMidsTog, 1 }, { kBass, 60 }, { kLpf, 105 }, { kDrive, 1 },
                            { kDriveTone, 80 }, { kVolume, 44 } });
        prog("Telephone", { { kBass, 8 }, { kBassTog, 2 }, { kFreq, 86 }, { kMids, 104 }, { kMidsTog, 2 }, { kLpf, 84 }, { kLpfTog, 0 },
                            { kVolume, 83 } });
        prog("Small Radio", { { kBass, 20 }, { kBassTog, 1 }, { kFreq, 72 }, { kMids, 98 }, { kMidsTog, 1 }, { kLpf, 76 }, { kLpfTog, 1 },
                              { kVolume, 45 } });
        prog("Resonant Squelch", { { kGain, 40 }, { kFreq, 64 }, { kMids, 64 }, { kLpf, 56 }, { kLpfTog, 2 }, { kVolume, 40 } });
        prog("Swirl Vibe", { { kFreq, 30 }, { kMids, 112 }, { kMidsTog, 2 }, { kRamp, 72 }, { kDipFreq, 1 }, { kDipBounce, 1 },
                             { kDipSweep, 1 }, { kLpf, 112 }, { kVolume, 50 } });
        prog("Lilting Tremolo", { { kMids, 64 }, { kVolume, 83 }, { kRamp, 108 }, { kDipVolume, 1 }, { kDipBounce, 1 }, { kDirVolume, 1 },
                                  { kLpf, 127 }, { kBass, 64 } });
        prog("Held Filter Fall", { { kGain, 20 }, { kMids, 64 }, { kLpf, 127 }, { kLpfTog, 2 }, { kRamp, 52 }, { kDipLpf, 1 }, { kDirLpf, 1 },
                                   { kDipDrive, 1 }, { kDipReset, 0 }, { kVolume, 48 } });
        prog("Bass Thump", { { kBass, 120 }, { kBassTog, 1 }, { kGain, 34 }, { kFreq, 30 }, { kMids, 56 }, { kLpf, 74 }, { kVolume, 39 } });
        prog("Dark Jazz", { { kBass, 100 }, { kBassTog, 0 }, { kFreq, 70 }, { kMids, 42 }, { kMidsTog, 0 }, { kLpf, 62 }, { kVolume, 58 } });
        prog("Edge Of Breakup", { { kGain, 84 }, { kBass, 88 }, { kBassTog, 1 }, { kFreq, 55 }, { kMids, 90 }, { kLpf, 104 }, { kVolume, 32 } });
        prog("Stacked Push", { { kGain, 30 }, { kMids, 72 }, { kFreq, 58 }, { kDrive, 1 }, { kDriveTone, 92 }, { kLpf, 112 }, { kVolume, 50 } });
        prog("Vocal Formant", { { kBass, 36 }, { kBassTog, 0 }, { kFreq, 98 }, { kMids, 118 }, { kMidsTog, 2 }, { kLpf, 100 }, { kVolume, 50 } });
        prog("Expression Wah", { { kMids, 120 }, { kMidsTog, 2 }, { kFreq, 118 }, { kDipFreq, 1 }, { kExpActive, 1 }, { kExpression, 64 },
                                 { kLpf, 112 }, { kVolume, 48 } });
        prog("Sync Wobble (Sync)", { { kMids, 112 }, { kMidsTog, 1 }, { kFreq, 34 }, { kDipFreq, 1 }, { kDipBounce, 1 }, { kDipSweep, 1 },
                                     { kMidiClock, 1 }, { kClockDiv, 4 }, { kSpread, 80 }, { kVolume, 45 } });
        // the BENT page
        prog("Bent: Sagging Rails", { { kGain, 92 }, { kBass, 96 }, { kBassTog, 2 }, { kMids, 80 }, { kBend, 1 }, { kBRail, 96 }, { kVolume, 31 } });
        prog("Bent: Slew Fuzz", { { kGain, 60 }, { kMids, 80 }, { kDrive, 1 }, { kBend, 1 }, { kBSlew, 84 }, { kLpf, 112 }, { kVolume, 46 } });
        prog("Bent: Dirty Pot", { { kLpf, 96 }, { kLpfTog, 1 }, { kBend, 1 }, { kBCrackle, 78 }, { kVolume, 48 } });
        prog("Bent: Brain Leak", { { kBend, 1 }, { kBBleed, 56 }, { kVolume, 51 } });
        prog("Bent: Drunk Gyrator", { { kFreq, 60 }, { kMids, 112 }, { kMidsTog, 2 }, { kBend, 1 }, { kBDrift, 100 }, { kVolume, 50 } });
        prog("Bent: Off Centre", { { kGain, 40 }, { kDrive, 1 }, { kBend, 1 }, { kBBias, 90 }, { kVolume, 45 } });
        prog("Bent: Fat Cap", { { kLpf, 104 }, { kLpfTog, 2 }, { kBend, 1 }, { kBCap, 1 }, { kVolume, 43 } });
    }

    vul::Engine engine_;
    vul::Ramper ramper_;
    double fs_ = 48000.0;
    bool prevEngage_ = true, prevKey_ = false, prevHoldMode_ = false;
    // deferred prepare / reset (set from any thread, done on the audio thread)
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
    // preset slots: written by the audio thread, read by saveExtraState (UI thread)
    SlotA slots_[2];
    std::atomic<float> eff_[kNumParams];
    std::atomic<bool> held_[kNumParams];
    float heldAt_[kNumParams] = {};
    float lastSave_[2] = { 0.0f, 0.0f };
    int lastPreset_ = 1;
    // a loaded state, handed from loadExtraState (UI thread) to the audio thread
    enum { kStageIdle, kStageWriting, kStageReady, kStageReading };
    Staged staged_{};
    std::atomic<int> stage_{ kStageIdle };
};

GC_PLUGIN_ENTRY(Vulturez)
